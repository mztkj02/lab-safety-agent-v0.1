"""A5 选择性升级级联路由原型（纯代码 · 默认 off · LLM 不参与选模型）。

Tier0 规则/轻量筛（不调 VLM；高召回、允许误报，**无候选 ≠ 安全**）→ Tier1 主 VLM（已有
findings / 成功调用记录按「复用」计）→ Tier2 贵模型或主动取证（仅命中 trigger 口径：
uncertain / 高风险低置信 / 证据边界 / Agent 冲突 / 低置信；沿用 task-27 shadow A–E 定义）
→ Tier3 人审。路由由规则与预算决定（`max_calls`、`max_escalation_rate`、`max_abstain_rate`、
`budget_calls`、连续失败熔断）：超预算或熔断 → abstain / 人审，**绝不静默判 normal**。
默认 `enabled=False` → 全部 no-op；`dry_run=True` → 零模型调用。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

TIERS: Sequence[str] = ("tier0", "tier1", "tier2", "tier3")
POLICY_CODES: Dict[str, frozenset] = {
    "A": frozenset({"uncertain_status"}),
    "B": frozenset({"uncertain_status", "high_risk_low_conf"}),
    "C": frozenset({"uncertain_status", "agent_conflict", "evidence_boundary"}),
    "D": frozenset({"uncertain_status", "low_confidence"}),
    "E": frozenset({"uncertain_status", "high_risk_low_conf", "agent_conflict", "evidence_boundary", "low_confidence", "any_low_confidence"}),
}
SHADOW_JSON = (Path(__file__).resolve().parents[1]
               / "reports" / "fusion" / "second_opinion_trigger_shadow.json")
DEFAULT_COST: Dict[str, Dict[str, float]] = {
    "tier0": {"calls": 0.0, "tokens": 0, "weight": 0.0}, "tier1": {"calls": 1.0, "tokens": 1600, "weight": 1.0},
    "tier2": {"calls": 1.0, "tokens": 3200, "weight": 3.0}, "tier3": {"calls": 0.0, "tokens": 0, "weight": 0.0}}


def _g(obj: Any, key: str, default: Any = None) -> Any:
    val = obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)
    return default if val is None else val


def _f(obj: Any, key: str) -> float:
    try:
        return float(_g(obj, key, 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0


@dataclass
class EscalationConfig:
    enabled: bool = False
    trigger_policy: str = "B"
    low_confidence: float = 0.85
    high_severities: tuple = ("high",)
    boundary_markers: tuple = ("证据边界", "无法确认", "遮挡", "不清", "未确认", "caveat", "unverified")
    max_calls_per_sample: int = 2; max_escalation_rate: float = 0.35
    max_abstain_rate: float = 0.20; budget_calls: int = 200
    failure_threshold: int = 3
    tier1_when_no_candidates: bool = True
    cost: Dict[str, Dict[str, float]] = field(default_factory=lambda: dict(DEFAULT_COST))

    @property
    def codes(self) -> frozenset:
        p = str(self.trigger_policy).strip().upper()[:1]
        if p not in POLICY_CODES:
            raise ValueError(f"unknown trigger_policy {self.trigger_policy!r}; A-E only")
        return POLICY_CODES[p]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EscalationConfig":
        known = set(cls.__dataclass_fields__)  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class FindingPlan:
    index: int; risk_type: str; status: str; severity: str; confidence: float
    reason_codes: List[str]; escalate: bool; target_tier: str


@dataclass
class RoutePlan:
    sample_id: str; enabled: bool
    tiers: List[str] = field(default_factory=list)
    reused: List[str] = field(default_factory=list)
    reason_codes: List[str] = field(default_factory=list)
    escalate: bool = False; abstain: bool = False; human_review: bool = False
    escalation_calls: int = 0; est_calls: float = 0.0
    est_tokens: int = 0; est_cost_units: float = 0.0
    findings: List[FindingPlan] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def finding_reasons(finding: Any, cfg: EscalationConfig) -> List[str]:
    """Tier0 规则筛：把一条 finding 映射到 reason_codes（不调用任何模型）。"""
    status, sev = str(_g(finding, "status", "")), str(_g(finding, "severity", ""))
    conf = _f(finding, "confidence")
    text = " ".join(str(_g(finding, k, "") or "") for k in ("evidence_caveat", "uncertainty", "human_review_reason"))
    codes: List[str] = []
    if status == "uncertain":
        codes.append("uncertain_status")
    if status == "confirmed" and sev in cfg.high_severities and conf < cfg.low_confidence:
        codes.append("high_risk_low_conf")
    if str(_g(finding, "disagreement", "")).strip() or str(_g(finding, "analysis_severity", "")) not in ("", sev):
        codes.append("agent_conflict")
    if any(m in text for m in cfg.boundary_markers):
        codes.append("evidence_boundary")
    if conf < cfg.low_confidence:
        if status == "confirmed":
            codes.append("low_confidence")
        else:
            # R3-FB-04：口径 D 的 low_confidence 只限 confirmed；E 的宽松上界另用 any_low_confidence。
            codes.append("any_low_confidence")
    return codes


def route_sample(sample: Any, cfg: Optional[EscalationConfig] = None, *,
                 budget_left: Optional[float] = None, breaker_open: bool = False,
                 escalation_quota: Optional[int] = None, abstain_quota: Optional[int] = None) -> RoutePlan:
    """单样本路由。配额参数为 None 表示该约束不参与（便于单测与独立调用）。"""
    cfg = cfg or EscalationConfig()
    sid = str(_g(sample, "sample_id", "unknown"))
    if not cfg.enabled:
        return RoutePlan(sample_id=sid, enabled=False, reason_codes=["disabled"])
    allow, plans = cfg.codes, []
    findings = list(_g(sample, "findings", []) or [])
    call_log = list(_g(sample, "call_log", []) or [])
    ok_tiers = {str(_g(c, "tier", "")) for c in call_log if bool(_g(c, "ok", True))}
    failures = sum(1 for c in call_log if not bool(_g(c, "ok", True)))
    bad_tiers = {str(_g(c, "tier", "")) for c in call_log if not bool(_g(c, "ok", True))}
    errors = list(_g(sample, "analysis_errors", []) or [])
    hits, human, reasons = 0, False, []
    for i, f in enumerate(findings):
        coded = [c for c in finding_reasons(f, cfg) if c in allow]
        needs_human = bool(_g(f, "needs_human_review", False))
        rc = coded + (["needs_human_review"] if needs_human else [])
        hits += 1 if coded else 0
        human = human or needs_human
        reasons.extend(rc)
        plans.append(FindingPlan(i, str(_g(f, "risk_type", "")), str(_g(f, "status", "")),
                                 str(_g(f, "severity", "")), _f(f, "confidence"), rc, bool(rc),
                                 "tier3" if "needs_human_review" in rc
                                 else ("tier2" if rc else "tier1")))
    if not findings and cfg.tier1_when_no_candidates:
        reasons.append("no_candidates_needs_tier1")
    if errors:
        reasons.append("analysis_error")
        hits = max(hits, 1)
    if list(_g(sample, "conflicts", []) or []) and "agent_conflict" in allow:
        reasons.append("report_conflict")
        hits += 1
    reused = [t for t in ("tier1", "tier2")
              if (t in ok_tiers or (t == "tier1" and findings)) and t not in bad_tiers]
    pre = 0.0 if "tier1" in reused else 1.0  # Tier1 补跑同样吃预算
    want_tier2 = hits > 0 and "tier2" not in reused
    calls = min(int(cfg.max_calls_per_sample), max(hits, 1)) if want_tier2 else 0
    abstain = False
    if want_tier2 and (breaker_open or failures >= cfg.failure_threshold):
        reasons.append("circuit_open")
        want_tier2, human = False, True
    elif budget_left is not None and pre + calls > budget_left:
        reasons.append("budget_exceeded")
        want_tier2, abstain, calls = False, True, 0
    elif want_tier2 and escalation_quota is not None and escalation_quota <= 0:
        reasons.append("escalation_rate_cap")
        want_tier2, abstain = False, True
    if abstain and abstain_quota is not None and abstain_quota <= 0:
        reasons.append("abstain_quota_full")
        abstain, human = False, True
    tiers = ["tier0"] + ([] if ("tier1" in reused or abstain or human) else ["tier1"])
    tiers += (["tier2"] if want_tier2 else []) + (["tier3"] if human else [])
    est_calls = est_tokens = est_cost = 0.0
    for t in (x for x in tiers if x not in reused):
        c, n = cfg.cost.get(t, DEFAULT_COST[t]), (calls if t == "tier2" else 1)
        est_calls += float(c["calls"]) * n
        est_tokens += float(c["tokens"]) * n
        est_cost += float(c["calls"]) * n * float(c["weight"])
    return RoutePlan(sample_id=sid, enabled=True, tiers=tiers, reused=reused, escalate=want_tier2 or human,
                     reason_codes=sorted(set(reasons)), abstain=abstain, human_review=human,
                     escalation_calls=calls if want_tier2 else 0, est_calls=round(est_calls, 3),
                     est_tokens=int(est_tokens), est_cost_units=round(est_cost, 3), findings=plans)


@dataclass
class CascadeResult:
    dry_run: bool
    executed: bool
    trigger_policy: str
    plans: List[RoutePlan] = field(default_factory=list)

    def summary(self) -> Dict[str, Any]:
        n = max(len(self.plans), 1)
        by_reason: Dict[str, int] = {}
        for p in self.plans:
            for r in p.reason_codes:
                by_reason[r] = by_reason.get(r, 0) + 1
        cnt = lambda k: sum(1 for p in self.plans if getattr(p, k))  # noqa: E731
        tier2 = sum(1 for p in self.plans if "tier2" in p.tiers)
        return {"samples": len(self.plans), "enabled_samples": cnt("enabled"),
                "escalated": cnt("escalate"), "escalation_rate": round(cnt("escalate") / n, 4),
                "tier2_escalations": tier2, "tier2_rate": round(tier2 / n, 4),
                "abstained": cnt("abstain"), "abstain_rate": round(cnt("abstain") / n, 4),
                "human_review": cnt("human_review"),
                "planned_calls": round(sum(p.est_calls for p in self.plans), 3),
                "planned_tokens": sum(p.est_tokens for p in self.plans),
                "planned_cost_units": round(sum(p.est_cost_units for p in self.plans), 3),
                "by_reason": by_reason, "dry_run": self.dry_run, "executed": self.executed}


def run_cascade(samples: Iterable[Any], cfg: Optional[EscalationConfig] = None, *,
                dry_run: bool = True) -> CascadeResult:
    """批量路由 + 全局预算/配额/连续失败熔断。dry_run=True（默认）不做任何调用。"""
    cfg = cfg or EscalationConfig()
    rows = list(samples)
    max_esc, max_abs = int(cfg.max_escalation_rate * len(rows)), int(cfg.max_abstain_rate * len(rows))
    out = CascadeResult(dry_run=dry_run, executed=False, trigger_policy=cfg.trigger_policy)
    budget_left, esc_used, abs_used, streak = float(cfg.budget_calls), 0, 0, 0
    for s in rows:
        log = list(_g(s, "call_log", []) or [])
        bad = sum(1 for c in log if not bool(_g(c, "ok", True)))
        streak = streak + bad if bad else 0
        plan = route_sample(s, cfg, budget_left=budget_left, escalation_quota=max_esc - esc_used,
                            breaker_open=streak >= cfg.failure_threshold, abstain_quota=max_abs - abs_used)
        budget_left -= plan.est_calls
        esc_used += 1 if "tier2" in plan.tiers else 0  # 配额只约束 Tier2 付费升级；人审不占额度
        abs_used += 1 if plan.abstain else 0
        out.plans.append(plan)
    return out  # dry_run=False 也不执行：本原型无执行器，接线边界见 reports/fusion 报告


def shadow_dev_dry_run(json_path: Path = SHADOW_JSON, *, policy: str = "B",
                       cfg: Optional[EscalationConfig] = None) -> Dict[str, Any]:
    """只读复用 task-27 shadow 的**实算触发数**推演增量成本（不编造节省数字）。"""
    cfg = cfg or EscalationConfig(enabled=True, trigger_policy=policy)
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    first = str(cfg.trigger_policy).strip().upper()[:1]
    key = next(k for k in sorted(data.get("overall", {}).get("triggers") or {}) if k.startswith(first))
    cap, rows = int(cfg.max_calls_per_sample), list(data.get("samples") or [])
    per = [min(cap, int((r.get("trigger_hits") or {}).get(key, 0))) for r in rows]
    hits = sum(int((r.get("trigger_hits") or {}).get(key, 0)) for r in rows)
    rate = round(sum(1 for c in per if c) / max(len(rows), 1), 4)
    unit = cfg.cost["tier2"]
    return {"source": str(json_path), "trigger_key": key, "samples": len(rows), "cap": cap,
            "findings": int((data.get("overall") or {}).get("findings", 0)), "trigger_findings": hits,
            "samples_with_triggers": sum(1 for c in per if c), "escalation_calls": sum(per),
            "escalation_sample_rate": rate, "max_escalation_rate": cfg.max_escalation_rate,
            "rate_cap_respected": rate <= cfg.max_escalation_rate,
            "est_tokens": int(float(unit["tokens"]) * sum(per)),
            "est_cost_units": round(float(unit["calls"]) * sum(per) * float(unit["weight"]), 3),
            "note": "只读推演：Tier1 复用既有 189 份报告，仅计 Tier2/取证增量调用；零模型调用。"}


if __name__ == "__main__":  # 可复跑的只读推演：python src/selective_escalation.py
    for pol in ("A", "B", "C", "D", "E"):
        print(pol, json.dumps(shadow_dev_dry_run(policy=pol), ensure_ascii=False, sort_keys=True))

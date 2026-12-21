"""后置裁决审计：仲裁之后任何改判都必须留下来源、前后状态与理由。

默认关闭的 evidence_recheck / ppe_zoom / goggles veto，以及默认开启的视频跨帧融合，
过去会直接改顶层 status/confidence 而不回写 arbitration。本模块提供最小写回助手，
不改变任何判定逻辑，只保证审计链闭合。
"""

from __future__ import annotations

import copy
from typing import Any, Dict, Optional

_STATE_FIELDS = (
    "status", "severity", "confidence", "review_verdict", "rule_status",
    "needs_human_review", "uncertainty",
)


def _snapshot(finding: Any) -> Dict[str, Any]:
    return {field: copy.deepcopy(getattr(finding, field, None)) for field in _STATE_FIELDS}


def _audit_with_input(finding: Any) -> Dict[str, Any]:
    audit = copy.deepcopy(getattr(finding, "arbitration", {}) or {})
    if "input" not in audit:
        snapshot = finding.to_dict() if hasattr(finding, "to_dict") else {}
        snapshot.pop("arbitration", None)
        if not snapshot.get("rule_id"):
            rule_ids = list(getattr(finding, "rule_ids", []) or [])
            snapshot["rule_id"] = getattr(finding, "rule_id", "") or (rule_ids[0] if rule_ids else "")
            snapshot.setdefault("matched_rule_ids", rule_ids)
        audit["input"] = snapshot
    return audit


def record_post_arbitration(audit: Dict[str, Any], record: Dict[str, Any]) -> None:
    """写最新一条 post_arbitration；被覆盖的上一条归档到 post_arbitration_history。

    W3-MISC-08：后处理可以叠加（evidence_rule 降级 → temporal persistent 加分；
    ppe_zoom 新增 → goggles veto），单槽会丢早一步的 source/before/after。
    """
    previous = audit.get("post_arbitration")
    if isinstance(previous, dict) and previous:
        history = audit.get("post_arbitration_history")
        if not isinstance(history, list):
            history = []
            audit["post_arbitration_history"] = history
        history.append(copy.deepcopy(previous))
    audit["post_arbitration"] = record


def downgrade_with_audit(
    finding: Any,
    *,
    source: str,
    reason: str,
    verdict: str = "uncertain",
    review_verdict: Optional[str] = "rule_downgraded",
    confidence_cap: Optional[float] = None,
    append_uncertainty: Optional[str] = None,
) -> Any:
    """把 finding 降为 uncertain 并统一写回 arbitration 与状态字段。"""
    before = _snapshot(finding)
    audit = _audit_with_input(finding)
    finding.status = "uncertain"
    finding.severity = "uncertain"
    if review_verdict is not None:
        finding.review_verdict = review_verdict
    if str(getattr(finding, "rule_status", "") or ""):
        finding.rule_status = "uncertain"
    if confidence_cap is not None:
        try:
            finding.confidence = min(float(getattr(finding, "confidence", 0.0) or 0.0), confidence_cap)
        except (TypeError, ValueError):
            finding.confidence = 0.0
    finding.needs_human_review = True
    if append_uncertainty:
        existing = getattr(finding, "uncertainty", "") or ""
        finding.uncertainty = (existing + "；" + append_uncertainty).strip("；")
    audit["review_opinion"] = {
        "verdict": verdict,
        "reason": reason,
        "source": source,
    }
    audit["selected_source"] = source
    audit["reason"] = reason
    record_post_arbitration(audit, {
        "source": source,
        "action": "downgrade",
        "before": before,
        "after": _snapshot(finding),
        "reason": reason,
    })
    finding.arbitration = audit
    return finding


def ensure_post_arbitration_audit(
    finding: Any,
    *,
    source: str,
    action: str,
    reason: str,
) -> Any:
    """为后置新增 finding 补 arbitration；已有完整审计时不覆盖。"""
    audit = _audit_with_input(finding)
    has_review = isinstance(audit.get("review_opinion"), dict) and audit["review_opinion"]
    if not has_review:
        audit["review_opinion"] = {
            "verdict": getattr(finding, "status", "uncertain"),
            "reason": reason,
            "source": source,
        }
    if not audit.get("selected_source"):
        audit["selected_source"] = source
    if not audit.get("reason"):
        audit["reason"] = reason
    if not isinstance(audit.get("post_arbitration"), dict):
        record_post_arbitration(audit, {
            "source": source,
            "action": action,
            "before": None,
            "after": _snapshot(finding),
            "reason": reason,
        })
    finding.arbitration = audit
    return finding


def annotate_post_arbitration(
    finding: Any,
    *,
    source: str,
    action: str,
    reason: str,
    before: Optional[Dict[str, Any]] = None,
) -> Any:
    """不改动状态/等级，只把风险后处理对置信度/持续性的修正记入审计。"""
    audit = _audit_with_input(finding)
    record_post_arbitration(audit, {
        "source": source,
        "action": action,
        "before": before if before is not None else _snapshot(finding),
        "after": _snapshot(finding),
        "reason": reason,
    })
    finding.arbitration = audit
    return finding

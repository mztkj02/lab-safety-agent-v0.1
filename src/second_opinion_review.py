"""Shadow-only 独立第二意见引擎（默认关闭）。

定位
----
在仲裁之后做一次「第二意见」影子评估：只产出新的 ``RiskFinding`` 副本与
独立审计记录，不修改调用方传入的任何对象，不调用模型/网络，也不读写全局
状态。是否进入评估由 ``should_trigger(finding, cfg)`` 决定（默认关闭）；
``evaluate_second_opinion`` 是纯函数，由调用方在确认触发后显式调用。

保守规则
--------
1. 第二意见只能弱化原结论（downgrade / reject / uncertain），不能确认或
   升级。``confirm`` 只能维持原本已是 ``confirmed`` 的确定性结论；把
   uncertain/rejected 等状态 confirm 成 confirmed，或试图提高 severity /
   confidence，状态（status/severity/confidence 及原审计）保持不变，只把
   ``review_verdict`` 标为 ``upgrade_blocked``、``needs_human_review`` 置
   True，并在 arbitration 里记 ``upgrade_blocked`` / ``post_arbitration``。
2. 独立验证必须显式声明：``independence={"independent": True, "reasons":
   [...]}``。非独立、未声明或格式不对一律视为「非独立」：只允许
   downgrade/reject/uncertain，且 ``confirm`` 也按 ``upgrade_blocked`` 拦下；
   审计里写 ``independent=False``，不能当作独立证据。
3. facts-only 答案（只有 ``facts``、没有 verdict）不能直接造 finding：必须
   由 ``facts_evaluator(finding, facts)`` 回调重入生成候选，候选字段为
   ``{status, severity, confidence, evidence, rule_id}``。候选仍不得高于原
   确定性状态（status 升级、severity/confidence 提高都会被拦）；只有被采纳
   时才写回，且不会新增 finding。没有回调、回调返回 None/空候选时不采纳。
4. 失败/timeout/budget_exhausted、答案缺失或非法、回调异常：回退原
   finding 的状态字段（不改状态），在 arbitration 里留 fallback 审计，
   并计入 ``fallback`` / ``failure_counts``。
5. 任何真正生效的改动都通过 ``post_arbitration_audit.downgrade_with_audit``
   （降为 uncertain）或仿照它的同构写回助手（reject / warning / 同状态
   软化）落盘：写 ``review_opinion`` / ``selected_source`` / ``reason`` /
   ``post_arbitration``（before/after/needs_human_review），并额外附上
   ``second_opinion`` 记录与 ``second_opinion_history``。

快照字段与 ``post_arbitration_audit._STATE_FIELDS`` 一致：
status, severity, confidence, review_verdict, rule_status,
needs_human_review, uncertainty。
"""

from __future__ import annotations

import copy
import math
from collections.abc import Mapping, Sequence
from typing import Any, Callable, Dict, List, Optional, Tuple

from models import RiskFinding
from post_arbitration_audit import downgrade_with_audit, record_post_arbitration

SECOND_OPINION_MODE = "shadow_only"

SOURCE_INDEPENDENT = "second_opinion:independent"
SOURCE_NON_INDEPENDENT = "second_opinion:non_independent"
SOURCE_FACTS_REENTRY = "second_opinion:facts_reentry"
SOURCE_FALLBACK = "second_opinion:fallback"

#: 降为 uncertain 后的置信度上限（与既有 goggles veto 口径一致）。
DOWNGRADE_CONFIDENCE_CAP = 0.49
#: 判为 rejected（误报）后的置信度上限：比 uncertain 更弱。
REJECT_CONFIDENCE_CAP = 0.20

CONFIRMED = "confirmed"
WARNING = "warning"
UNCERTAIN = "uncertain"
REJECTED = "rejected"

_SEVERITY_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}
#: Conservative conclusion-strength order: rejected (false positive) is the weakest.
_STATUS_RANK = {REJECTED: 0, UNCERTAIN: 1, WARNING: 2, CONFIRMED: 3}
_VALID_CANDIDATE_STATUSES = {CONFIRMED, WARNING, UNCERTAIN, REJECTED}
_ANSWER_VERDICT_ALIASES = {
    "confirm": "confirm",
    "confirmed": "confirm",
    "downgrade": "downgrade",
    "downgraded": "downgrade",
    "reject": "reject",
    "rejected": "reject",
    "uncertain": "uncertain",
}
_STATE_FIELDS = (
    "status",
    "severity",
    "confidence",
    "review_verdict",
    "rule_status",
    "needs_human_review",
    "uncertainty",
)
_COUNTER_KEYS = ("triggered", "applied", "upgrade_blocked", "facts_reentered", "fallback")
_EPS = 1e-9


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------
def _flag(value: Any, default: bool = False) -> bool:
    """把配置值解析为布尔；字符串 "false"/"off" 不当作 True。"""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "on", "yes", "enabled", "shadow", "shadow_only"}
    return bool(value)


def _nonempty_signal(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, frozenset, dict, Mapping)):
        return len(value) > 0
    return bool(value)


def _normalize_status(value: Any) -> str:
    return str(value or "").strip().lower()


def _normalize_severity(value: Any) -> str:
    """原始 severity 归一；无法识别时按最保守的 uncertain 处理。"""
    text = str(value or "").strip().lower()
    return text if text in _SEVERITY_RANK else UNCERTAIN


def _severity_rank(value: Any) -> int:
    return _SEVERITY_RANK.get(str(value or "").strip().lower(), 0)


def _status_upgrade_reason(original_status: Any, target_status: Any) -> Optional[str]:
    """Return a blocked_reason when target is stronger than the original status.

    r896 SO-01: without this check, rejected (false positive, weakest) could be
    "downgraded" to uncertain.  For statuses outside the four-level order, keep
    the previous conservative rules for confirmed/warning targets.
    """
    original = _normalize_status(original_status)
    target = _normalize_status(target_status)
    if original in _STATUS_RANK and target in _STATUS_RANK:
        if _STATUS_RANK[target] > _STATUS_RANK[original]:
            return f"status_upgrade:{original}->{target}"
        return None
    if target == CONFIRMED and original != CONFIRMED:
        return f"status_upgrade:{original or 'empty'}->confirmed"
    if target == WARNING and original not in (CONFIRMED, WARNING):
        return f"status_upgrade:{original or 'empty'}->warning"
    return None


def _orig_confidence(finding: Any) -> float:
    try:
        value = float(getattr(finding, "confidence", 0.0))
    except (TypeError, ValueError):
        return 0.0
    return value if math.isfinite(value) else 0.0


def _coerce_confidence(value: Any) -> Tuple[Optional[float], Optional[str]]:
    if isinstance(value, bool):
        return None, "invalid_confidence"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None, "invalid_confidence"
    if not math.isfinite(number) or number < 0.0 or number > 1.0:
        return None, "invalid_confidence"
    return number, None


def _snapshot(finding: Any) -> Dict[str, Any]:
    return {field: copy.deepcopy(getattr(finding, field, None)) for field in _STATE_FIELDS}


# ---------------------------------------------------------------------------
# should_trigger：默认关闭；仅显式启用后按配置条件触发
# ---------------------------------------------------------------------------
def _config(cfg: Any) -> Mapping[str, Any]:
    return cfg if isinstance(cfg, Mapping) else {}


def _is_enabled(cfg: Mapping[str, Any]) -> bool:
    if _flag(cfg.get("enabled"), False):
        return True
    mode = cfg.get("mode")
    return isinstance(mode, str) and mode.strip().lower() in {"shadow", "shadow_only", "on", "enabled"}


def _has_conflict(finding: Any) -> bool:
    """识别显式冲突信号：disagreement / 审计冲突键 / 分析等级与最终等级不一致。"""
    for attr in ("disagreement", "conflict", "conflict_note", "conflicts"):
        if _nonempty_signal(getattr(finding, attr, None)):
            return True
    audit = getattr(finding, "arbitration", None)
    if isinstance(audit, Mapping):
        for key in ("conflict", "conflicts", "disagreement", "opinion_conflict", "review_conflict"):
            if _nonempty_signal(audit.get(key)):
                return True
        opinion = audit.get("review_opinion")
        if isinstance(opinion, Mapping) and (
            _nonempty_signal(opinion.get("conflict")) or _nonempty_signal(opinion.get("disagreement"))
        ):
            return True
    analysis = _normalize_status(getattr(finding, "analysis_severity", None))
    final = _normalize_status(getattr(finding, "severity", None))
    if analysis and final and analysis != UNCERTAIN and analysis != final:
        return True
    return False


def _has_evidence_boundary(finding: Any) -> bool:
    """识别「明确证据边界」：evidence_caveat、审计/规则事实里的 boundary 标记或显式文案。"""
    caveat = getattr(finding, "evidence_caveat", None)
    if isinstance(caveat, str) and caveat.strip():
        return True
    if _nonempty_signal(getattr(finding, "evidence_boundary", None)):
        return True
    reason_code = str(getattr(finding, "human_review_reason", "") or "").strip().lower()
    if reason_code in {"evidence_boundary", "evidence_limit", "boundary"} or "evidence_boundary" in reason_code:
        return True
    for source_name in ("arbitration", "rule_facts"):
        source = getattr(finding, source_name, None)
        if isinstance(source, Mapping):
            for key in ("evidence_boundary", "evidence_limit", "boundary"):
                if _nonempty_signal(source.get(key)):
                    return True
    uncertainty = getattr(finding, "uncertainty", None)
    if isinstance(uncertainty, str) and ("证据边界" in uncertainty or "evidence_boundary" in uncertainty.lower()):
        return True
    return False


def should_trigger(finding: Any, cfg: Optional[Mapping[str, Any]] = None) -> bool:
    """判断某个 finding 是否进入第二意见影子评估；默认关闭。

    配置键（dict；未知键忽略）：
      * ``enabled``: 默认 False；必须显式为真才启用（也接受 ``mode="shadow"``）。
      * ``trigger_on_uncertain``: 默认 True（仅当已启用）；仅
        ``status == "uncertain"`` 触发。
      * ``trigger_on_conflict``: 默认 False；开启后 ``_has_conflict`` 命中才
        能在非 uncertain 状态触发（disagreement 非空、审计含冲突键，或
        analysis_severity 与最终 severity 不一致）。
      * ``trigger_on_evidence_boundary``: 默认 False；开启后
        ``evidence_caveat`` 非空、审计/rule_facts 含 evidence_boundary 标记、
        human_review_reason 为证据边界码，或 uncertainty 明示「证据边界」时
        触发。
      * ``low_confidence_threshold``: 默认 None（关闭该条件）；显式给出数值
        后，``confidence < threshold`` 触发（严格小于）。

    默认 cfg（None / {} / enabled=False）无论如何都返回 False，不会触发。
    """
    config = _config(cfg)
    if not _is_enabled(config):
        return False

    status = _normalize_status(getattr(finding, "status", None))
    if _flag(config.get("trigger_on_uncertain"), True) and status == UNCERTAIN:
        return True
    if _flag(config.get("trigger_on_conflict"), False) and _has_conflict(finding):
        return True
    if _flag(config.get("trigger_on_evidence_boundary"), False) and _has_evidence_boundary(finding):
        return True
    threshold_raw = config.get("low_confidence_threshold")
    if threshold_raw is not None and not isinstance(threshold_raw, bool):
        try:
            threshold = float(threshold_raw)
        except (TypeError, ValueError):
            threshold = None
        if threshold is not None and math.isfinite(threshold):
            confidence = _orig_confidence(finding)
            if confidence < threshold:
                return True
    return False


# ---------------------------------------------------------------------------
# independence 归一化
# ---------------------------------------------------------------------------
def _normalize_independence(independence: Any) -> Dict[str, Any]:
    """独立验证必须显式声明为 ``{"independent": True, "reasons": [...]}``。

    r896 SO-02: a bare bool (or a mapping without reasons) is NOT independent;
    previously bare True granted ``second_opinion:independent``.
    """
    if isinstance(independence, Mapping):
        independent = independence.get("independent") is True
        raw_reasons = independence.get("reasons")
        reasons: List[str] = []
        if isinstance(raw_reasons, str):
            if raw_reasons.strip():
                reasons = [raw_reasons.strip()]
        elif isinstance(raw_reasons, (list, tuple, set)):
            reasons = [str(item).strip() for item in raw_reasons if str(item).strip()]
        if independent and not reasons:
            independent = False
            reasons = ["independence_reasons_missing"]
        if not independent and not reasons:
            reasons = ["independence_not_established"]
        return {"independent": independent, "reasons": reasons}
    if isinstance(independence, bool):
        return {"independent": False, "reasons": ["independence_must_be_declared_as_mapping"]}
    return {"independent": False, "reasons": ["independence_unspecified"]}


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------
def summarize_second_opinion(result: Mapping[str, Any]) -> Dict[str, int]:
    """返回 counts：triggered / applied / upgrade_blocked / facts_reentered / fallback。

    以 evaluations 为准重新统计；拿不到 evaluations 时退回 result["counts"]。
    """
    counts = {key: 0 for key in _COUNTER_KEYS}
    if not isinstance(result, Mapping):
        return counts
    evaluations = result.get("evaluations")
    if isinstance(evaluations, (list, tuple)):
        for evaluation in evaluations:
            if not isinstance(evaluation, Mapping):
                continue
            if evaluation.get("triggered", True):
                counts["triggered"] += 1
            for key in ("applied", "upgrade_blocked", "facts_reentered", "fallback"):
                if evaluation.get(key) is True:
                    counts[key] += 1
        return counts
    raw_counts = result.get("counts")
    if isinstance(raw_counts, Mapping):
        for key in _COUNTER_KEYS:
            try:
                counts[key] = int(raw_counts.get(key, 0) or 0)
            except (TypeError, ValueError):
                counts[key] = 0
    return counts


# ---------------------------------------------------------------------------
# 输入复制 / 答案定位
# ---------------------------------------------------------------------------
def _copy_finding(raw: Any) -> RiskFinding:
    if isinstance(raw, Mapping):
        data = copy.deepcopy(dict(raw))
        identity = data.get("finding_id", data.get("id"))
        finding = RiskFinding.from_dict(data)
        if identity is not None:
            try:
                setattr(finding, "finding_id", identity)
            except Exception:  # pragma: no cover - 只影响 key 定位，不影响安全语义
                pass
        return finding
    if isinstance(raw, RiskFinding):
        return copy.deepcopy(raw)
    raise TypeError("findings 里的元素必须是 RiskFinding 或 dict")


def _candidate_keys(finding: Any, index: int) -> List[Any]:
    keys: List[Any] = []

    def add(key: Any) -> None:
        if key is None or isinstance(key, bool):
            return
        if isinstance(key, str) and not key.strip():
            return
        try:
            hash(key)
        except TypeError:
            return
        if key not in keys:
            keys.append(key)

    for attr in ("finding_id", "id"):
        try:
            add(getattr(finding, attr, None))
        except Exception:
            pass
    audit = getattr(finding, "arbitration", None)
    if isinstance(audit, Mapping):
        add(audit.get("finding_id"))
        add(audit.get("id"))
    add(getattr(finding, "instance_id", None))
    add(getattr(finding, "rule_id", None))
    rule_ids = getattr(finding, "rule_ids", None)
    if isinstance(rule_ids, (list, tuple)):
        for rule_id in rule_ids:
            add(rule_id)
    add(getattr(finding, "risk_type", None))
    add(str(index))
    add(index)
    return keys


def _lookup_answer(
    finding: Any, index: int, answers_by_id: Any
) -> Tuple[Optional[Any], Optional[Any], bool, Any]:
    """按 id 定位答案；返回 (matched_key, answer, found, primary_key)。"""
    keys = _candidate_keys(finding, index)
    primary_key = keys[0] if keys else index
    if answers_by_id is None:
        return None, None, False, primary_key
    if isinstance(answers_by_id, Mapping):
        for key in keys:
            if key in answers_by_id:
                return key, answers_by_id[key], True, primary_key
        return None, None, False, primary_key
    if isinstance(answers_by_id, Sequence) and not isinstance(answers_by_id, (str, bytes, bytearray)):
        if 0 <= index < len(answers_by_id):
            return index, answers_by_id[index], True, primary_key
    return None, None, False, primary_key


# ---------------------------------------------------------------------------
# 审计写回
# ---------------------------------------------------------------------------
def _audit_with_input(finding: Any) -> Dict[str, Any]:
    """仿 post_arbitration_audit._audit_with_input：保留原始仲裁输入快照。"""
    audit = copy.deepcopy(getattr(finding, "arbitration", {}) or {})
    if not isinstance(audit, dict):
        audit = {}
    if "input" not in audit:
        snapshot = finding.to_dict() if hasattr(finding, "to_dict") else {}
        snapshot.pop("arbitration", None)
        if not snapshot.get("rule_id"):
            rule_ids = list(getattr(finding, "rule_ids", []) or [])
            snapshot["rule_id"] = getattr(finding, "rule_id", "") or (rule_ids[0] if rule_ids else "")
            snapshot.setdefault("matched_rule_ids", rule_ids)
        audit["input"] = snapshot
    return audit


def _attach_record(finding: Any, record: Dict[str, Any]) -> None:
    audit = _audit_with_input(finding)
    record_copy = copy.deepcopy(record)
    audit["second_opinion"] = record_copy
    history = audit.get("second_opinion_history")
    if not isinstance(history, list):
        history = []
    history.append(copy.deepcopy(record_copy))
    audit["second_opinion_history"] = history
    finding.arbitration = audit


def _apply_weaker_finding_with_audit(
    finding: Any,
    *,
    target_status: str,
    severity: str,
    confidence_cap: Optional[float],
    source: str,
    reason: str,
    verdict_label: str,
    review_verdict: str,
    action: str = "downgrade",
    append_uncertainty: Optional[str] = None,
) -> Any:
    """仿 downgrade_with_audit 的同构写回助手：用于 rejected/warning/同状态软化。

    downgrade_with_audit 固定写到 uncertain；这里保留同样的审计键与快照语义，
    但允许目标 status 为 rejected / warning / confirmed。所有数值只降不升。
    """
    before = _snapshot(finding)
    audit = _audit_with_input(finding)
    finding.status = target_status
    finding.severity = severity
    if review_verdict is not None:
        finding.review_verdict = review_verdict
    if str(getattr(finding, "rule_status", "") or ""):
        # R11-EVAL-07：只弱化 → rule_status 只能取更弱的（不能 uncertain→confirmed / rejected→uncertain）
        _cand_rule = target_status if target_status in (CONFIRMED, WARNING) else UNCERTAIN
        _cur_rule = str(getattr(finding, "rule_status") or "")
        if _STATUS_RANK.get(_cand_rule, 1) < _STATUS_RANK.get(_cur_rule, 1):
            finding.rule_status = _cand_rule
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
        "verdict": verdict_label,
        "reason": reason,
        "source": source,
    }
    audit["selected_source"] = source
    audit["reason"] = reason
    record_post_arbitration(audit, {  # R11-EVAL-08：旧条目进 post_arbitration_history
        "source": source,
        "action": action,
        "before": before,
        "after": _snapshot(finding),
        "needs_human_review": True,
    })
    finding.arbitration = audit
    return finding


# ---------------------------------------------------------------------------
# evaluate_second_opinion
# ---------------------------------------------------------------------------
def evaluate_second_opinion(
    findings: Any,
    answers_by_id: Any,
    *,
    independence: Any,
    facts_evaluator: Optional[Callable[[RiskFinding, Any], Any]] = None,
    timeout: bool = False,
    budget_exhausted: bool = False,
) -> Dict[str, Any]:
    """对已触发（已通过 should_trigger）的 findings 运行第二意见影子评估。

    参数
    ----
    findings:
        ``RiskFinding`` 列表（也接受 dict，会转成 RiskFinding 副本）。
    answers_by_id:
        答案映射：``{finding_id: {"verdict": ..., "reason": ..., "facts"?: ...}}``。
        查找键依次尝试：finding_id / id（动态属性或 arbitration）→
        instance_id → rule_id → rule_ids 各项 → risk_type → str(index) →
        index；也接受与 findings 等长的答案序列（按位置）。
    independence:
        必须显式 ``{"independent": True, "reasons": [...]}``（reasons 非空）；
        裸 bool 或缺 reasons 一律按非独立处理。
    facts_evaluator:
        facts-only 答案的回调 ``facts_evaluator(finding, facts)``，返回
        ``{status, severity?, confidence?, evidence?, rule_id?}`` 或 None。
        回调拿到的 finding/facts 都是副本，异常会被捕获并走 fallback。
    timeout / budget_exhausted:
        任一为真：不调用回调、不采纳任何答案，全部回退原 finding（状态不变）
        并记 fallback 审计与计数。

    返回（dict）
    -----------
    - ``mode``: "shadow_only"
    - ``independence``: {"independent": bool, "reasons": [...]}
    - ``findings``: 新的 RiskFinding 副本列表（与输入等长、同序），绝不返回
      原始对象；调用方自行决定是否 shadow 采用。
    - ``evaluations``: 每个 finding 一条决策记录（triggered/applied/
      upgrade_blocked/facts_reentered/fallback 等标志、before/after、理由）。
    - ``counts``: summarize_second_opinion(result) 的五个计数。
    - ``failure_counts`` / ``outcome_counts``: 失败原因与结果分类的细分。

    纯函数：不修改 findings、answers_by_id、facts，也不修改全局状态；
    唯一的外部调用是调用方传入的 facts_evaluator。
    """
    independence_view = _normalize_independence(independence)
    independent = bool(independence_view["independent"])
    independence_reasons = list(independence_view["reasons"])
    items = list(findings) if findings is not None else []
    timeout_flag = _flag(timeout, False)
    budget_flag = _flag(budget_exhausted, False)

    evaluations: List[Dict[str, Any]] = []
    output_findings: List[RiskFinding] = []
    failure_counts: Dict[str, int] = {}
    outcome_counts: Dict[str, int] = {}

    for index, raw in enumerate(items):
        working = _copy_finding(raw)
        matched_key, answer, answer_found, primary_key = _lookup_answer(working, index, answers_by_id)
        record = _evaluate_one(
            working,
            index=index,
            primary_key=primary_key,
            matched_key=matched_key,
            answer=answer,
            answer_found=answer_found,
            independent=independent,
            independence_reasons=independence_reasons,
            facts_evaluator=facts_evaluator,
            timeout=timeout_flag,
            budget_exhausted=budget_flag,
        )
        evaluations.append(record)
        output_findings.append(working)
        for code in record.get("fallback_reasons", []):
            failure_counts[code] = failure_counts.get(code, 0) + 1
        outcome = str(record.get("outcome") or "unknown")
        outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1

    result: Dict[str, Any] = {
        "mode": SECOND_OPINION_MODE,
        "independence": {
            "independent": independent,
            "reasons": list(independence_reasons),
        },
        "findings": output_findings,
        "evaluations": evaluations,
        "failure_counts": failure_counts,
        "outcome_counts": outcome_counts,
    }
    result["counts"] = summarize_second_opinion(result)
    return result


def _new_record(
    *, index: int, primary_key: Any, matched_key: Any, independent: bool, independence_reasons: List[str],
    before: Dict[str, Any], evidence_before: Any, rule_id_before: Any, rule_ids_before: Any, prior_post: Any,
) -> Dict[str, Any]:
    return {
        "mode": SECOND_OPINION_MODE,
        "index": index,
        "finding_key": primary_key,
        "matched_answer_key": matched_key,
        "triggered": True,
        "kind": None,
        "verdict": None,
        "origin": None,
        "outcome": None,
        "action": None,
        "source": None,
        "independent": bool(independent),
        "independence_reasons": list(independence_reasons),
        "applied": False,
        "upgrade_blocked": False,
        "facts_reentered": False,
        "fallback": False,
        "fallback_reasons": [],
        "blocked_reasons": [],
        "reason": "",
        "audit_reason": "",
        "before": copy.deepcopy(before),
        "after": None,
        "needs_human_review": None,
        "evidence_before": copy.deepcopy(evidence_before),
        "evidence_after": None,
        "rule_id_before": copy.deepcopy(rule_id_before),
        "rule_id_after": None,
        "rule_ids_before": copy.deepcopy(rule_ids_before),
        "rule_ids_after": None,
        "facts": None,
        "candidate": None,
        "facts_callback_called": False,
        "prior_post_arbitration": copy.deepcopy(prior_post),
    }


def _evaluate_one(
    finding: RiskFinding,
    *,
    index: int,
    primary_key: Any,
    matched_key: Any,
    answer: Any,
    answer_found: bool,
    independent: bool,
    independence_reasons: List[str],
    facts_evaluator: Optional[Callable[[RiskFinding, Any], Any]],
    timeout: bool,
    budget_exhausted: bool,
) -> Dict[str, Any]:
    before = _snapshot(finding)
    existing_audit = getattr(finding, "arbitration", None)
    prior_post = (
        copy.deepcopy(existing_audit.get("post_arbitration"))
        if isinstance(existing_audit, Mapping) and existing_audit.get("post_arbitration") is not None
        else None
    )
    evidence_before = getattr(finding, "evidence", None)
    rule_id_before = getattr(finding, "rule_id", None)
    rule_ids_before = copy.deepcopy(getattr(finding, "rule_ids", None))
    record = _new_record(
        index=index,
        primary_key=primary_key,
        matched_key=matched_key,
        independent=independent,
        independence_reasons=independence_reasons,
        before=before,
        evidence_before=evidence_before,
        rule_id_before=rule_id_before,
        rule_ids_before=rule_ids_before,
        prior_post=prior_post,
    )
    ctx: Dict[str, Any] = {
        "finding": finding,
        "record": record,
        "independent": independent,
        "independence_reasons": list(independence_reasons),
        "before": before,
        "prior_post": prior_post,
        "facts_evaluator": facts_evaluator,
    }

    # 1) 超时 / 预算耗尽：无论有没有答案，一律回退原 finding。
    global_fallbacks: List[str] = []
    if timeout:
        global_fallbacks.append("timeout")
    if budget_exhausted:
        global_fallbacks.append("budget_exhausted")
    if global_fallbacks:
        detail = "第二意见执行未完成（" + "、".join(global_fallbacks) + "），回退原 finding，不改状态"
        return _finish_fallback(ctx, global_fallbacks, detail, kind="none", origin="failure")

    # 2) 答案缺失/非法。
    if not answer_found:
        return _finish_fallback(
            ctx, ["no_answer"], "未提供第二意见答案，回退原 finding，不改状态", kind="none", origin="failure"
        )
    if not isinstance(answer, Mapping):
        return _finish_fallback(
            ctx, ["invalid_answer"], "第二意见答案不是对象，回退原 finding，不改状态", kind="none", origin="failure"
        )
    answer_copy = copy.deepcopy(dict(answer))
    verdict_raw = answer_copy.get("verdict")
    answer_reason = _answer_reason(answer_copy)
    facts_present = "facts" in answer_copy and answer_copy.get("facts") is not None

    if verdict_raw is not None and not isinstance(verdict_raw, str):
        return _finish_fallback(
            ctx, ["invalid_answer"], "第二意见 verdict 不是字符串，回退原 finding，不改状态",
            kind="none", origin="failure",
        )
    verdict_text = str(verdict_raw or "").strip().lower()
    if not verdict_text:
        # facts-only：不能直接造 finding，只允许走 facts_evaluator 回调重入。
        if facts_present:
            return _evaluate_facts_only(ctx, answer_copy, facts=answer_copy.get("facts"), answer_reason=answer_reason)
        return _finish_fallback(
            ctx, ["missing_verdict"], "第二意见答案既无 verdict 也无 facts，回退原 finding，不改状态",
            kind="none", origin="failure",
        )
    verdict = _ANSWER_VERDICT_ALIASES.get(verdict_text)
    if verdict is None:
        return _finish_fallback(
            ctx, ["unknown_verdict"], f"未知的第二意见 verdict：{verdict_raw!r}，回退原 finding，不改状态",
            kind="verdict", verdict=verdict_text, origin="answer", answer_fallback_reason=answer_reason,
        )
    return _evaluate_verdict(
        ctx,
        answer_copy,
        verdict=verdict,
        verdict_text=verdict_text,
        answer_reason=answer_reason,
        facts_present=facts_present,
    )


def _answer_reason(answer: Mapping[str, Any]) -> str:
    raw = answer.get("reason")
    if raw is None:
        return ""
    return str(raw).strip()


def _source_for_answer(independent: bool) -> str:
    return SOURCE_INDEPENDENT if independent else SOURCE_NON_INDEPENDENT


def _parse_proposals(answer: Mapping[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """解析答案里可选的 severity / confidence 提议；非法则整条答案按失败回退。"""
    proposals: Dict[str, Any] = {"severity": None, "confidence": None}
    severity_raw = answer.get("severity")
    if severity_raw not in (None, ""):
        severity = str(severity_raw).strip().lower()
        if severity not in _SEVERITY_RANK:
            return None, "invalid_severity"
        proposals["severity"] = severity
    confidence_raw = answer.get("confidence")
    if confidence_raw not in (None, ""):
        confidence, error = _coerce_confidence(confidence_raw)
        if error:
            return None, error
        proposals["confidence"] = confidence
    return proposals, None


def _parse_candidate(raw: Any) -> Tuple[Optional[Dict[str, Any]], Optional[Any], Optional[str]]:
    """校验 facts_evaluator 候选；返回 (candidate, raw_copy, error_code)。"""
    if not isinstance(raw, Mapping):
        return None, None, "invalid_candidate"
    if len(raw) == 0:
        return None, None, None  # 空候选：不是失败，只是没有候选
    status = _normalize_status(raw.get("status"))
    if status not in _VALID_CANDIDATE_STATUSES:
        return None, None, "invalid_candidate_status"
    severity = None
    severity_raw = raw.get("severity")
    if severity_raw not in (None, ""):
        severity = str(severity_raw).strip().lower()
        if severity not in _SEVERITY_RANK:
            return None, None, "invalid_candidate_severity"
    confidence = None
    confidence_raw = raw.get("confidence")
    if confidence_raw not in (None, ""):
        confidence, error = _coerce_confidence(confidence_raw)
        if error:
            return None, None, "invalid_candidate_confidence"
    evidence_raw = raw.get("evidence")
    evidence = None
    if evidence_raw is not None:
        if not isinstance(evidence_raw, str):
            return None, None, "invalid_candidate_evidence"
        evidence = evidence_raw if evidence_raw.strip() else None
    rule_id_raw = raw.get("rule_id")
    rule_id = None
    if rule_id_raw is not None:
        if not isinstance(rule_id_raw, str):
            return None, None, "invalid_candidate_rule_id"
        rule_id = rule_id_raw if rule_id_raw.strip() else None
    candidate = {
        "status": status,
        "severity": severity,
        "confidence": confidence,
        "evidence": evidence,
        "rule_id": rule_id,
    }
    return candidate, copy.deepcopy(dict(raw)), None


# ---- 各结局的收尾写手 ------------------------------------------------------
def _finish_noop(
    ctx: Dict[str, Any],
    *,
    outcome: str,
    action: str,
    kind: str,
    verdict: Optional[str],
    origin: str,
    source: str,
    answer_reason: str = "",
    detail: str = "",
    facts: Any = None,
    candidate: Any = None,
    facts_reentered: bool = False,
) -> Dict[str, Any]:
    """有效但无实际改动的答案：不碰 finding 的任何状态字段，也不写 arbitration。"""
    finding = ctx["finding"]
    record = ctx["record"]
    record.update(
        {
            "kind": kind,
            "verdict": verdict,
            "origin": origin,
            "outcome": outcome,
            "action": action,
            "source": source,
            "applied": False,
            "upgrade_blocked": False,
            "facts_reentered": bool(facts_reentered),
            "fallback": False,
            "fallback_reasons": [],
            "blocked_reasons": [],
            "reason": answer_reason or detail,
            "audit_reason": detail or answer_reason,
            "before": copy.deepcopy(ctx["before"]),
            "after": _snapshot(finding),
            "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
            "evidence_after": getattr(finding, "evidence", None),
            "rule_id_after": getattr(finding, "rule_id", None),
            "rule_ids_after": copy.deepcopy(getattr(finding, "rule_ids", None)),
            "facts": copy.deepcopy(facts) if facts is not None else None,
            "candidate": copy.deepcopy(candidate) if candidate is not None else None,
        }
    )
    return record


def _finish_fallback(
    ctx: Dict[str, Any],
    fallback_reasons: List[str],
    detail: str,
    *,
    kind: str = "none",
    verdict: Optional[str] = None,
    origin: str = "failure",
    reason: str = "",
    answer_fallback_reason: str = "",
) -> Dict[str, Any]:
    """失败回退：状态字段一个都不动；只写 fallback 审计并计数。"""
    finding = ctx["finding"]
    record = ctx["record"]
    after = _snapshot(finding)
    audit = _audit_with_input(finding)
    prior = {
        "review_opinion": copy.deepcopy(audit.get("review_opinion")),
        "selected_source": audit.get("selected_source"),
        "reason": audit.get("reason"),
    }
    record_post_arbitration(audit, {  # R11-EVAL-08
        "source": SOURCE_FALLBACK,
        "action": "fallback",
        "before": copy.deepcopy(ctx["before"]),
        "after": after,
        "reason": detail,
        "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
        "independent": bool(ctx["independent"]),
        "fallback_reasons": list(fallback_reasons),
    })
    audit["second_opinion_fallback"] = {
        "source": SOURCE_FALLBACK,
        "fallback_reasons": list(fallback_reasons),
        "reason": detail,
        "independent": bool(ctx["independent"]),
        "independence_reasons": list(ctx["independence_reasons"]),
        "before": copy.deepcopy(ctx["before"]),
        "after": after,
        "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
        "prior": prior,
        "prior_post_arbitration": copy.deepcopy(ctx["prior_post"]),
    }
    finding.arbitration = audit
    record.update(
        {
            "kind": kind,
            "verdict": verdict,
            "origin": origin,
            "outcome": "fallback",
            "action": "fallback",
            "source": SOURCE_FALLBACK,
            "applied": False,
            "upgrade_blocked": False,
            "facts_reentered": False,
            "fallback": True,
            "fallback_reasons": list(fallback_reasons),
            "blocked_reasons": [],
            "reason": answer_fallback_reason or reason or detail,
            "audit_reason": detail,
            "before": copy.deepcopy(ctx["before"]),
            "after": after,
            "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
            "evidence_after": getattr(finding, "evidence", None),
            "rule_id_after": getattr(finding, "rule_id", None),
            "rule_ids_after": copy.deepcopy(getattr(finding, "rule_ids", None)),
        }
    )
    _attach_record(finding, record)
    return record


def _finish_blocked(
    ctx: Dict[str, Any],
    *,
    source: str,
    kind: str,
    verdict: Optional[str],
    origin: str,
    blocked_reasons: List[str],
    answer_reason: str,
    audit_reason: str,
    facts: Any = None,
    candidate: Any = None,
    facts_reentered: bool = False,
) -> Dict[str, Any]:
    """升级被拦：status/severity/confidence/rule_status/uncertainty 都不变，
    只标 review_verdict=upgrade_blocked、needs_human_review=True，并写满审计。
    """
    finding = ctx["finding"]
    record = ctx["record"]
    # 先在改动前固化原始仲裁输入，避免把本轮的 upgrade_blocked 标记写进 input 快照。
    audit = _audit_with_input(finding)
    finding.review_verdict = "upgrade_blocked"
    finding.needs_human_review = True
    after = _snapshot(finding)
    previous = {
        "review_opinion": copy.deepcopy(audit.get("review_opinion")),
        "selected_source": audit.get("selected_source"),
        "reason": audit.get("reason"),
        "review_verdict": ctx["before"].get("review_verdict"),
        "needs_human_review": ctx["before"].get("needs_human_review"),
    }
    audit["review_opinion"] = {
        "verdict": "upgrade_blocked",
        "reason": audit_reason,
        "source": source,
        "independent": bool(ctx["independent"]),
        "independence_reasons": list(ctx["independence_reasons"]),
        "second_opinion_verdict": verdict,
        "origin": origin,
        "blocked_reasons": list(blocked_reasons),
        "upgrade_blocked": True,
    }
    audit["selected_source"] = source
    audit["reason"] = audit_reason
    blocked_audit: Dict[str, Any] = {
        "source": source,
        "independent": bool(ctx["independent"]),
        "independence_reasons": list(ctx["independence_reasons"]),
        "verdict": verdict,
        "origin": origin,
        "blocked_reasons": list(blocked_reasons),
        "reason": audit_reason,
        "before": copy.deepcopy(ctx["before"]),
        "after": after,
        "needs_human_review": True,
        "facts_reentered": bool(facts_reentered),
        "previous": previous,
        "prior_post_arbitration": copy.deepcopy(ctx["prior_post"]),
    }
    if candidate is not None:
        blocked_audit["candidate"] = copy.deepcopy(candidate)
    audit["upgrade_blocked"] = blocked_audit
    record_post_arbitration(audit, {  # R11-EVAL-08
        "source": source,
        "action": "upgrade_blocked",
        "before": copy.deepcopy(ctx["before"]),
        "after": after,
        "reason": audit_reason,
        "needs_human_review": True,
        "independent": bool(ctx["independent"]),
        "second_opinion_verdict": verdict,
        "origin": origin,
        "blocked_reasons": list(blocked_reasons),
        "facts_reentry": bool(facts_reentered),
    })
    finding.arbitration = audit
    record.update(
        {
            "kind": kind,
            "verdict": verdict,
            "origin": origin,
            "outcome": "upgrade_blocked",
            "action": "upgrade_blocked",
            "source": source,
            "applied": False,
            "upgrade_blocked": True,
            "facts_reentered": bool(facts_reentered),
            "fallback": False,
            "fallback_reasons": [],
            "blocked_reasons": list(blocked_reasons),
            "reason": answer_reason or audit_reason,
            "audit_reason": audit_reason,
            "before": copy.deepcopy(ctx["before"]),
            "after": after,
            "needs_human_review": True,
            "evidence_after": getattr(finding, "evidence", None),
            "rule_id_after": getattr(finding, "rule_id", None),
            "rule_ids_after": copy.deepcopy(getattr(finding, "rule_ids", None)),
            "facts": copy.deepcopy(facts) if facts is not None else None,
            "candidate": copy.deepcopy(candidate) if candidate is not None else None,
        }
    )
    _attach_record(finding, record)
    return record


def _writeback(
    ctx: Dict[str, Any],
    *,
    target: str,
    severity: str,
    confidence_cap: Optional[float],
    source: str,
    reason: str,
    verdict_label: str,
    review_verdict: str,
    action: str,
    note: str,
) -> None:
    finding = ctx["finding"]
    if target == UNCERTAIN:
        downgrade_with_audit(
            finding,
            source=source,
            reason=reason,
            verdict=UNCERTAIN,
            review_verdict=review_verdict,
            confidence_cap=confidence_cap,
            append_uncertainty=note,
        )
    else:
        _apply_weaker_finding_with_audit(
            finding,
            target_status=target,
            severity=severity,
            confidence_cap=confidence_cap,
            source=source,
            reason=reason,
            verdict_label=verdict_label,
            review_verdict=review_verdict,
            action=action,
            append_uncertainty=note,
        )


def _finish_applied(
    ctx: Dict[str, Any],
    *,
    target: str,
    source: str,
    kind: str,
    verdict: Optional[str],
    origin: str,
    answer_reason: str,
    audit_reason: str,
    facts: Any = None,
    candidate: Any = None,
    facts_reentered: bool = False,
) -> Dict[str, Any]:
    """已生效的写回：补齐独立证据标记、needs_human_review 与 second_opinion 记录。"""
    finding = ctx["finding"]
    record = ctx["record"]
    after = _snapshot(finding)
    audit = _audit_with_input(finding)
    review_opinion = audit.get("review_opinion")
    if not isinstance(review_opinion, dict):
        review_opinion = {}
    review_opinion.update(
        {
            "independent": bool(ctx["independent"]),
            "independence_reasons": list(ctx["independence_reasons"]),
            "second_opinion_verdict": verdict,
            "origin": origin,
            "upgrade_blocked": False,
            "facts_reentry": bool(facts_reentered),
        }
    )
    audit["review_opinion"] = review_opinion
    post_arbitration = audit.get("post_arbitration")
    if isinstance(post_arbitration, dict):
        post_arbitration.update(
            {
                "independent": bool(ctx["independent"]),
                "second_opinion_verdict": verdict,
                "origin": origin,
                "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
                "facts_reentry": bool(facts_reentered),
            }
        )
        if candidate is not None:
            post_arbitration["candidate_status"] = candidate.get("status")
    audit["selected_source"] = source
    finding.arbitration = audit
    record.update(
        {
            "kind": kind,
            "verdict": verdict,
            "origin": origin,
            "outcome": "applied",
            "action": post_arbitration.get("action") if isinstance(post_arbitration, dict) else None,
            "source": source,
            "applied": True,
            "upgrade_blocked": False,
            "facts_reentered": bool(facts_reentered),
            "fallback": False,
            "fallback_reasons": [],
            "blocked_reasons": [],
            "reason": answer_reason or audit_reason,
            "audit_reason": audit_reason,
            "before": copy.deepcopy(ctx["before"]),
            "after": after,
            "needs_human_review": bool(getattr(finding, "needs_human_review", False)),
            "evidence_after": getattr(finding, "evidence", None),
            "rule_id_after": getattr(finding, "rule_id", None),
            "rule_ids_after": copy.deepcopy(getattr(finding, "rule_ids", None)),
            "facts": copy.deepcopy(facts) if facts is not None else None,
            "candidate": copy.deepcopy(candidate) if candidate is not None else None,
        }
    )
    _attach_record(finding, record)
    return record


# ---- verdict 答案路径 ------------------------------------------------------
def _evaluate_verdict(
    ctx: Dict[str, Any],
    answer: Mapping[str, Any],
    *,
    verdict: str,
    verdict_text: str,
    answer_reason: str,
    facts_present: bool,
) -> Dict[str, Any]:
    finding = ctx["finding"]
    independent = bool(ctx["independent"])
    source = _source_for_answer(independent)
    origin = "answer"
    facts = copy.deepcopy(answer.get("facts")) if facts_present else None
    kind = "verdict"

    original_status = _normalize_status(getattr(finding, "status", None))
    original_severity = _normalize_severity(getattr(finding, "severity", None))
    original_confidence = _orig_confidence(finding)
    proposals, error = _parse_proposals(answer)
    if error:
        return _finish_fallback(
            ctx, [error], f"第二意见答案字段非法（{error}），回退原 finding，不改状态",
            kind=kind, verdict=verdict, origin=origin, answer_fallback_reason=answer_reason,
        )
    assert proposals is not None

    blocked: List[str] = []

    def check_attribute_upgrades() -> None:
        proposed_severity = proposals["severity"]
        if proposed_severity is not None and _severity_rank(proposed_severity) > _severity_rank(original_severity):
            blocked.append(f"severity_upgrade:{original_severity}->{proposed_severity}")
        proposed_confidence = proposals["confidence"]
        if proposed_confidence is not None and proposed_confidence > original_confidence + _EPS:
            blocked.append(f"confidence_upgrade:{original_confidence}->{proposed_confidence}")

    if verdict == "confirm":
        # confirm 只能维持原 confirmed 结论；非独立来源不得用来确认。
        if not independent:
            blocked.append("non_independent_confirm_not_allowed")
        if original_status != CONFIRMED:
            blocked.append(f"confirm_on_non_definite_status:{original_status or 'empty'}")
        check_attribute_upgrades()
        if blocked:
            audit_reason = (
                "第二意见 confirm 升级被拦截："
                + "；".join(blocked)
                + (f"（{answer_reason}）" if answer_reason else "")
            )
            return _finish_blocked(
                ctx,
                source=source,
                kind=kind,
                verdict=verdict,
                origin=origin,
                blocked_reasons=blocked,
                answer_reason=answer_reason,
                audit_reason=audit_reason,
                facts=facts,
            )
        return _finish_noop(
            ctx,
            outcome="confirm_maintained",
            action="confirm_maintained",
            kind=kind,
            verdict=verdict,
            origin=origin,
            source=source,
            answer_reason=answer_reason,
            detail="独立第二意见 confirm 维持原 confirmed 结论，不改状态",
            facts=facts,
        )

    target = UNCERTAIN if verdict in ("downgrade", "uncertain") else REJECTED
    # downgrade / reject / uncertain 也绝不能提升 status（r896 SO-01:
    # rejected 是误报，改回 uncertain 是重新激活，不是弱化）。
    status_upgrade = _status_upgrade_reason(original_status, target)
    if status_upgrade:
        blocked.append(status_upgrade)
    check_attribute_upgrades()
    if blocked:
        audit_reason = (
            f"第二意见 {verdict} 升级被拦截："
            + "；".join(blocked)
            + (f"（{answer_reason}）" if answer_reason else "")
        )
        return _finish_blocked(
            ctx,
            source=source,
            kind=kind,
            verdict=verdict,
            origin=origin,
            blocked_reasons=blocked,
            answer_reason=answer_reason,
            audit_reason=audit_reason,
            facts=facts,
        )

    same_status = original_status == target
    if same_status:
        effective = False
        if proposals["severity"] is not None and _severity_rank(proposals["severity"]) < _severity_rank(original_severity):
            effective = True
        if proposals["confidence"] is not None and proposals["confidence"] < original_confidence - _EPS:
            effective = True
        if not effective:
            return _finish_noop(
                ctx,
                outcome="noop",
                action="noop",
                kind=kind,
                verdict=verdict,
                origin=origin,
                source=source,
                answer_reason=answer_reason,
                detail=f"第二意见 verdict={verdict} 未改变原 {target} 状态（无功答案）",
                facts=facts,
            )

    default_cap = DOWNGRADE_CONFIDENCE_CAP if target == UNCERTAIN else REJECT_CONFIDENCE_CAP
    confidence_cap = default_cap if proposals["confidence"] is None else min(default_cap, proposals["confidence"])
    label = "独立" if independent else "非独立/同源，仅可降级"
    note = f"第二意见（{label}）：{answer_reason or verdict_text}"
    audit_reason = f"第二意见降级为 {target}：{answer_reason or '未提供理由'}（独立={independent}）"
    if target == UNCERTAIN:
        review_verdict = "second_opinion_downgrade" if verdict == "downgrade" else "second_opinion_uncertain"
        action = "downgrade"
    else:
        review_verdict = "second_opinion_reject"
        action = "reject"
    _writeback(
        ctx,
        target=target,
        severity=UNCERTAIN,
        confidence_cap=confidence_cap,
        source=source,
        reason=audit_reason,
        verdict_label=target,
        review_verdict=review_verdict,
        action=action,
        note=note,
    )
    return _finish_applied(
        ctx,
        target=target,
        source=source,
        kind=kind,
        verdict=verdict,
        origin=origin,
        answer_reason=answer_reason,
        audit_reason=audit_reason,
        facts=facts,
        facts_reentered=False,
    )


# ---- facts-only 答案路径 ---------------------------------------------------
def _evaluate_facts_only(
    ctx: Dict[str, Any],
    answer: Mapping[str, Any],
    *,
    facts: Any,
    answer_reason: str,
) -> Dict[str, Any]:
    finding = ctx["finding"]
    independent = bool(ctx["independent"])
    origin = "facts_only"
    source = SOURCE_FACTS_REENTRY
    kind = "facts"
    evaluator = ctx.get("facts_evaluator")

    if not callable(evaluator):
        return _finish_noop(
            ctx,
            outcome="facts_no_evaluator",
            action="facts_not_adopted",
            kind=kind,
            verdict=None,
            origin=origin,
            source=source,
            answer_reason=answer_reason,
            detail="facts-only 答案没有 facts_evaluator 回调，不采纳、不造 finding",
            facts=facts,
        )
    try:
        raw_candidate = evaluator(copy.deepcopy(finding), copy.deepcopy(facts))
    except Exception as exc:  # noqa: BLE001 - 任何回调异常都必须回退，不能吞成“无意见”
        code = "evaluator_timeout" if isinstance(exc, TimeoutError) else "evaluator_error"
        detail = f"facts_evaluator 调用失败（{type(exc).__name__}: {exc}），回退原 finding，不改状态"
        return _finish_fallback(ctx, [code], detail, kind=kind, verdict=None, origin=origin, answer_fallback_reason=answer_reason)
    ctx["record"]["facts_callback_called"] = True
    if raw_candidate is None:
        return _finish_noop(
            ctx,
            outcome="facts_no_candidate",
            action="facts_not_adopted",
            kind=kind,
            verdict=None,
            origin=origin,
            source=source,
            answer_reason=answer_reason,
            detail="facts_evaluator 未返回候选，不采纳、不造 finding",
            facts=facts,
        )
    candidate, raw_copy, error = _parse_candidate(raw_candidate)
    if error:
        detail = f"facts_evaluator 返回的候选非法（{error}），回退原 finding，不改状态"
        return _finish_fallback(ctx, [error], detail, kind=kind, verdict=None, origin=origin, answer_fallback_reason=answer_reason)
    if candidate is None:
        return _finish_noop(
            ctx,
            outcome="facts_no_candidate",
            action="facts_not_adopted",
            kind=kind,
            verdict=None,
            origin=origin,
            source=source,
            answer_reason=answer_reason,
            detail="facts_evaluator 返回空候选，不采纳、不造 finding",
            facts=facts,
        )

    original_status = _normalize_status(getattr(finding, "status", None))
    original_severity = _normalize_severity(getattr(finding, "severity", None))
    original_confidence = _orig_confidence(finding)
    target = candidate["status"]

    blocked: List[str] = []
    status_upgrade = _status_upgrade_reason(original_status, target)
    if status_upgrade:
        blocked.append(status_upgrade)
    if candidate["severity"] is not None and _severity_rank(candidate["severity"]) > _severity_rank(original_severity):
        blocked.append(f"severity_upgrade:{original_severity}->{candidate['severity']}")
    if candidate["confidence"] is not None and candidate["confidence"] > original_confidence + _EPS:
        blocked.append(f"confidence_upgrade:{original_confidence}->{candidate['confidence']}")

    if blocked:
        audit_reason = (
            "facts-only 候选升级被拦截："
            + "；".join(blocked)
            + (f"（{answer_reason}）" if answer_reason else "")
        )
        return _finish_blocked(
            ctx,
            source=source,
            kind=kind,
            verdict=None,
            origin=origin,
            blocked_reasons=blocked,
            answer_reason=answer_reason,
            audit_reason=audit_reason,
            facts=facts,
            candidate=raw_copy,
            facts_reentered=True,
        )

    same_status = original_status == target
    effective = True
    if same_status:
        effective = False
        if candidate["severity"] is not None and _severity_rank(candidate["severity"]) < _severity_rank(original_severity):
            effective = True
        if candidate["confidence"] is not None and candidate["confidence"] < original_confidence - _EPS:
            effective = True
        if not effective:
            return _finish_noop(
                ctx,
                outcome="noop",
                action="noop",
                kind=kind,
                verdict=None,
                origin=origin,
                source=source,
                answer_reason=answer_reason,
                detail=f"facts 重入候选不高于原 {target} 状态且无实际弱化，不改写",
                facts=facts,
                candidate=candidate,
                facts_reentered=True,
            )

    if target == UNCERTAIN:
        base_cap = DOWNGRADE_CONFIDENCE_CAP
        severity_out = UNCERTAIN
        action = "downgrade"
        verdict_label = UNCERTAIN
    elif target == REJECTED:
        base_cap = REJECT_CONFIDENCE_CAP
        severity_out = UNCERTAIN
        action = "reject"
        verdict_label = REJECTED
    elif target == WARNING:
        if original_status == CONFIRMED:
            base_cap = DOWNGRADE_CONFIDENCE_CAP
            default_severity = "low" if _severity_rank(original_severity) >= 1 else original_severity
        else:
            base_cap = original_confidence
            default_severity = original_severity
        severity_out = candidate["severity"] if candidate["severity"] is not None else default_severity
        action = "downgrade"
        verdict_label = WARNING
    else:  # CONFIRMED 且原状态也是 CONFIRMED：只允许同状态软化
        base_cap = original_confidence
        severity_out = candidate["severity"] if candidate["severity"] is not None else original_severity
        action = "downgrade"
        verdict_label = CONFIRMED
    if candidate["confidence"] is not None:
        confidence_cap = min(base_cap, candidate["confidence"])
    else:
        confidence_cap = base_cap

    label = "独立" if independent else "非独立/同源，仅可降级"
    note = f"第二意见 facts 重入（{label}）：{answer_reason or '候选不高于原结论'}"
    audit_reason = (
        f"第二意见 facts 重入采纳候选为 {target}（独立={independent}）："
        + (answer_reason or candidate.get("evidence") or "候选不高于原结论")
    )
    _writeback(
        ctx,
        target=target,
        severity=severity_out,
        confidence_cap=confidence_cap,
        source=source,
        reason=audit_reason,
        verdict_label=verdict_label,
        review_verdict="second_opinion_facts_reentry",
        action=action,
        note=note,
    )
    # 只有在候选被采纳时才带回 evidence / rule_id；原来值保留在 second_opinion 记录里。
    if candidate["evidence"] is not None:
        finding.evidence = candidate["evidence"]
    if candidate["rule_id"] is not None:
        finding.rule_id = candidate["rule_id"]
        existing_rule_ids = getattr(finding, "rule_ids", None)
        if isinstance(existing_rule_ids, list) and candidate["rule_id"] not in existing_rule_ids:
            finding.rule_ids = list(existing_rule_ids) + [candidate["rule_id"]]
    return _finish_applied(
        ctx,
        target=target,
        source=source,
        kind=kind,
        verdict=None,
        origin=origin,
        answer_reason=answer_reason,
        audit_reason=audit_reason,
        facts=facts,
        candidate=candidate,
        facts_reentered=True,
    )


__all__ = [
    "SECOND_OPINION_MODE",
    "SOURCE_INDEPENDENT",
    "SOURCE_NON_INDEPENDENT",
    "SOURCE_FACTS_REENTRY",
    "SOURCE_FALLBACK",
    "DOWNGRADE_CONFIDENCE_CAP",
    "REJECT_CONFIDENCE_CAP",
    "should_trigger",
    "evaluate_second_opinion",
    "summarize_second_opinion",
]

"""确定性证据规则：把「描述的是规范操作/推断」的结论降级为不确定。

规则来自开发集里反复出现的误报描述（不是逐张调测试集）：

- R1 规范加热：证据写的是「加热设备 + 反应容器」，却没有提到周围的易燃物、敞口溶剂、
  洒漏——这类描述是正常加热操作（酒精灯加热烧杯、电热套加热烧瓶），不应判易燃风险。
- R2 台面水渍/反光：证据只提到水渍/反光/阴影/光斑，且用「可能/疑似」推断，
  又没有液流、大面积、倾倒、破碎这类硬证据——多是台面水渍或瓷砖反光，不是地面洒漏。
- R3 试剂靠推断：证据用了「不明液体/似乎/无法确定」等推断词，属于猜测而非看到的违规。

降级不是删除：条目仍在报告里，状态改为 uncertain 并注明命中了哪条规则，
人工复核时能看到系统「原本想报、后来自己压下去」的理由。
"""

import copy
from typing import Dict, List, Tuple

HEAT = ("加热", "酒精灯", "电热套", "加热板", "电炉", "回流", "蒸馏")
VESSEL = ("烧杯", "烧瓶", "锥形瓶", "试管", "反应瓶", "圆底瓶")
NEAR = ("周围", "旁边", "附近", "易燃物", "纸张", "溶剂瓶", "试剂瓶", "敞口", "洒", "泄漏")
#: W3-MISC-02：证据直接写明正在加热的是乙醇/丙酮等易燃物时，R1「未见周围易燃物」
#: 不成立。只靠 NEAR 的「旁边/周围」词会漏掉「酒精灯直热乙醇烧杯」这类真风险。
R1_FLAMMABLE = (
    "乙醇", "丙酮", "甲醇", "乙醚", "异丙醇", "乙酸乙酯", "有机溶剂",
    "易燃液体", "可燃液体", "易燃", "可燃",
)
SPILL_WEAK = ("水渍", "反光", "阴影", "光斑")
SPILL_MAYBE = ("可能", "疑似", "也许", "似乎")
SPILL_STRONG = ("液流", "大面积", "倾倒", "破碎", "液体滩")
INFER = ("不明液体", "似乎", "无法确定")
# R4：只凭「推测液体是什么」定易燃风险，且没描述任何看得见的燃料容器/点火条件
GUESS_SUBSTANCE = ("可能是易燃", "可能为易燃", "推测是易燃", "可能是乙醇", "可能是丙酮",
                   "可能为乙醇", "可能为丙酮")
VISIBLE_FUEL_CUE = ("周围", "旁边有", "附近有", "敞口", "泄漏", "洒", "溶剂瓶", "试剂瓶", "酒精灯")
# R5：试剂结论没有任何「看得见的违规」关键词，只有推断措辞
REAGENT_CONCRETE = ("无标签", "没有标签", "标签脱落", "标签缺失", "未封", "敞口", "混放",
                    "地面", "通道", "堆放", "遮挡", "超量", "倒置", "倾斜", "散落")
REAGENT_GUESS = ("可能", "似乎", "表明", "推测", "疑")

RULE_DESCRIPTIONS = {
    "R1": "证据描述的是规范加热操作（加热设备+反应容器，未见周围易燃物）",
    "R2": "证据是台面水渍/反光等弱迹象（无液流、倾倒、破碎等硬证据）",
    "R3": "试剂问题靠推断得出（不明液体/似乎/无法确定）",
    "R4": "易燃风险只凭「推测液体是乙醇/丙酮」得出，没有可见的燃料容器或泄漏",
    "R5": "试剂结论没有指出任何看得见的违规（无标签/敞口/混放/堆放等），只有推断",
}


def _hit(text: str, words) -> bool:
    return any(word in text for word in words)


def _matched_rules(risk_type: str, evidence: str) -> List[str]:
    """按优先级返回全部命中的规则（W3-MISC-09：apply_rules 需要跳过未启用的前序规则）。"""
    evidence = evidence or ""
    rules: List[str] = []
    if risk_type == "flammable_near_heat":
        if (_hit(evidence, HEAT) and _hit(evidence, VESSEL)
                and not _hit(evidence, NEAR) and not _hit(evidence, R1_FLAMMABLE)):
            rules.append("R1")
    if risk_type == "spill_or_obstruction":
        if _hit(evidence, SPILL_WEAK) and _hit(evidence, SPILL_MAYBE) \
                and not _hit(evidence, SPILL_STRONG):
            rules.append("R2")
    if risk_type == "flammable_near_heat":
        if _hit(evidence, GUESS_SUBSTANCE) and not _hit(evidence, VISIBLE_FUEL_CUE):
            rules.append("R4")
    if risk_type == "reagent_management":
        if _hit(evidence, INFER):
            rules.append("R3")
    if risk_type == "reagent_management":
        if _hit(evidence, REAGENT_GUESS) and not _hit(evidence, REAGENT_CONCRETE):
            rules.append("R5")
    return rules


def match_rule(risk_type: str, evidence: str) -> str:
    """返回命中的规则编号（按优先级取第一个）；没命中返回空串。"""
    rules = _matched_rules(risk_type, evidence)
    return rules[0] if rules else ""


#: 只默认启用经验证可减少误报的 R1/R2；R3（误伤真阳性）与 R4/R5 需显式开启。
DEFAULT_RULES = ("R1", "R2")


def apply_rules(findings: List, enabled=DEFAULT_RULES) -> Tuple[List, Dict[str, int]]:
    """把命中规则的结论降级为 uncertain，返回 (findings, 各规则命中次数)。

    `enabled` 可按编号启用：R3（试剂推断词）会误伤真阳性（dev 上 1 TP 被降），
    R4/R5 为实验性规则，均需显式开启；默认只启用 R1/R2。
    """
    enabled = tuple(enabled)
    counts: Dict[str, int] = {}
    for finding in findings:
        # W3-MISC-03：已被人审/复核判为 rejected 的项不能「降级」复活成 uncertain+人审。
        # R2-SRC-RULES-01：simulated（mock/演示结果）也不能被证据规则改成 uncertain+人审，
        # 否则模拟标记被抹掉、演示结果会混入真实待复核队列。
        if getattr(finding, "status", "") in ("rejected", "simulated", "resolved"):
            continue
        # W3-MISC-10：本规则已经降过一次的项不再重复追加说明/重复计数。
        if (getattr(finding, "status", "") == "uncertain"
                and getattr(finding, "review_verdict", "") == "rule_downgraded"):
            continue
        # W3-MISC-09：只取「启用了的」命中规则；不能让未启用的 R1/R3 遮住 R4/R5。
        candidates = _matched_rules(getattr(finding, "risk_type", ""),
                                    getattr(finding, "evidence", "") or "")
        rule = next((candidate for candidate in candidates if candidate in enabled), "")
        if not rule:
            continue
        counts[rule] = counts.get(rule, 0) + 1
        note = f"证据规则降级（{rule}）：{RULE_DESCRIPTIONS[rule]}"
        before = {
            "status": getattr(finding, "status", ""),
            "severity": getattr(finding, "severity", ""),
            "confidence": getattr(finding, "confidence", None),
            "review_verdict": getattr(finding, "review_verdict", ""),
            "rule_status": getattr(finding, "rule_status", ""),
        }
        # 证据规则是仲裁后的终裁步骤，不能只改顶层字段而不留审计。
        audit = copy.deepcopy(getattr(finding, "arbitration", {}) or {})
        if "input" not in audit:
            snapshot = finding.to_dict() if hasattr(finding, "to_dict") else {}
            snapshot.pop("arbitration", None)
            audit["input"] = snapshot
        audit["review_opinion"] = {
            "verdict": "uncertain",
            "reason": note,
            "source": f"evidence_rule:{rule}",
        }
        audit["selected_source"] = f"evidence_rule:{rule}"
        audit["reason"] = note
        audit["post_arbitration"] = {
            "source": f"evidence_rule:{rule}",
            "before": before,
            "after": {"status": "uncertain", "severity": "uncertain"},
        }
        finding.arbitration = audit
        finding.status = "uncertain"
        finding.severity = "uncertain"
        finding.review_verdict = "rule_downgraded"
        if str(getattr(finding, "rule_status", "") or ""):
            finding.rule_status = "uncertain"
        try:
            finding.confidence = min(float(getattr(finding, "confidence", 0.0) or 0.0), 0.49)
        except (TypeError, ValueError):
            finding.confidence = 0.0
        finding.needs_human_review = True
        finding.uncertainty = (finding.uncertainty + "；" + note).strip("；")
    return findings, counts

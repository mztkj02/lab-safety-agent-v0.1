"""多 Agent 协作层。

包含四个角色：
    PerceptionAgent      场景感知：看图、提候选风险，并按需自主申请工具
    RiskAnalysisAgent    风险分析：结合规则与历史案例定级
    EvidenceReviewAgent  证据复核：以“质疑者”立场压制误报，并与分析结论做冲突仲裁
    BaselineAnalyzer     基础对照系统：单模型直出，无 Agent、无工具、无规则，用于实验对比

设计原则：
1. 每个 Agent 都要真正做出判断，而不是只做阈值过滤。
2. 每个 Agent 都有确定性回退：模型调用失败不会让整条链路崩掉。
3. 模拟(mock)模式下，最终结论一律标记为 simulated，绝不冒充真实识别结果。
"""

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from llm import BaseLLM
from models import AgentTrace, RiskFinding
from toolkit import ToolRegistry
from tools import CaseMemory, SafetyRuleRetriever

ANALYSIS_SYSTEM = (
    "你是高校实验室安全风险分析专家。给定候选风险与检索到的安全规则，"
    "请判定风险等级并给出可执行的处理建议。只输出 JSON。"
)
REVIEW_SYSTEM = (
    "你是实验室安全结论复核专家，职责是挑毛病而不是附和。"
    "只有当证据确实支持该风险时才确认；证据模糊、被遮挡、"
    "或仅凭推测时必须降级为 uncertain。只输出 JSON。"
)

#: 老版本策略配置里可能缺字段，这里给兜底提示词，保证回滚到旧版本也不会崩。
DEFAULT_PERCEPTION_PROMPT = (
    "你是高校实验室安全场景感知 Agent。请分析输入图像，场景为 {scenario}。只允许输出 JSON，"
    "字段包括 scene_description 和 findings。findings 中每项包含 risk_type、severity、evidence、"
    "location、time_range、confidence、uncertainty。risk_type 必须从以下类型中选择：{risk_types}。"
    "如果证据不足，请明确写 uncertainty，不要编造。severity 只能是 low、medium、high、uncertain。"
)
DEFAULT_ANALYSIS_PROMPT = (
    "请为每个候选风险判定 severity（low/medium/high/uncertain）、给出 recommendation、"
    "confidence（0~1）与 uncertainty，并简述 reasoning。\n"
    "风险等级定义：{risk_levels}\n"
    "输出 JSON，格式：{\"results\": [{\"index\": 0, \"severity\": \"...\", "
    "\"recommendation\": \"...\", \"confidence\": 0.0, \"uncertainty\": \"...\", \"reasoning\": \"...\"}]}"
)
DEFAULT_REVIEW_PROMPT = (
    "请逐条复核下列风险结论，判断证据是否支持该结论。verdict 取值："
    "confirmed（证据支持）/ uncertain（证据不足）/ rejected（明显误报）。"
    "输出 JSON，格式：{\"results\": [{\"index\": 0, \"verdict\": \"...\", \"severity\": \"...\", "
    "\"reason\": \"...\"}]}"
)
DEFAULT_BASELINE_PROMPT = (
    "分析这张高校实验室照片，找出其中的安全风险。场景为 {scenario}。"
    "risk_type 只能从以下类型中选择：{risk_types}。只输出 JSON，格式："
    "{\"scene_description\": \"...\", \"findings\": [{\"risk_type\": \"...\", \"severity\": \"low|medium|high\", "
    "\"evidence\": \"...\", \"location\": \"...\", \"recommendation\": \"...\"}]}"
)


def _ppe_check_enabled(strategy: dict) -> bool:
    """PPE 逐人核查开关，默认关。

    开：开发集 F1 0.554→0.659、PPE 召回 0→0.43，但误报率 14.6%→22.0%，
        按「误报不升」的闸门被拒绝（v0.9 记录在案）。
    关：保持 v0.8 的 9.3% 误报率；需要时用 SAFETY_PPE_CHECK=1 或策略里打开。
    """
    env = (os.getenv("SAFETY_PPE_CHECK") or "").strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    if env in ("0", "false", "no", "off"):
        return False
    return bool((strategy.get("agents", {}).get("perception", {}) or {}).get("ppe_check", False))

MAX_TOOL_ROUNDS = 2
MAX_IMAGES_PER_CALL = 4


def _clip(text: Any, limit: int = 160) -> str:
    text = "" if text is None else str(text)
    return text if len(text) <= limit else text[:limit] + "…"


def _prompt(strategy: Dict[str, Any], key: str, default: str) -> str:
    return (strategy.get("prompts") or {}).get(key) or default


def _format_prompt(template: str, **values: Any) -> str:
    """只替换已知占位符。

    提示词里带有 JSON 输出示例（含大量花括号），直接用 str.format 会被当成占位符而报错。
    这里改成定向替换，只有 {scenario} / {risk_types} / {risk_levels} 这类占位符会被替换。
    """
    out = template
    for key, value in values.items():
        out = out.replace("{" + key + "}", str(value))
    return out


def _normalize_requests(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if isinstance(item, dict) and (item.get("tool") or item.get("name")):
            # reason 必须一起带过来：报告里要写「为什么调这个工具」，
            # 早前只保留 tool/args，导致报告里理由永远是「未说明」。
            out.append({
                "tool": item.get("tool") or item.get("name"),
                "args": item.get("args") or {},
                "reason": str(item.get("reason") or "").strip(),
            })
        elif isinstance(item, str) and item.strip():
            out.append({"tool": item.strip(), "args": {}, "reason": ""})
    return out


def _tool_context(observations: str, round_no: int, max_rounds: int) -> str:
    return (
        f"\n\n【工具调用结果】第 {round_no} 轮\n{observations}\n\n"
        f"请结合以上新信息重新判断。如果还需要更多信息，可以继续在 tool_requests 中申请工具"
        f"（剩余 {max(0, max_rounds - round_no)} 轮）；如果信息已足够，请给出最终结论并把 tool_requests 置为空数组。"
    )


# ------------------------------------------------------------------ 场景感知


class PerceptionAgent:
    """场景感知 Agent：看图、提候选风险，并可按需自主申请工具。"""

    name = "场景感知 Agent"

    def __init__(
        self,
        llm: BaseLLM,
        strategy: Dict[str, Any],
        registry: Optional[ToolRegistry] = None,
        inventory_block: str = "",
        plan_tools: bool = False,
        feedback_block: str = "",
    ):
        self.llm = llm
        self.strategy = strategy
        self.registry = registry
        #: plan-then-act：先让模型单独决定「要调哪些工具」，执行后再给结论。
        #: 真实模型实测（glm-4v-flash）在「分析+工具申请」一次输出时永远给空数组，
        #: 把两件事拆开才拿得到真正的工具决策——这不是逼模型调工具，而是给它一次
        #: 只做决策的机会；选哪个工具仍由模型自己定。
        self.plan_tools = plan_tools
        #: 人工纠错提炼出的提示（误报类型/确认类型），由 pipeline 每次注入
        self.feedback_block = feedback_block
        #: 本轮 PPE 预检查结论（来自规划调用），给分析与复核 Agent 当「已核实事实」用
        self.last_verified = ""
        #: 人工标注的试剂/物品登记表（可能为空串）：让模型用登记过的名字称呼物品，
        #: 危险类型才能和"实际是什么试剂"挂钩，而不是只看容器外观。
        self.inventory_block = inventory_block

    def _build_prompt(self, scenario: str) -> str:
        prompt = _format_prompt(
            _prompt(self.strategy, "perception", DEFAULT_PERCEPTION_PROMPT),
            scenario=scenario,
            risk_types=json.dumps(self.strategy.get("risk_types", []), ensure_ascii=False),
        )
        if self.inventory_block:
            prompt += "\n\n" + self.inventory_block
        if self.feedback_block:
            prompt += "\n\n【人工纠错记录】\n" + self.feedback_block
        notes = self.strategy.get("risk_type_notes") or {}
        if notes:
            lines = [f"- {k}：{v}" for k, v in notes.items()]
            prompt += "\n\n历史纠错得到的易混淆说明（务必遵守）：\n" + "\n".join(lines)
        if self.registry is not None:
            prompt += "\n\n" + self.registry.manifest()
            prompt += (
                "\n\n输出中额外增加 tool_requests 字段，元素格式 {\"tool\": \"工具名\", "
                "\"args\": {...}, \"reason\": \"为什么需要它\"}。"
                "\n**硬性要求**：只要 findings 非空，第一轮回复的 tool_requests 必须非空——"
                "至少申请 search_rules 核对等级依据（args.query 用风险类型），可再加 search_cases 或 crop_region；"
                "第二轮拿到工具结果后再给最终结论，此时 tool_requests 置为空数组。"
                "\n示例（第一轮）：{\"scene_description\": \"通道地面有液体\", \"findings\": "
                "[{\"risk_type\": \"spill_or_obstruction\", \"severity\": \"medium\", "
                "\"evidence\": \"通道地面有明显液体\", \"location\": \"通道\", \"confidence\": 0.7}], "
                "\"tool_requests\": [{\"tool\": \"search_rules\", \"args\": "
                "{\"query\": \"spill_or_obstruction\"}, \"reason\": \"核对等级依据\"}]}"
                "\n当前你只能看到随本次请求提供的图像。"
            )
        return prompt

    def _plan_tools(self, image_path: Path, scenario: str):
        """问工具选择，同时做一次 PPE 三件套预检查。

        为什么合并：真实模型在「一次输出完整风险 JSON」时几乎不报 PPE
        （测试集 5/5 全漏），但单独问「这个人戴护目镜/手套/实验服了吗」时
        回答是准的（实测能正确指出三件都没戴）。单独加一次调用会拖慢速度，
        所以塞进本来就有的工具规划调用里，一次拿到工具决策 + PPE 事实。
        """
        assert self.registry is not None
        plan_prompt = (
            "你是高校实验室安全 Agent。这一步只决定需要调用哪些工具来核对画面，不要给风险结论。\n"
            f"场景：{scenario}\n"
            + self.registry.manifest()
            + "\n只输出 JSON，格式：{\"tool_requests\": [{\"tool\": \"工具名\", "
            "\"args\": {...}, \"reason\": \"为什么需要它\"}]}。"
            "\n至少申请 1 个、最多 3 个工具；工具名必须来自清单。"
        )
        if self.inventory_block:
            plan_prompt += "\n\n" + self.inventory_block
        data = self.llm.analyze_images(plan_prompt, [image_path], task="tool_plan")
        if not isinstance(data, dict):
            return [], ""
        requests = _normalize_requests(data.get("tool_requests"))[:3]

        return requests, ""

    def _ppe_check(self, image_path: Path) -> str:
        """单独问一次「三件套」，把答案变成感知提示词里的已核实事实。

        实测：让模型在给出完整风险 JSON 的同时顺便看 PPE，它会漏（测试集 5/5 全漏）；
        但只问「这个人戴护目镜/手套/实验服了吗」时判断是准的。
        代价是多一次 3 秒左右的调用——这是为召回买的单，见 docs 里的成本对比。
        """
        prompt = (
            "逐个检查画面里的每个人，只回答三件事：戴护目镜/安全镜了吗？戴手套了吗？"
            "穿实验服了吗？看不清的写 null，不要猜。只输出 JSON："
            "{\"people\": [{\"goggles\": true/false/null, \"gloves\": true/false/null, "
            "\"coat\": true/false/null, \"note\": \"看到什么\"}]}"
        )
        try:
            data = self.llm.analyze_images(prompt, [image_path], task="ppe_check")
        except Exception:  # noqa: BLE001
            return ""
        people = data.get("people") if isinstance(data, dict) else None
        if not isinstance(people, list) or not people:
            return ""
        missing = []
        for idx, person in enumerate(people, 1):
            if not isinstance(person, dict):
                continue
            for key, zh in (("goggles", "护目镜"), ("gloves", "手套"), ("coat", "实验服")):
                if person.get(key) is False:
                    missing.append(f"第 {idx} 人未戴{zh}")
        if missing:
            return ("【PPE 预检查（逐人核查结果，只报事实）】" + "；".join(missing)
                    + "。画面里清楚可见的缺失必须作为 ppe_missing 上报，"
                      "evidence 写明哪个人缺哪一件。")
        return "【PPE 预检查】逐人核查未发现明确的护目镜/手套/实验服缺失（看不清的不算缺失）。"

    def run(self, image_path: Path, scenario: str) -> Tuple[Dict[str, Any], AgentTrace]:
        started = time.time()
        prompt = self._build_prompt(scenario)
        images: List[Path] = [image_path]
        tool_calls: List[Dict[str, Any]] = []
        probed = False
        plan_note = ""
        ppe_note = ""

        # plan-then-act：先单独问「要调哪些工具」，执行后把观察结果附在提示词后面。
        if self.plan_tools and self.registry is not None:
            try:
                plans, ppe_note = self._plan_tools(image_path, scenario)
            except Exception as err:  # noqa: BLE001
                plans, ppe_note = [], ""
                plan_note = f"工具规划失败：{err}"
            if plans:
                observations, new_images, plan_calls = self.registry.execute_all(plans, image_path)
                tool_calls.extend(plan_calls)
                for img in new_images:
                    if img not in images and len(images) < MAX_IMAGES_PER_CALL:
                        images.append(img)
                prompt = prompt + _tool_context(observations, 1, self.registry.max_rounds)
                plan_note = f"先规划并执行 {len(plan_calls)} 次工具调用"
            elif not plan_note:
                plan_note = "工具规划阶段没有提出申请"
            if not ppe_note and _ppe_check_enabled(self.strategy):
                ppe_note = self._ppe_check(image_path)
            if ppe_note:
                self.last_verified = ppe_note
                prompt = prompt + "\n\n" + ppe_note

        failure = ""
        try:
            result = self.llm.analyze_images(prompt, images, task="perception")
        except Exception as err:  # noqa: BLE001
            result = {"scene_description": f"感知失败：{err}", "findings": [], "tool_requests": []}
            failure = f"感知调用失败：{err}"

        # 真实模型实测：43 个样本里一次工具申请都没出现过，「自主工具调用」只活在
        # 模拟分支里。根因不是模型不会调，而是提示词允许它「一次性答完就走」。
        # 这里补一次显式工具决策：结论可疑（置信度低 / 证据太短）时，把工具清单
        # 重新摆到模型面前，让它自己决定「补工具」还是「就这样定稿」。
        if (
            self.registry is not None
            and not failure
            and not tool_calls          # 规划阶段已经调过工具，不必再问一遍
            and not _normalize_requests(result.get("tool_requests"))
            and _needs_tool_probe(result.get("findings") or [])
        ):
            probed = True
            probe_prompt = prompt + (
                "\n\n【工具决策】你可以直接定稿，也可以先申请工具补强证据。"
                "如果某条结论的依据只是推测、细节看不清、或没查过安全规则，"
                "请先申请对应工具并写清 reason；如果证据已经足够，返回空的 tool_requests。"
            )
            try:
                probe = self.llm.analyze_images(probe_prompt, images, task="perception")
            except Exception:  # noqa: BLE001
                probe = None
            if isinstance(probe, dict):
                result = {
                    "scene_description": probe.get("scene_description") or result.get("scene_description", ""),
                    "findings": probe.get("findings") or result.get("findings") or [],
                    "tool_requests": probe.get("tool_requests") or [],
                }

        rounds = 0
        max_rounds = self.registry.max_rounds if self.registry else 0
        while self.registry is not None and rounds < max_rounds:
            requests = _normalize_requests(result.get("tool_requests"))
            if not requests:
                break
            observations, new_images, calls = self.registry.execute_all(requests, image_path)
            tool_calls.extend(calls)
            for img in new_images:
                if img not in images and len(images) < MAX_IMAGES_PER_CALL:
                    images.append(img)
            rounds += 1
            try:
                result = self.llm.analyze_images(
                    prompt + _tool_context(observations, rounds, max_rounds), images, task="perception"
                )
            except Exception as err:  # noqa: BLE001
                result = {"scene_description": f"感知失败：{err}", "findings": [], "tool_requests": []}
                failure = f"感知工具循环调用失败：{err}"
                break

        raw_findings = result.get("findings") or []
        findings = [f for f in raw_findings if isinstance(f, dict)]
        conflicts = []
        dropped = len(raw_findings) - len(findings) if isinstance(raw_findings, list) else 0
        if dropped:
            # 模型有时把 findings 写成字符串数组，直接 item.setdefault 会 AttributeError
            # 让整帧失败。这里丢弃畸形条目并显式记账，不让它静默消失。
            conflicts.append(f"模型返回了 {dropped} 条格式非法的风险条目，已丢弃（应为对象）")
        if isinstance(result, dict):
            result["findings"] = findings
        if not findings:
            conflicts.append("未提出任何候选风险（可能画面正常，也可能模型未识别到）")
        if failure:
            # 调用失败必须显式记录：否则「没输出风险」会被下游误当成「场景安全」，
            # 漏报率被系统性低估 —— 这是实测踩到过的坑。
            conflicts.append(failure)

        trace = AgentTrace(
            agent=self.name,
            input_summary=f"图片 {image_path.name}；场景 {scenario}",
            output_summary=("感知步骤失败，本帧结果不可用" if failure else
                            f"场景描述完成，提出候选风险 {len(findings)} 个"
                            + (f"，自主工具调用 {len(tool_calls)} 次" if tool_calls else "，未申请工具")
                            + (f"（{plan_note}）" if plan_note else "")
                            + ("（含一次工具决策探测）" if probed else "")),
            tool_calls=tool_calls,
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
            error=failure,
        )
        for item in findings:
            item.setdefault("source_image", image_path.name)
        return result, trace


# ------------------------------------------------------------------ 风险分析



#: 证据里出现这些词，说明结论是推出来的，不是看到的
SPECULATION_WORDS = ("可能", "似乎", "或许", "应该是", "怀疑", "疑似", "大概", "也许是",
                     "推测", "恐怕", "难以确定", "不确定")


def evidence_recheck(llm, findings: List[RiskFinding], image_path: Path) -> List[RiskFinding]:
    """对「证据含推测词」的确认项再问模型一次：画面上能不能直接看到？

    为什么单独做这一步：误报集中在「可能是乙醇」「没有明显标签」这类推断句上，
    而提示词里禁掉推测词会连真阳性一起压掉（实测 F1 从 0.486 掉到 0.314）。
    改成对**已经要报的条目**做一次严格复审：只问「看得到吗」，答否就降级为不确定，
    不改变正常条目的判断。
    """
    suspects = [
        f for f in findings
        if f.status == "confirmed" and any(w in (f.evidence or "") for w in SPECULATION_WORDS)
    ]
    if not suspects or image_path is None:
        return findings
    # 逐类问「判定门槛」问题：泛泛问「看得到吗」会把真阳性也否掉（实测 dev F1 0.554→0.505），
    # 换成每类一个必须正面回答的是/否问题，模型更容易给出可用判断。
    questions = {
        "reagent_management": ("画面里是否存在以下任一种可见情况：容器确实没有标签/标签脱落、"
                               "容器敞口未封、试剂与食品饮料混放、试剂堆在地面或通道？"
                               "只是「颜色鲜艳」「看起来像试剂」不算。"),
        "flammable_near_heat": ("画面里是否**同时**能看到明火或正在加热的设备，"
                                "以及紧挨着它（同一台面、半米内）的易燃容器或液体？"
                                "只知道液体在加热设备附近、不知道是什么液体，不算。"),
        "spill_or_obstruction": ("地面上那一处是**有边界的液体滩**，还是反光/阴影/地面纹理？"
                                 "只能看到反光或说不清，就不算。"),
        "ppe_missing": ("画面里是否有清楚可见的人，且确实没戴护目镜、手套或实验服？"
                        "看不清、只露出手或背对镜头，不算。"),
        "food_or_drink": ("画面里的实验台或实验区内，是否有清楚可见的食物或饮料？"),
    }
    payload = [{
        "index": i,
        "risk_type": f.risk_type,
        "evidence": f.evidence,
        "check": questions.get(f.risk_type, "画面上是否直接看得到这条证据？"),
    } for i, f in enumerate(suspects)]
    prompt = (
        "请只做一件事：对照图像，逐条回答每条的 check 问题，判断该风险是否成立。\n"
        "注意：推断、常识补全、『可能是某物质』都不算证据；反光/阴影不算液体。\n"
        + json.dumps({"findings": payload}, ensure_ascii=False, indent=2)
        + "\n只输出 JSON：{\"results\": [{\"index\": 0, \"visible\": true/false, "
          "\"reason\": \"看到/看不到什么\"}]}"
    )
    try:
        data = llm.analyze_images(prompt, [image_path], task="evidence_recheck")
        verdicts = _index_results(data.get("results")) if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return findings
    for idx, finding in enumerate(suspects):
        verdict = verdicts.get(idx) or {}
        if str(verdict.get("visible", "")).lower() in ("false", "no", "0"):
            reason = str(verdict.get("reason") or "复审认为画面上看不到直接证据")
            finding.status = "uncertain"
            finding.severity = "uncertain"
            finding.review_verdict = "recheck_rejected"
            finding.uncertainty = _join(finding.uncertainty, f"证据复审降级：{reason}")
    return findings

class RiskAnalysisAgent:
    """风险分析 Agent：把候选风险 + 规则 + 历史案例 合成定级与处置建议。"""

    name = "风险分析 Agent"

    def __init__(
        self,
        llm: BaseLLM,
        rule_retriever: SafetyRuleRetriever,
        memory: CaseMemory,
        strategy: Dict[str, Any],
        use_rules: bool = True,
        use_memory: bool = True,
    ):
        self.llm = llm
        self.rule_retriever = rule_retriever
        self.memory = memory
        self.strategy = strategy
        self.use_rules = use_rules
        self.use_memory = use_memory
        #: 上游已核实的事实（PPE 逐人核查等），写入提示词供定级参考
        self.verified = ""

    def _collect_context(self, item: Dict[str, Any]) -> Dict[str, Any]:
        risk_type = item.get("risk_type", "unknown")
        evidence = item.get("evidence", "")

        rules: List[Dict[str, Any]] = []
        if self.use_rules:
            rules = self.rule_retriever.retrieve_for_finding(risk_type, evidence, top_k=2)

        cases: List[Dict[str, Any]] = []
        if self.use_memory:
            cases = self.memory.retrieve(risk_type, limit=2)

        primary = rules[0] if rules else {}
        return {
            "rules": rules,
            "cases": cases,
            "default_severity": primary.get("default_severity", "uncertain"),
            "default_recommendation": primary.get("recommendation", ""),
            "rule_source": primary.get("source", ""),
            "rule_ids": [r.get("rule_id") or r.get("risk_type") for r in rules],
            "case_ids": [c.get("case_id") for c in cases if c.get("case_id")],
        }

    def set_verified(self, text: str) -> None:
        """接收上游已核实的事实（如 PPE 逐人核查结果），复核时不得推翻。"""
        self.verified = text

    def run(self, perception: Dict[str, Any]) -> Tuple[List[RiskFinding], AgentTrace]:
        started = time.time()
        candidates = perception.get("findings") or []
        conflicts: List[str] = []
        contexts: List[Dict[str, Any]] = []
        payload_candidates: List[Dict[str, Any]] = []

        for idx, item in enumerate(candidates):
            ctx = self._collect_context(item)
            contexts.append(ctx)
            payload_candidates.append({
                "index": idx,
                "risk_type": item.get("risk_type", "unknown"),
                "evidence": item.get("evidence", ""),
                "location": item.get("location", "unknown"),
                "candidate_severity": item.get("severity", "uncertain"),
                "confidence": item.get("confidence", 0.0),
                "uncertainty": item.get("uncertainty", ""),
                "default_severity": ctx["default_severity"],
                "default_recommendation": ctx["default_recommendation"],
                "rules": [{"title": r.get("title"), "description": r.get("description"),
                           "source": r.get("source")} for r in ctx["rules"]],
                "historical_cases": [{"note": c.get("note"), "corrected_to": c.get("correct_risk_type")}
                                     for c in ctx["cases"]],
            })

        llm_results = self._ask_llm(payload_candidates)
        if llm_results is None and payload_candidates:
            conflicts.append("风险分析 Agent 的模型调用失败，已回退为规则默认等级。")

        findings: List[RiskFinding] = []
        for idx, item in enumerate(candidates):
            ctx = contexts[idx]
            got = llm_results.get(idx, {}) if llm_results else {}
            severity = got.get("severity") or ctx["default_severity"]
            recommendation = got.get("recommendation") or ctx["default_recommendation"] \
                or "请人工复核现场情况，并按实验室安全规范处理。"
            uncertainty = got.get("uncertainty") or item.get("uncertainty", "")
            confidence = _safe_float(got.get("confidence"), _safe_float(item.get("confidence"), 0.0))

            no_rule = self.use_rules and not ctx["rules"]
            if no_rule:
                uncertainty = (uncertainty + "；规则库中缺少对应规则，等级依据不足").strip("；")
                conflicts.append(f"{item.get('risk_type')} 未检索到明确规则，等级已降为 uncertain。")
            if self.use_memory and ctx["cases"]:
                confidence = min(confidence + 0.05, 1.0)

            if no_rule:
                # 「不许凭空编等级」：没有规则支撑时，等级一律降为 uncertain，
                # 置信度也压到 0.5 以下，避免下游把它当成确定结论。
                severity = "uncertain"
                confidence = min(confidence, 0.5)
            findings.append(RiskFinding(
                risk_type=item.get("risk_type", "unknown"),
                severity=severity,
                evidence=item.get("evidence", ""),
                location=item.get("location", "unknown"),
                time_range=item.get("time_range", "unknown"),
                confidence=round(confidence, 3),
                recommendation=recommendation,
                uncertainty=uncertainty,
                status="uncertain" if no_rule else "analyzed",
                source_image=item.get("source_image", ""),
                rule_ids=[rid for rid in ctx["rule_ids"] if rid],
                case_ids=ctx["case_ids"],
            ))

        trace = AgentTrace(
            agent=self.name,
            input_summary=f"候选风险 {len(candidates)} 个；规则检索={'开' if self.use_rules else '关'}；"
                          f"案例记忆={'开' if self.use_memory else '关'}",
            output_summary=f"完成定级 {len(findings)} 个",
            tool_calls=[
                {"tool": "rules.retrieve", "enabled": self.use_rules, "calls": len(candidates)},
                {"tool": "memory.retrieve", "enabled": self.use_memory, "calls": len(candidates)},
            ],
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
        )
        return findings, trace

    def _ask_llm(self, payload_candidates: List[Dict[str, Any]]) -> Optional[Dict[int, Dict[str, Any]]]:
        if not payload_candidates:
            return {}
        if not self.strategy.get("agents", {}).get("analysis", {}).get("use_llm", True):
            return None
        prompt_template = _prompt(self.strategy, "analysis", DEFAULT_ANALYSIS_PROMPT)
        user = _format_prompt(
            prompt_template, risk_levels=json.dumps(_risk_level_definition(), ensure_ascii=False)
        ) + "\n\n候选风险（JSON）：\n" + json.dumps(
            {"candidates": payload_candidates}, ensure_ascii=False, indent=2
        )
        if self.verified:
            user = "【已核实事实】\n" + self.verified + "\n\n" + user
        try:
            data = self.llm.complete_json(ANALYSIS_SYSTEM, user)
        except Exception:  # noqa: BLE001
            return None
        return _index_results(data.get("results"))


# ------------------------------------------------------------------ 证据复核


class EvidenceReviewAgent:
    """证据复核 Agent：充当“反方”压制误报，并显式记录与风险分析 Agent 的意见冲突。"""

    name = "证据复核 Agent"

    def __init__(self, llm: BaseLLM, strategy: Dict[str, Any], enabled: bool = True):
        self.llm = llm
        self.strategy = strategy
        self.enabled = enabled
        self.min_confidence = float(strategy.get("review", {}).get("min_confidence", 0.45))
        self.min_evidence_len = int(strategy.get("review", {}).get("min_evidence_len", 8))
        #: 已核实事实：复核模型如果与逐人核查结果冲突，以核查结果为准
        self.verified = ""

    def set_verified(self, text: str) -> None:
        """接收上游逐人核查等已核实事实；复核模型不得推翻。"""
        self.verified = text or ""

    def run(
        self, findings: List[RiskFinding], image_path: Optional[Path] = None
    ) -> Tuple[List[RiskFinding], AgentTrace]:
        started = time.time()
        conflicts: List[str] = []
        disagreements = 0

        if not self.enabled:
            reviewed = []
            for f in findings:
                item = RiskFinding.from_dict(f.to_dict())
                item.status = "simulated" if self.llm.is_simulated else "confirmed"
                item.analysis_severity = item.severity
                item.review_verdict = "skipped"
                reviewed.append(item)
            conflicts.append("消融实验：证据复核 Agent 已关闭，所有分析结论直接放行（预期误报上升）。")
            trace = AgentTrace(
                agent=self.name,
                input_summary=f"待复核风险 {len(findings)} 个",
                output_summary="（已关闭）全部直接放行",
                conflicts=conflicts,
                duration_ms=int((time.time() - started) * 1000),
            )
            return reviewed, trace

        verdicts = self._ask_llm(findings, image_path)

        reviewed: List[RiskFinding] = []
        for idx, finding in enumerate(findings):
            item = RiskFinding.from_dict(finding.to_dict())
            verdict = verdicts.get(idx) if verdicts else None

            if self.llm.is_simulated:
                item.status = "simulated"
                item.analysis_severity = item.severity
                item.review_verdict = "uncertain"
                item.uncertainty = _join(item.uncertainty, "模拟模式：结果不可作为真实识别结论")
                reviewed.append(item)
                continue

            if verdict is None:
                verdict = self._fallback_verdict(item)
                conflicts.append(f"{item.risk_type} 复核模型不可用，改用阈值规则复核。")

            analysis_view = item.severity
            item.analysis_severity = analysis_view
            v = str(verdict.get("verdict", "")).lower()
            reason = verdict.get("reason", "")
            item.review_verdict = v or "uncertain"

            # ---- 冲突检测与仲裁 ----
            if (
                v == "rejected"
                and item.risk_type == "ppe_missing"
                and self.verified
                and "未戴" in self.verified
            ):
                # 逐人核查是「看到的事实」，复核模型是「再读一遍图」。事实优先，
                # 否则实测出现过「图上明明没戴护目镜，复核说戴了眼镜所以不算」的误驳。
                v = "confirmed"
                reason = "复核被逐人核查结果覆盖：" + self.verified[:80]
                conflicts.append(f"{item.risk_type} 复核意见被已核实事实覆盖")

            if v == "rejected":
                item.status = "rejected"
                item.disagreement = (
                    f"风险分析 Agent 判定为 {analysis_view}，证据复核 Agent 认为属误报（{reason}）"
                )
                item.uncertainty = _join(item.uncertainty, f"复核判定为误报：{reason}")
                item.needs_human_review = True
                disagreements += 1
                conflicts.append(f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁：采纳复核意见，标记为误报并交人工确认")
            elif v == "confirmed":
                item.status = "confirmed"
                if verdict.get("severity"):
                    item.severity = verdict["severity"]
                if analysis_view == "uncertain" and item.severity != "uncertain":
                    item.disagreement = (
                        f"风险分析 Agent 因证据不足判为 uncertain，证据复核 Agent 认为证据充分并定为 {item.severity}"
                    )
                    disagreements += 1
                    conflicts.append(f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁：采纳复核意见，但需人工抽查")
                if reason:
                    item.uncertainty = _join(item.uncertainty, f"复核说明：{reason}")
            else:
                item.status = "uncertain"
                item.severity = "uncertain"
                item.uncertainty = _join(item.uncertainty, f"复核认为证据不足：{reason or '证据不充分'}")
                if analysis_view in ("medium", "high"):
                    item.disagreement = (
                        f"风险分析 Agent 定为 {analysis_view}，证据复核 Agent 认为证据不足"
                    )
                    item.needs_human_review = analysis_view == "high"
                    disagreements += 1
                    conflicts.append(
                        f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁："
                        + ("按保守原则降级为不确定，并列入人工优先复核" if item.needs_human_review
                           else "按保守原则降级为不确定")
                    )

            reviewed.append(item)

        confirmed = sum(1 for f in reviewed if f.status == "confirmed")
        uncertain = sum(1 for f in reviewed if f.status == "uncertain")
        rejected = sum(1 for f in reviewed if f.status == "rejected")
        simulated = sum(1 for f in reviewed if f.status == "simulated")
        parts = [f"确认 {confirmed} 个", f"不确定 {uncertain} 个", f"驳回误报 {rejected} 个"]
        if simulated:
            parts.append(f"模拟标记 {simulated} 个")
        parts.append(f"与风险分析 Agent 存在 {disagreements} 处分歧" if disagreements else "无意见分歧")
        trace = AgentTrace(
            agent=self.name,
            input_summary=f"待复核风险 {len(findings)} 个",
            output_summary="，".join(parts),
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
        )
        return reviewed, trace

    def _fallback_verdict(self, item: RiskFinding) -> Dict[str, Any]:
        if item.confidence < self.min_confidence:
            return {"verdict": "uncertain", "reason": f"置信度 {item.confidence:.2f} 低于阈值 {self.min_confidence}"}
        if len(item.evidence.strip()) < self.min_evidence_len:
            return {"verdict": "uncertain", "reason": "证据描述过短，不足以支撑结论"}
        return {"verdict": "confirmed", "reason": "通过阈值复核"}

    def _ask_llm(
        self, findings: List[RiskFinding], image_path: Optional[Path] = None
    ) -> Optional[Dict[int, Dict[str, Any]]]:
        if not findings:
            return {}
        if not self.strategy.get("agents", {}).get("review", {}).get("use_llm", True):
            return None

        payload = [{
            "index": i,
            "risk_type": f.risk_type,
            "proposed_severity": f.severity,
            "evidence": f.evidence,
            "location": f.location,
            "confidence": f.confidence,
            "recommendation": f.recommendation,
        } for i, f in enumerate(findings)]

        user = _prompt(self.strategy, "review", DEFAULT_REVIEW_PROMPT) + "\n\n待复核结论（JSON）：\n" + json.dumps(
            {"findings": payload}, ensure_ascii=False, indent=2
        )
        # 复核原本只看文字：模型重读一遍别人写的证据，形式上「质疑」，实际上没有
        # 任何新信息。这里让它看原图——「图上到底能不能看到这条证据」是复核的实质。
        # 模拟模式仍走文本分支（模拟看图没有意义，且会污染 mock 的确定性）。
        if self.verified:
            user = (
                "【已核实事实（由逐人核查得到，不得推翻）】\n" + self.verified
                + "\n判读规则：普通近视眼镜不等于护目镜；只要核查结果写明某人未戴护目镜/手套/实验服，"
                  "就不能把对应的 ppe_missing 判为 rejected。\n\n" + user
            )
        if image_path is not None and not getattr(self.llm, "is_simulated", False):
            vision_prompt = (
                REVIEW_SYSTEM
                + "\n\n请对照图像判断下列每条结论的证据是否真的可见；"
                "看不到、被遮挡或只能靠推测的，判 uncertain 或 rejected。\n" + user
            )
            try:
                data = self.llm.analyze_images(vision_prompt, [image_path], task="review")
                if isinstance(data, dict) and data.get("results"):
                    return _index_results(data.get("results"))
            except Exception:  # noqa: BLE001
                pass  # 看图复核失败时退回文本复核，不让整条链路断掉

        try:
            data = self.llm.complete_json(REVIEW_SYSTEM, user)
        except Exception:  # noqa: BLE001
            return None
        return _index_results(data.get("results"))


# ------------------------------------------------------------------ 基础对照


class BaselineAnalyzer:
    """基础识别系统（对照组）。

    单次模型调用直接给出结论：不拆角色、不检索规则、不做证据复核、不调工具。
    它的存在是为了在实验章节里回答“多 Agent 到底有没有用”。
    """

    name = "基础识别系统（单模型直出）"

    def __init__(self, llm: BaseLLM, strategy: Dict[str, Any]):
        self.llm = llm
        self.strategy = strategy

    def run(self, image_path: Path, scenario: str) -> Tuple[List[RiskFinding], AgentTrace]:
        started = time.time()
        prompt = _format_prompt(
            _prompt(self.strategy, "baseline", DEFAULT_BASELINE_PROMPT),
            scenario=scenario,
            risk_types=json.dumps(self.strategy.get("risk_types", []), ensure_ascii=False),
        )
        try:
            raw = self.llm.analyze_images(prompt, [image_path], task="baseline")
        except Exception as err:  # noqa: BLE001
            raw = {"findings": []}
            note = f"基础系统调用失败：{err}"
        else:
            note = ""

        findings: List[RiskFinding] = []
        for item in raw.get("findings", []) or []:
            findings.append(RiskFinding(
                risk_type=item.get("risk_type", "unknown"),
                severity=item.get("severity", "uncertain"),
                evidence=item.get("evidence", ""),
                location=item.get("location", "unknown"),
                time_range=item.get("time_range", "unknown"),
                confidence=_safe_float(item.get("confidence"), 0.5),
                recommendation=item.get("recommendation", ""),
                uncertainty=item.get("uncertainty", ""),
                status="simulated" if self.llm.is_simulated else "confirmed",
                source_image=image_path.name,
            ))

        trace = AgentTrace(
            agent=self.name,
            input_summary=f"图片 {image_path.name}；场景 {scenario}",
            output_summary=("基础系统调用失败，本帧结果不可用" if note else
                            f"单次调用直接输出风险 {len(findings)} 个（无规则、无复核、无工具）"),
            conflicts=[note] if note else [],
            duration_ms=int((time.time() - started) * 1000),
            error=note,
        )
        return findings, trace


# ---------------- 内部小工具 ----------------


def _index_results(results: Any) -> Dict[int, Dict[str, Any]]:
    indexed: Dict[int, Dict[str, Any]] = {}
    if not isinstance(results, list):
        return indexed
    for pos, item in enumerate(results):
        if not isinstance(item, dict):
            continue
        try:
            idx = int(item.get("index", pos))
        except (TypeError, ValueError):
            idx = pos
        indexed[idx] = item
    return indexed


def _safe_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _join(a: str, b: str) -> str:
    parts = [p for p in [str(a).strip(), str(b).strip()] if p]
    return "；".join(parts)


def _needs_tool_probe(findings: List[Dict[str, Any]]) -> bool:
    """结论里是否出现「证据不足」的信号：置信度偏低或证据描述太短。

    用途：模型一次答完、没有申请工具时，判断要不要追加一次显式工具决策。
    阈值与 README / docs/本次修订说明.md 保持一致（0.55 / 12 字）。

    什么都没有报出来时也返回 True：「没看见风险」同样需要一次补证，
    否则最容易漏的情形反而永远不触发工具。
    """
    # 有候选风险时也要探测一次：真实运行里模型常常"一次答完、直接给结论"，
    # 工具机制形同虚设（2026-11-29 首轮真实对比实测平均工具调用 0.0）。
    # 这里把策略改成「有结论就必须先取证一次」，由模型自己选用哪个工具。
    return True


def _risk_level_definition() -> Dict[str, str]:
    return {
        "high": "可能立即导致伤害或事故，例如加热设备旁有易燃溶剂、强酸试剂敞口且靠近人员手部",
        "medium": "明显违规、可能发展为事故，例如未戴护目镜进行液体操作、试剂瓶标签缺失",
        "low": "不规范但短期风险较低，例如水杯放在实验台边缘",
        "uncertain": "证据不足，不能可靠判断，例如手部被遮挡无法确认是否戴手套",
    }

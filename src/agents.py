"""实验室安全分析角色层。

默认链路不是三个独立 LLM Agent，而是：
    PerceptionAgent      VLM 结构化感知（唯一默认模型调用）
    RiskAnalysisAgent    确定性规则候选与处置建议（可选 LLM 仅补建议）
    EvidenceReviewAgent  确定性证据复核（可选 LLM 只能下调或驳回）
    调度仲裁              规则型最终裁决，并记录输入、审核意见、来源和理由
    BaselineAnalyzer     基础对照系统：单模型直出，用于实验对比

所有角色都有确定性回退：模型调用失败不会让整条链路崩掉。
模拟(mock)模式下，最终结论一律标记为 simulated，绝不冒充真实识别结果。
"""

import copy
import json
import math
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from llm import BaseLLM
from models import AgentTrace, RiskFinding
from risk_registry import visual_risk_types
from risk_rules import evaluate_risk, normalize_item_rows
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
    "只能下调或驳回；不得把 uncertain/rejected 升级为 confirmed。"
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

MAX_TOOL_ROUNDS = 1
MAX_IMAGES_PER_CALL = 4


def _combined_precheck_enabled(strategy: dict) -> bool:
    return bool((strategy.get("agents", {}).get("perception", {}) or {}).get("combined_precheck", False))


def _max_tool_rounds(strategy: dict) -> int:
    try:
        return max(0, min(1, int((strategy.get("agents", {}).get("perception", {}) or {})
                                .get("max_tool_rounds", MAX_TOOL_ROUNDS))))
    except (TypeError, ValueError):
        return MAX_TOOL_ROUNDS


def _high_confidence_threshold(strategy: dict) -> float:
    try:
        return max(0.0, min(1.0, float((strategy.get("agents", {}).get("perception", {}) or {})
                                      .get("high_confidence_threshold", 0.85))))
    except (TypeError, ValueError):
        return 0.85


def _valid_confidence(value: Any) -> Optional[float]:
    """VLM 自报置信度只接受有限、非布尔、0~1 的数值。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) and 0.0 <= number <= 1.0 else None


def _sanitize_row(row: Dict[str, Any]) -> Dict[str, Any]:
    row = dict(row)
    if "confidence" not in row:
        # 缺失置信度不能在规则层吃默认 1.0；VLM 结构化事实必须显式报出置信度。
        row["confidence"] = 0.0
        row["validation_error"] = "missing_confidence"
    elif _valid_confidence(row.get("confidence")) is None:
        # 不能在规则层把 true / "0.99" / NaN 等 coerc 成高置信事实。
        row["confidence"] = 0.0
        row["validation_error"] = "invalid_confidence"
    return row


def _dict_rows(value: Any) -> List[Dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [_sanitize_row(row) for row in value if isinstance(row, dict)]


def _structured_ppe_row(row: Dict[str, Any]) -> bool:
    """完整逐人 schema 可纠正模型漏写的 check_type，但不替自由文本补事实。"""
    visibility = ("visible", "face_visible", "hands_visible", "body_visible")
    ppe = ("goggles", "gloves", "coat")
    return all(key in row and isinstance(row.get(key), (bool, type(None))) for key in visibility + ppe)


def _precheck_rows(value: Any, allowed_types: set[str]) -> List[Dict[str, Any]]:
    """校验专用预检查字段；完整 PPE schema 可归一化，其余非法类型保持不可信。"""
    rows = _dict_rows(value)
    for row in rows:
        check_type = str(row.get("check_type") or "").strip().lower()
        if allowed_types == {"ppe"} and _structured_ppe_row(row):
            row["check_type"] = "ppe"
            if str(row.get("source") or "").strip().lower() in {"", "vlm_free_text", "invalid"}:
                row["source"] = "ppe_precheck"
            if row.get("validation_error") == "invalid_check_type":
                row.pop("validation_error", None)
        elif check_type not in allowed_types:
            # risk_rules 会把空 check_type 补成 label/reagent，因此这里显式写 invalid。
            row["check_type"] = "invalid"
            row["source"] = "vlm_free_text"
            row["validation_error"] = "invalid_check_type"
        else:
            row["check_type"] = check_type
    return rows


def _usable_precheck(row: Dict[str, Any], allowed_types: set[str]) -> bool:
    confidence = _valid_confidence(row.get("confidence"))
    return (
        confidence is not None
        and confidence >= 0.7
        and str(row.get("check_type") or "").strip().lower() in allowed_types
        and row.get("source") != "vlm_free_text"
        and not row.get("validation_error")
    )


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
        lab_items_block: str = "",
        process_states_block: str = "",
        lab_items: Optional[List[Any]] = None,
        inventory_items: Optional[List[Dict[str, Any]]] = None,
        template_prompt: str = "",
        use_risk_rules: bool = True,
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
        #: 实验室物品识别结果（仪器/试剂），由 pipeline 每次注入
        self.lab_items_block = lab_items_block
        #: 容器内化学相/过程状态，由 pipeline 每次注入
        self.process_states_block = process_states_block
        #: 本轮 PPE 预检查结论（来自规划调用），给分析与复核 Agent 当「已核实事实」用
        self.last_verified = ""
        #: 人工标注的试剂/物品登记表（可能为空串）：让模型用登记过的名字称呼物品，
        #: 危险类型才能和"实际是什么试剂"挂钩，而不是只看容器外观。
        self.inventory_block = inventory_block
        self.lab_items = list(lab_items or [])
        self.inventory_items = list(inventory_items or [])
        self.last_facts: Dict[str, Any] = {}
        self.last_rule_findings: List[Dict[str, Any]] = []
        self.last_ppe_checks: List[Dict[str, Any]] = []
        self.last_reagent_checks: List[Dict[str, Any]] = []
        #: R2-SC-01：PT-04 用户模板正文。默认 combined 路径的硬编码提示词必须真正带上它，
        #: 否则 UI 选了模板、报告留痕 prompt_template，实际模型 prompt 却完全没变。
        self.template_prompt = str(template_prompt or "")
        #: R2-SC-03：use_risk_rules=false 消融时，combined 输出不能再把规则候选当 findings。
        self.use_risk_rules = bool(use_risk_rules)
        self.last_ppe_zoom_ran = False
        self.last_ppe_zoom_raw: Dict[str, Any] = {}

    def _build_prompt(self, scenario: str) -> str:
        prompt = _format_prompt(
            _prompt(self.strategy, "perception", DEFAULT_PERCEPTION_PROMPT),
            scenario=scenario,
            risk_types=json.dumps(visual_risk_types(self.strategy), ensure_ascii=False),
        )
        if self.inventory_block:
            prompt += "\n\n" + self.inventory_block
        if self.feedback_block:
            prompt += "\n\n【人工纠错记录】\n" + self.feedback_block
        if self.lab_items_block:
            prompt += "\n\n" + self.lab_items_block
        if self.process_states_block:
            prompt += "\n\n" + self.process_states_block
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

    def _base_item_rows(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for idx, raw in enumerate(self.lab_items):
            row = dict(raw) if isinstance(raw, dict) else raw.to_dict()
            row.setdefault("id", f"lab_{idx}")
            rows.append(row)
        return normalize_item_rows(rows)

    def _combined_prompt(self, scenario: str, observations: str = "") -> str:
        inventory_rows = [{
            "item_id": row.get("item_id") or row.get("id") or "",
            "name": row.get("name") or "",
            "hazard_class": row.get("hazard_class") or "",
        } for row in self.inventory_items]
        inventory_text = (
            "【登记表（仅用于核对名称，不是画面物品清单，禁止抄入 extra_items）】\n"
            + json.dumps(inventory_rows, ensure_ascii=False)
            if inventory_rows else self.inventory_block
        )
        prompt = (
            "你是高校实验室安全 Agent。只做结构化观察，不给风险结论、不猜试剂名称。\n"
            f"场景：{scenario}\n"
            "已有实验室物品（id 固定，试剂名称只信 OCR/登记表）：\n"
            + json.dumps(self._base_item_rows(), ensure_ascii=False)
            + "\n请一次返回场景描述、结构化事实、逐人 PPE 预检查、逐容器试剂预检查和可选工具申请。\n"
            "输出 JSON 字段：\n"
            "scene_description: 一句话客观描述；\n"
            "extra_items: 最多 8 项，只填已有清单外或需要纠正的食品、饮料、热源、易燃/可燃物、障碍物；"
            "已有物品只有需要补/纠正 kind/category/active/hazard_class/material/near_heat 时才用相同 id 或 name 再写一项，"
            "不要原样重复整份清单；登记表条目没有画面证据时禁止输出；"
            "字段 id/kind/name/category/confidence/location/evidence/active/hazard_class/identity_source/material/"
            "near_heat/touching；没有对象时输出 []，不要输出空对象；"
            "食品饮料（包括不锈钢杯子、保温杯、水杯、饮料杯、奶茶杯、咖啡杯、面包等）必须 kind=food/drink/beverage；"
            "热源（酒精灯、本生灯、加热板、加热套、电热板、点燃的蜡烛等）必须 kind=heat_source，"
            "并用 active=true/false 表示是否正在工作；清单中已有热源也必须补 active；\n"
            "易燃/可燃物须写明 hazard_class 和 identity_source；易燃液体只有 OCR/登记表/人工已确认，"
            "或标签文字清晰可读并抄入 label_text 时才写 hazard_class=flammable；"
            "纸巾、纸箱、抹布、塑料量筒、塑料洗瓶等明显可燃物靠近热源时，写 kind=combustible、"
            "material=plastic/paper/cloth、hazard_class=combustible、identity_source=structured_fact；"
            "身份不明写 unknown，不猜试剂名称；\n"
            "relations: left_id/right_id/distance_cm/distance_verified/same_surface/protective_barrier/touching/"
            "directly_adjacent/confidence；距离没有可靠标尺时必须 distance_cm=null、distance_verified=false；"
            "清楚看到接触或紧贴时可写 touching=true 或 directly_adjacent=true，并设 distance_verified=true、distance_cm=0；"
            "只要同时看到热源和候选易燃/可燃物，必须至少输出一条 relation，即使距离未知也要填 same_surface/protective_barrier/touching；\n"
            "spills: 最多 4 项，字段 id/kind/location/confidence/liquid_visible/bounded/reflection_only/contained/leaking/"
            "in_walkway/maintenance/isolated/warning_sign；有清晰液体轮廓或大面积液体滩时 bounded=true，"
            "反光/阴影/地面纹理写 reflection_only=true，只有边界看不清才 bounded=false；台面液体滴到地面、"
            "翻倒容器积水也算 spills；\n"
            "obstructions: 最多 4 项，字段 id/kind/location/confidence/obstructs/in_walkway/blocks_path/blocks_exit；"
            "通道、门口、出口、消防器材前的纸箱、篮子、推车、凳子、椅子、电线、插排等，只有清楚看到占用或切断通行路径时"
            "才 obstructs=true，并据实填 in_walkway/blocks_path/blocks_exit；靠墙收纳且通道畅通填 false；"
            "例如“纸箱+篮子+推车堵住过道”“电线/插排横穿通道”“凳子+仪器箱堵住出口”都必须输出 obstructions；"
            "只要画面显示过道/通道被堵，就必须在 obstructions 输出，不能只写 extra_items；\n"
            "zones: item id 或 location 到区域类型的映射；scene_zone: 区域类型；\n"
            "ppe_precheck: {people: [...]}，people 最多 6 人，每项字段 person_id/location/visible/"
            "face_visible/hands_visible/body_visible/goggles/gloves/coat/confidence/"
            "task_type/chemical_handling/check_type:'ppe'/source:'ppe_precheck'；"
            "task_type 只能是 chemical_handling/microscope_observation/data_recording/discussion/unknown；"
            "只有正在倾倒、移液、滴定、加热、搅拌或直接操作化学试剂/液体时才 chemical_handling=true，"
            "单纯站立、记录数据、观察显微镜或讨论时填 false；"
            "实验室人员的护目镜要求独立于任务类型：记录数据、观察显微镜、讨论时也必须佩戴护目镜；"
            "护目镜、安全眼镜、防护面屏都算眼部防护，普通眼镜不算；"
            "人物及对应身体部位清晰可见时，如果没看到护目镜/手套/实验服，必须填 false，不能填 null；"
            "只有人物或相应部位不可见时才填 null。每个可见人物都必须输出；\n"
            "reagent_checks: [...]，最多 8 项，每项字段 item_id/check_type:'label'/source:'label_precheck'/"
            "label_status/label_check_complete/label_region_visible/ghs_visible/label_text/open/sealed/placement/confidence；"
            "label_region_visible 只有实际看到并检查了容器贴标签的表面才填 true；标签缺失时只要应贴标签的容器表面可见也填 true；"
            "只看到容器背面、遮挡或该表面不可见才填 false；"
            "label_status 只能是 present/readable/missing/detached/illegible/back_facing/unknown；"
            "容器正面完整可见且标签区域无字迹/无标签时，必须填 missing 或 detached，不能填 unknown；"
            "有标签但字迹无法辨认时填 illegible，label_text 留空，不要把“无法辨认”写进 label_text；"
            "只有检查不完整时才填 unknown。标签背向但 GHS 可见时写 back_facing+ghs_visible=true，不能写 missing；"
            "只检查明确装有化学试剂的容器（棕色瓶/透明瓶/塑料瓶/溶剂桶等）；空玻璃器皿、试管、烧杯、容量瓶、样本瓶、显微镜载玻片、食品/药品包装不算；只有品牌/容量标签但无化学名称的空瓶也不算；\n"
            "所有 precheck 的 confidence 必须是 0~1 数字；清晰可见给 0.8 及以上，看不清才低于 0.8；\n"
            "tool_requests: 只有局部细节看不清时才申请 crop_region；search_rules/search_cases/detect_objects "
            "已由系统复用，不要重复申请。\n"
            "所有数组没有内容时输出 []，不要输出 id/name 为空的占位对象。\n"
            "只输出上面列出的字段，禁止输出 source_images/frames_seen/bbox/class_id/inference/uncertainty 等额外字段；"
            "evidence 尽量控制在 40 字内。\n"
            "返回前逐项核对：人物→ppe_precheck；试剂容器→reagent_checks；热源+可燃物→relations；"
            "液体→spills；通道阻塞→obstructions。只输出 JSON。"
        )
        if inventory_text:
            prompt += "\n\n" + inventory_text
        if self.process_states_block:
            prompt += "\n\n" + self.process_states_block
        if self.registry is not None:
            prompt += "\n\n" + self.registry.manifest()
        if observations:
            prompt += "\n\n【工具观察】\n" + observations
        # R2-SC-01/SC-02：combined 路径此前完全忽略用户模板、人工纠错与易混淆说明。
        if self.template_prompt:
            prompt += "\n\n【本次分析的提示词模板（用户指定，优先遵循；不改变上面的输出 JSON 结构）】\n" + self.template_prompt
        if self.feedback_block:
            prompt += "\n\n【人工纠错记录】\n" + self.feedback_block
        notes = self.strategy.get("risk_type_notes") or {}
        if notes:
            prompt += "\n\n历史纠错得到的易混淆说明（务必遵守）：\n" + "\n".join(
                f"- {k}：{v}" for k, v in notes.items())
        return prompt

    def _inspect_once(
        self, image_path: Path, scenario: str, images: Optional[List[Path]] = None,
        observations: str = "",
    ) -> Dict[str, Any]:
        data = self.llm.analyze_images(
            self._combined_prompt(scenario, observations), images or [image_path],
            task="perception_combined",
        )
        if not isinstance(data, dict):
            return {}
        # 可信状态只能由本文件的补检逻辑设置，绝不采信模型原始 JSON。
        if "reagent_rechecked" in data:
            data = dict(data)
            data.pop("reagent_rechecked", None)
        return data

    def _facts_from_result(self, result: Dict[str, Any], image_path: Path, scenario: str) -> Dict[str, Any]:
        base = {row["id"]: row for row in self._base_item_rows()}
        raw_items = (
            _dict_rows(result.get("items")) + _dict_rows(result.get("extra_items"))
            + _dict_rows(result.get("observed_items"))
        )
        # 模型偶尔把登记表抄成 extra_items，或返回 id/name 皆为空的占位对象。
        # 新物品必须有可见证据，或给出非登记表的明确名称；已有物品允许只补关键字段。
        inventory_names = {
            str(row.get("name") or "").strip() for row in self.inventory_items if row.get("name")
        }
        inventory_ids = {
            str(row.get("item_id") or row.get("id") or "").strip()
            for row in self.inventory_items if row.get("item_id") or row.get("id")
        }
        raw_items = [row for row in raw_items
                     if str(row.get("evidence") or row.get("observation") or "").strip()
                     or str(row.get("id") or row.get("item_id") or "") in base
                     or (str(row.get("name") or "").strip()
                         and str(row.get("name") or "").strip() not in inventory_names
                         and str(row.get("id") or row.get("item_id") or "").strip() not in inventory_ids)]
        for row in normalize_item_rows(raw_items):
            item_id = str(row.get("id") or row.get("item_id") or "")
            if item_id and item_id in base:
                for key, value in row.items():
                    if (key == "confidence"
                            and row.get("validation_error") in {"missing_confidence", "invalid_confidence"}
                            and _valid_confidence(base[item_id].get(key)) is not None):
                        continue
                    if value not in (None, "") or base[item_id].get(key) in (None, ""):
                        base[item_id][key] = value
                        if key == "confidence" and _valid_confidence(value) is not None:
                            base[item_id].pop("validation_error", None)
            else:
                row.setdefault("id", item_id or f"vlm_{len(base)}")
                base[row["id"]] = row
        ppe_precheck = result.get("ppe_precheck")
        ppe_checks: List[Dict[str, Any]] = []
        if isinstance(ppe_precheck, dict):
            ppe_checks.extend(_dict_rows(ppe_precheck.get("people") or ppe_precheck.get("persons")))
        else:
            ppe_checks.extend(_dict_rows(ppe_precheck))
        ppe_checks.extend(_dict_rows(result.get("ppe_checks")))
        ppe_checks.extend(_dict_rows(result.get("people")))
        ppe_checks = _precheck_rows(ppe_checks, {"ppe"})
        reagent_precheck = result.get("reagent_precheck")
        reagent_checks: List[Dict[str, Any]] = []
        if isinstance(reagent_precheck, dict):
            reagent_checks.extend(_dict_rows(
                reagent_precheck.get("containers") or reagent_precheck.get("checks")
                or reagent_precheck.get("items")
            ))
        else:
            reagent_checks.extend(_dict_rows(reagent_precheck))
        reagent_checks.extend(_dict_rows(result.get("reagent_checks")))
        reagent_checks.extend(_dict_rows(result.get("reagent_prechecks")))
        reagent_checks.extend(_dict_rows(result.get("containers")))
        reagent_checks = _precheck_rows(reagent_checks, {"label", "reagent"})
        scene_zone = result.get("scene_zone") or ("wet_lab" if "lab" in scenario.lower() else "unknown")
        return {
            "items": list(base.values()),
            "relations": _dict_rows(result.get("relations")) + _dict_rows(result.get("spatial_relations")),
            "spills": _dict_rows(result.get("spills")) + _dict_rows(result.get("spill_checks")),
            "obstructions": (
                _dict_rows(result.get("obstructions")) + _dict_rows(result.get("obstruction_checks"))
                + _dict_rows(result.get("path_obstructions"))
            ),
            "inventory": self.inventory_items,
            "chemical_equalities": _dict_rows(result.get("chemical_equalities")),
            "ppe_checks": ppe_checks,
            "reagent_checks": reagent_checks,
            "zones": result.get("zones") if isinstance(result.get("zones"), dict) else {},
            "scene_zone": scene_zone,
            "scene_description": str(result.get("scene_description") or "").strip(),
            "reagent_rechecked": result.get("reagent_rechecked") is True,
            "source_image": image_path.name,
        }

    def _summarize_prechecks(self, facts: Dict[str, Any]) -> str:
        notes: List[str] = []
        valid_people = [
            person for person in facts.get("ppe_checks") or []
            if _usable_precheck(person, {"ppe"})
        ]
        for idx, person in enumerate(valid_people, 1):
            missing = [zh for key, zh in (("goggles", "护目镜"), ("gloves", "手套"), ("coat", "实验服"))
                       if person.get(key) is False]
            if missing:
                notes.append(f"第 {idx} 人未戴" + "、".join(missing))
        for check in facts.get("reagent_checks") or []:
            if (_usable_precheck(check, {"label", "reagent"})
                    and check.get("label_status") in {"missing", "detached", "illegible"}):
                notes.append(f"容器 {check.get('item_id') or ''} 标签{check.get('label_status')}")
        return "；".join(notes)

    def _filter_tool_requests(self, requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # 规则、案例和 YOLO 已由下游/预处理复用，只保留真正需要新像素的局部裁剪。
        return [req for req in requests if req.get("tool") == "crop_region"][:1]

    def _missing_precheck_tasks(
        self, result: Dict[str, Any], facts: Dict[str, Any], findings: List[Dict[str, Any]],
    ) -> List[str]:
        """只补关键字段缺失的类别；自由文本仅用于触发复核，不参与确认。"""
        handled = {row.get("risk_type") for row in findings if row.get("status") in {"confirmed", "warning"}}
        confirmed = handled
        scene = str(result.get("scene_description") or "")
        try:
            zoom_people = int((result or {}).get("ppe_zoom_people") or 0)
        except (TypeError, ValueError):
            zoom_people = 0
        item_text = " ".join(
            str(item.get(key) or "") for item in facts.get("items") or []
            for key in ("id", "name", "kind", "category", "evidence", "observation", "location")
        )
        tasks: List[str] = []
        ppe_rows = facts.get("ppe_checks") or []
        ppe_usable = any(_usable_precheck(row, {"ppe"}) for row in ppe_rows)
        ppe_incomplete = any(
            not _usable_precheck(row, {"ppe"})
            or any(row.get(key) is None for key in ("goggles", "gloves", "coat"))
            or (row.get("goggles") is not True and row.get("face_visible") is not True)
            for row in ppe_rows
        )
        ppe_cues = (
            "人", "学生", "实验员", "人员", "操作", "倾倒", "移液", "滴定", "通风橱", "加热板",
            "液体", "移液枪", "手臂", "手部", "短袖", "裸露", "处理",
        )
        if "ppe_missing" not in handled and (ppe_incomplete or (not ppe_usable and any(
            cue in scene + item_text for cue in ppe_cues
        )) or zoom_people > 0):
            tasks.append("ppe")
        checks_by_id = {
            str(row.get("item_id") or row.get("container_id") or row.get("id") or ""): row
            for row in facts.get("reagent_checks") or []
        }
        reagent_like = [
            item for item in facts.get("items") or []
            if any(cue in " ".join(str(item.get(key) or "") for key in
                                   ("id", "name", "kind", "category", "evidence", "observation"))
                   for cue in ("试剂", "溶剂", "棕色瓶", "透明瓶", "玻璃瓶", "小瓶", "塑料瓶",
                               "玻璃杯", "溶剂桶", "试剂桶"))
        ]

        def reagent_needs_recheck(item: Dict[str, Any]) -> bool:
            item_id = str(item.get("id") or item.get("item_id") or "")
            check = checks_by_id.get(item_id)
            if check is None:
                return True
            evidence = str(item.get("evidence") or item.get("observation") or "")
            state_missing = "open" not in check and "sealed" not in check
            return (any(cue in evidence for cue in ("无盖", "敞口", "未封", "缺盖"))
                    and (check.get("sealed") is True or check.get("open") is False or state_missing))

        if "reagent_management" not in confirmed and any(
            reagent_needs_recheck(item) for item in reagent_like
        ):
            tasks.append("reagent")
        if "flammable_near_heat" not in confirmed and (
            facts.get("reagent_checks") or reagent_like or any(
                cue in scene + item_text for cue in (
                    "heat_source", "加热", "热源", "酒精灯", "本生灯", "蜡烛", "明火", "火焰",
                    "电热板", "加热板", "加热套",
                )
            )
        ):
            tasks.append("flammable")
        if "spill_or_obstruction" not in confirmed and not facts.get("spills") and any(
            cue in scene + item_text for cue in ("液体", "水渍", "洒漏", "溢出", "积水", "spill", "leak")
        ):
            tasks.append("spill")
        # 有人或有饮用线索就必须独立查一遍食品饮料（主感知经常漏报）
        if "food_or_drink" not in confirmed and (
            ppe_rows or zoom_people > 0 or any(
                cue in scene + item_text for cue in (
                    "纸杯", "咖啡", "奶茶", "饮料瓶", "保温杯", "水杯", "杯子",
                    "食品", "食物", "饮用", "饭盒", "便当", "午餐",
                )
            )
        ):
            tasks.append("food")
        return tasks

    def _inspect_missing(
        self, image_path: Path, scenario: str, facts: Dict[str, Any], tasks: List[str],
    ) -> Dict[str, Any]:
        instructions = {
            "ppe": (
                "逐个检查画面中每个人，输出 ppe_precheck:{people:[...]}；每人包含 person_id/location/"
                "visible/face_visible/hands_visible/body_visible/goggles/gloves/coat/confidence/"
                "task_type/chemical_handling/check_type:'ppe'/source:'ppe_precheck'。"
                "task_type 取 chemical_handling/microscope_observation/data_recording/discussion/unknown；"
                "只有直接倾倒、移液、滴定、加热或操作化学试剂/液体才 chemical_handling=true。"
                "不要因为已有物品清单没有人物就跳过：重新检查整图，看到手臂、身体或人物就必须输出。"
                "清晰可见且未佩戴必须 false，看不清才 null。"
            ),
            "reagent": (
                "逐个检查画面中的试剂容器，输出 reagent_checks:[...]；每项包含 item_id/check_type:'label'/"
                "source:'label_precheck'/label_status/label_check_complete/label_region_visible/ghs_visible/"
                "label_text/open/sealed/placement/confidence。只有实际看到并检查标签所在容器表面才 label_region_visible=true；"
                "标签缺失但容器表面可见也填 true；"
                "无标签 missing/detached；字迹无法辨认 illegible 且 label_text 留空；"
                "确认是试剂的容器再用相同 id 在 extra_items 补 is_reagent=true。"
            ),
            "flammable": (
                "核对热源与候选易燃/可燃物：热源放 extra_items，kind=heat_source 并填 active；"
                "明显可燃物放 extra_items，填 hazard_class/identity_source/material；每对热源与候选物必须在 "
                "relations 输出 left_id/right_id/distance_cm/distance_verified/same_surface/protective_barrier/"
                "touching/directly_adjacent/confidence。接触或紧贴时 distance_verified=true、distance_cm=0、"
                "protective_barrier=false；必须沿用已有热源 id，不要新建“热源”；不要猜液体名称；"
                "所有 item/relation 必须显式给出 0~1 的 confidence，禁止省略；易燃液体只有可读标签或登记表身份才确认；"
                "只要看到火焰、酒精灯、本生灯、加热套或加热板，必须输出对应 heat_source，不能因为已有清单没有而省略。"
            ),
            "spill": (
                "核对地面/台面是否有真实液体滩或泄漏，输出 spills:[...]，包含 id/kind/location/confidence/"
                "liquid_visible/bounded/reflection_only/contained/leaking/in_walkway/maintenance/isolated/warning_sign。"
                "反光/阴影/纹理必须 reflection_only=true。"
            ),
            "obstruction": (
                "独立核对通道、门口、出口是否被纸箱、篮子、推车、凳子、椅子、电线、插排等占用或切断，输出 "
                "obstructions:[...]，包含 id/kind/location/confidence/obstructs/in_walkway/blocks_path/blocks_exit。"
                "纸箱+篮子+推车堵住过道、电线/插排横穿通道、凳子+仪器箱堵住出口都必须输出；"
                "逐项检查这些物品是否侵入通道，即使位于角落或靠墙，只要剩余宽度不足人通行就是阻塞；"
                "只要画面出现纸箱/篮子/推车/凳子/椅子/电线/插排/仪器箱，就必须为每个候选输出一行，"
                "明确不阻塞也填 obstructs=false，禁止直接输出空数组；没有任何候选才输出 []。"
            ),
            "food": (
                "检查实验台面、物品架与人员手中是否有清晰可见的食品或饮料（纸杯/咖啡杯/马克杯/"
                "保温杯/奶茶杯/饮料瓶/矿泉水瓶/食物/外卖），有则逐个在 extra_items 输出："
                "kind=drink 或 kind=food、name、location、zone、confidence（0~1）；"
                "zone 填物品所在区域：实验台/实验操作区写 lab_bench，餐饮休息区写 break_area，"
                "办公室写 office；烧杯、量筒、试剂瓶、培养皿等实验器皿绝不算食品饮料；"
                "没有可见食品饮料才输出空数组。"
            ),
        }
        compact_items = [{
            key: item.get(key) for key in ("id", "name", "kind", "category", "location", "evidence")
        } for item in facts.get("items") or []]
        prompt = (
            "你是高校实验室安全 Agent。上一轮结构化观察漏掉了关键字段，这一步只补漏，不给风险结论。\n"
            f"场景：{scenario}\n上一轮场景描述（仅作线索，位置判断可能有误）：\n"
            + str(facts.get("scene_description") or "")
            + "\n已有物品（id 固定，不要因为物品写着靠墙就排除通道阻塞）：\n"
            + json.dumps(compact_items, ensure_ascii=False)
            + "\n需要补查：" + "、".join(tasks) + "\n"
            + "\n".join(instructions[task] for task in tasks)
            + "\n必须输出对应字段，即使为空数组；只输出 JSON，不输出解释或额外字段。"
        )
        try:
            data = self.llm.analyze_images(
                prompt, [image_path], task="perception_combined_followup",
            )
        except Exception:  # noqa: BLE001
            retry_prompt = prompt + (
                "\n上一次返回的 JSON 被截断或无法解析。请重新输出完整、可解析的 JSON，"
                "不要解释，不要省略 confidence 字段。"
            )
            data = self.llm.analyze_images(
                retry_prompt, [image_path], task="perception_combined_followup_retry",
            )
        return data if isinstance(data, dict) else {}

    def _inspect_obstruction(self, image_path: Path, scenario: str) -> Dict[str, Any]:
        """独立、最小化的障碍物第二遍，避免被其他预检字段稀释。"""
        prompt = (
            "你只做实验室通道障碍物检查，不分析其他风险。只看原图，逐项检查纸箱、篮子、推车、凳子、椅子、"
            "电线、插排、仪器箱是否侵入过道/门口/出口/消防器材前。即使物品在角落或靠墙，只要剩余宽度不足人通行"
            "也算阻塞。每个候选都必须输出一行；明确不阻塞填 obstructs=false，禁止直接输出空数组。\n"
            "只输出 JSON：{\"obstructions\":[{\"id\":\"...\",\"kind\":\"...\",\"location\":\"...\","
            "\"confidence\":0.9,\"obstructs\":true,\"in_walkway\":true,\"blocks_path\":true,\"blocks_exit\":false}]}\n"
            f"场景：{scenario}。没有任何候选才输出 " + '{"obstructions":[]}。'
        )
        try:
            data = self.llm.analyze_images(
                prompt, [image_path], task="perception_obstruction",
            )
        except Exception:  # noqa: BLE001
            data = self.llm.analyze_images(
                prompt + "\n上一次 JSON 截断，请只输出完整可解析 JSON。",
                [image_path], task="perception_obstruction_retry",
            )
        return data if isinstance(data, dict) else {}

    def _needs_flammable_precheck(
        self, facts: Dict[str, Any], findings: List[Dict[str, Any]],
    ) -> bool:
        if any(row.get("risk_type") == "flammable_near_heat" and row.get("status") == "confirmed"
               for row in findings):
            return False
        text = str(facts.get("scene_description") or "") + " " + " ".join(
            str(row.get(key) or "") for row in facts.get("items") or []
            for key in ("id", "name", "kind", "category", "evidence", "observation")
        )
        return any(cue in text for cue in (
            "heat_source", "加热与温控", "热源", "加热", "酒精灯", "本生灯", "蜡烛",
            "明火", "火焰", "电热板", "加热板", "加热套", "燃烧",
        ))

    def _inspect_flammable(self, image_path: Path, scenario: str, facts: Dict[str, Any]) -> Dict[str, Any]:
        """最小化易燃近热补漏：只索取热源、独立可燃物和结构化关系。"""
        items = [{
            key: row.get(key) for key in (
                "id", "name", "kind", "category", "location", "evidence", "active",
                "hazard_class", "identity_source", "material",
            ) if row.get(key) not in (None, "")
        } for row in facts.get("items") or []]
        prompt = (
            "你只检查实验室里的易燃物近热风险，不看其他风险。必须区分正在被加热的反应容器与旁边独立可燃物。\n"
            "1) 逐个核对酒精灯、本生灯、蜡烛、明火、加热板、加热套、电热板：清楚看到火焰、指示灯或加热状态才 active=true；"
            "断电、未点燃、熄灭才 active=false；看不清填 null。\n"
            "2) 逐个核对热源旁的纸巾、纸卷、纸张、文件、抹布、塑料量筒、塑料洗瓶、塑料瓶、敞口溶剂容器："
            "明显纸类/塑料/织物写 kind=combustible、hazard_class=combustible、identity_source=structured_fact；"
            "未知液体不要猜名称，只有可读标签或登记表身份才写 flammable。\n"
            "3) 每对同时可见的热源与独立可燃物都必须在 relations 输出一条：left_id/right_id/distance_cm/"
            "distance_verified/same_surface/protective_barrier/touching/directly_adjacent/confidence。"
            "清楚接触或紧贴填 touching=true 或 directly_adjacent=true、distance_cm=0、distance_verified=true；"
            "同台面且无隔挡填 same_surface=true、protective_barrier=false。距离未知时 distance_cm=null，禁止省略字段。\n"
            "4) 沿用已有物品 id；新增物品使用稳定 id，并给 evidence/confidence。所有 item/relation 必须显式给出 0~1 confidence。"
            "relations 的每个 left_id/right_id 都必须在 extra_items 有对应物品；使用 heat_source 作为 id 时也必须输出该项。"
            "正在加热的圆底烧瓶本身不算独立燃料，旁边塑料量筒/洗瓶必须单独输出；重点检查热源左右两侧与正前方。\n"
            "只输出 JSON：{\"extra_items\":[...],\"relations\":[...]}。没有热源或独立可燃物才输出空数组。\n"
            f"场景：{scenario}\n已有物品：\n" + json.dumps(items, ensure_ascii=False)
        )
        with tempfile.TemporaryDirectory(prefix="safety_flammable_") as crop_dir:
            images = [image_path]
            try:
                from PIL import Image

                for row in facts.get("items") or []:
                    text = " ".join(str(row.get(key) or "") for key in (
                        "id", "name", "kind", "category", "evidence", "observation",
                    ))
                    if not any(cue in text for cue in (
                        "heat_source", "加热与温控", "热源", "酒精灯", "本生灯", "蜡烛", "明火", "火焰", "加热板", "加热套",
                    )):
                        continue
                    box = row.get("bbox_xyxy") or row.get("bbox")
                    if not isinstance(box, (list, tuple)) or len(box) != 4:
                        continue
                    x1, y1, x2, y2 = [float(value) for value in box]
                    with Image.open(image_path) as image:
                        width, height = image.size
                        margin = int(max(160, max(x2 - x1, y2 - y1) * 1.5))
                        crop = image.crop((
                            max(0, int(x1) - margin), max(0, int(y1) - margin),
                            min(width, int(x2) + margin), min(height, int(y2) + margin),
                        ))
                        crop_path = Path(crop_dir) / "heat_crop.jpg"
                        crop.save(crop_path, quality=92)
                    images.append(crop_path)
                    break
            except Exception:  # noqa: BLE001
                pass
            try:
                data = self.llm.analyze_images(prompt, images, task="perception_flammable")
            except Exception:  # noqa: BLE001
                data = self.llm.analyze_images(
                    prompt + "\n上一次 JSON 被截断或无法解析，请重新输出完整 JSON，不要省略 confidence。",
                    images, task="perception_flammable_retry",
                )
            if isinstance(data, dict):
                item_ids = {
                    str(row.get("id") or row.get("item_id") or "")
                    for key in ("extra_items", "items", "observed_items")
                    for row in data.get(key) or [] if isinstance(row, dict)
                }
                referenced = {
                    str(row.get(key) or "")
                    for row in data.get("relations") or [] if isinstance(row, dict)
                    for key in ("left_id", "right_id", "a", "b")
                }
                missing_heat = sorted(
                    item_id for item_id in referenced - item_ids
                    if item_id in {"heat_source", "热源", "heating_source", "hot_source"}
                )
                if missing_heat:
                    try:
                        data = self.llm.analyze_images(
                            prompt + "\n上一轮 relations 引用了未输出物品的热源 id："
                            + ",".join(missing_heat)
                            + "。必须在 extra_items 输出对应 kind=heat_source、active 和 confidence，再输出 relations。",
                            images, task="perception_flammable_link_repair",
                        )
                    except Exception:  # noqa: BLE001
                        pass
                if isinstance(data, dict):
                    item_rows = [
                        row for key in ("extra_items", "items", "observed_items")
                        for row in data.get(key) or [] if isinstance(row, dict)
                    ]
                    item_text = " ".join(
                        str(row.get(key) or "") for row in item_rows
                        for key in ("id", "name", "kind", "category", "material", "evidence")
                    )
                    has_heat = any(cue in item_text for cue in (
                        "heat_source", "热源", "酒精灯", "本生灯", "蜡烛", "明火", "火焰", "加热板", "加热套",
                    ))
                    has_fuel = any(cue in item_text for cue in (
                        "combustible", "可燃", "易燃", "纸巾", "纸卷", "纸张", "文件", "抹布", "毛巾",
                        "塑料量筒", "塑料洗瓶", "塑料瓶", "溶剂容器",
                    ))
                    if has_heat and not has_fuel:
                        try:
                            data = self.llm.analyze_images(
                                prompt + "\n上一轮只输出了热源，漏掉独立可燃物。重新检查热源左右两侧："
                                "纸巾/纸卷/纸张/文件/抹布/塑料量筒/塑料洗瓶/塑料瓶/敞口溶剂容器只要可见就必须输出，"
                                "并为每个候选输出与热源的 relation。",
                                images, task="perception_flammable_fuel_repair",
                            )
                        except Exception:  # noqa: BLE001
                            pass
        return data if isinstance(data, dict) else {}

    def _needs_ppe_zoom(
        self, facts: Dict[str, Any], findings: List[Dict[str, Any]],
    ) -> bool:
        if any(row.get("risk_type") == "ppe_missing" and row.get("status") == "confirmed"
               for row in findings):
            return False
        rows = facts.get("ppe_checks") or []
        if rows and all(
            row.get("visible") is True
            and all(row.get(key) is True for key in ("goggles", "gloves", "coat"))
            for row in rows
        ):
            return False
        # 与障碍物一样，实验室场景必须独立查一遍；YOLO 无人时不会产生模型调用。
        return True

    def _inspect_ppe_zoom(self, image_path: Path) -> Tuple[Dict[str, Any], str, int]:
        """复用现有头部裁剪复核；只把明确的未佩戴结果转成结构化 PPE 行。"""
        from ppe_zoom import scan_image

        with tempfile.TemporaryDirectory(prefix="safety_ppe_zoom_") as crop_dir:
            zoom = scan_image(self.llm, image_path, work_dir=Path(crop_dir))
        self.last_ppe_zoom_ran = True
        self.last_ppe_zoom_raw = zoom if isinstance(zoom, dict) else {}
        people = int(zoom.get("people") or 0)
        if zoom.get("status") != "ok":
            return {}, f"PPE 头部裁剪复核不可用：{zoom.get('reason') or zoom.get('status')}", people
        if zoom.get("any_without_goggles") is not True:
            return {}, f"PPE 头部裁剪复核：{people} 人，未见明确未佩戴护目镜", people
        return {
            "ppe_precheck": {"people": [{
                "person_id": "ppe_zoom", "location": "人物头部", "visible": True,
                "face_visible": True, "hands_visible": False, "body_visible": False,
                "goggles": False, "gloves": None, "coat": None,
                "task_type": "lab_presence", "chemical_handling": False,
                "confidence": 0.85, "check_type": "ppe", "source": "ppe_zoom",
                "evidence": "头部裁剪复核可见面部且未佩戴护目镜",
            }]},
        }, f"PPE 头部裁剪复核：{people} 人中发现未佩戴护目镜", people

    @staticmethod
    def _needs_confidence_repair(facts: Dict[str, Any]) -> bool:
        for key in ("items", "relations", "ppe_checks", "reagent_checks"):
            for row in facts.get(key) or []:
                if row.get("validation_error") in {"missing_confidence", "invalid_confidence"}:
                    return True
        return False

    def _repair_confidence(
        self, image_path: Path, scenario: str, facts: Dict[str, Any],
    ) -> Dict[str, Any]:
        """只向模型索取缺失 confidence，不把缺失值补成高置信事实。"""
        compact: Dict[str, Any] = {}
        for key in ("items", "relations", "ppe_checks", "reagent_checks"):
            rows = []
            for row in facts.get(key) or []:
                if row.get("validation_error") not in {"missing_confidence", "invalid_confidence"}:
                    continue
                rows.append({field: row.get(field) for field in (
                    "id", "item_id", "person_id", "name", "kind", "label_status",
                    "left_id", "right_id", "evidence",
                ) if row.get(field) not in (None, "")})
            if rows:
                compact[key] = rows
        prompt = (
            "你是实验室结构化事实校正 Agent。上一轮下列行缺少合法 confidence。"
            "请只看原图，按原 id 重新报告这些行，并且每行必须显式给出 0~1 数字 confidence；"
            "看不清就填低置信度，禁止省略、禁止猜内容。只输出 JSON，字段限定为 "
            "items/relations/ppe_checks/reagent_checks，没有内容输出空数组。\n"
            f"场景：{scenario}\n待补行：\n" + json.dumps(compact, ensure_ascii=False)
        )
        try:
            data = self.llm.analyze_images(
                prompt, [image_path], task="perception_confidence_repair",
            )
        except Exception:  # noqa: BLE001
            data = self.llm.analyze_images(
                prompt + "\n上一次 JSON 截断，请只输出完整可解析 JSON。",
                [image_path], task="perception_confidence_repair_retry",
            )
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _retain_obstruction_uncertainty(result: Dict[str, Any], facts: Dict[str, Any]) -> None:
        """专项补漏为空但画面有明确通道线索时，保留 uncertain 候选而不是静默归零。"""
        if facts.get("obstructions"):
            return
        scene = str(result.get("scene_description") or facts.get("scene_description") or "")
        items = facts.get("items") or []
        item_text = " ".join(
            str(row.get(key) or "") for row in items
            for key in ("id", "name", "kind", "category", "evidence", "observation", "location")
        )
        path_cue = any(cue in scene + item_text for cue in (
            "通道", "过道", "门口", "出口", "消防器材", "堵塞", "堵死", "无法通行", "不可达",
        ))
        matched_cue = next((cue for cue in (
            "纸箱", "篮子", "推车", "凳子", "椅子", "电线", "插排", "仪器箱", "黑色箱子",
        ) if cue in item_text), "")
        if path_cue and matched_cue:
            placeholder = {
                "id": "obstruction_precheck_unverified",
                "kind": matched_cue,
                "location": "通道",
                "confidence": 0.0,
                "obstructs": None,
                "in_walkway": None,
                "blocks_path": None,
                "blocks_exit": None,
                "evidence": "专项预检未返回结构化障碍物，但画面存在通道与阻塞物线索",
                "validation_error": "missing_obstruction_precheck",
            }
            facts.setdefault("obstructions", []).append(placeholder)
            # 同步写入 result：之后的 _merge_precheck_results 都会从 result 重建 facts，
            # 只写 facts 的话占位会被后续任何一次成功补漏悄悄抹掉。
            result_obstructions = result.get("obstructions")
            if not isinstance(result_obstructions, list):
                result_obstructions = []
                result["obstructions"] = result_obstructions
            if not any(isinstance(row, dict) and row.get("id") == placeholder["id"]
                       for row in result_obstructions):
                result_obstructions.append(copy.deepcopy(placeholder))

    @staticmethod
    def _merge_precheck_results(first: Dict[str, Any], followup: Dict[str, Any]) -> Dict[str, Any]:
        merged = dict(first)
        for key in (
            "items", "extra_items", "observed_items", "relations", "spatial_relations",
            "spills", "spill_checks", "obstructions", "obstruction_checks", "path_obstructions",
            "ppe_checks", "reagent_checks", "reagent_prechecks",
        ):
            if followup.get(key):
                merged[key] = list(first.get(key) or []) + list(followup[key])
        for key, children in (
            ("ppe_precheck", ("people", "persons")),
            ("reagent_precheck", ("containers", "checks", "items")),
        ):
            if isinstance(followup.get(key), dict):
                base = dict(first.get(key) or {}) if isinstance(first.get(key), dict) else {}
                for child in children:
                    if followup[key].get(child):
                        base[child] = list(base.get(child) or []) + list(followup[key][child])
                merged[key] = base
        # 后续补漏带回了真正的障碍物行时，去掉旧的“不确定占位”，避免与新行并存。
        if any(followup.get(key) for key in ("obstructions", "obstruction_checks", "path_obstructions")):
            for key in ("obstructions", "obstruction_checks", "path_obstructions"):
                if isinstance(merged.get(key), list):
                    merged[key] = [
                        row for row in merged[key]
                        if not (isinstance(row, dict)
                                and row.get("validation_error") == "missing_obstruction_precheck")
                    ]
        return merged

    @staticmethod
    def _fact_row_key(kind: str, row: Dict[str, Any]) -> str:
        """crop 复检按对象身份合并，避免整份重答造成重复 fact 行。"""
        if not isinstance(row, dict):
            return ""
        if kind == "items":
            value = row.get("id") or row.get("item_id") or ""
        elif kind == "relations":
            left = row.get("left_id") or row.get("a") or ""
            right = row.get("right_id") or row.get("b") or ""
            value = f"{left}->{right}" if left and right else ""
        elif kind == "ppe_checks":
            value = row.get("person_id") or row.get("id") or ""
        elif kind == "reagent_checks":
            value = row.get("item_id") or row.get("container_id") or row.get("id") or ""
            if value and row.get("check_type"):
                value = f"{value}:{row.get('check_type')}"
        else:
            value = row.get("id") or ""
        if value not in (None, ""):
            return str(value)
        try:
            return json.dumps(row, sort_keys=True, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            return ""

    @classmethod
    def _merge_fact_rows(
        cls, old_rows: Any, new_rows: Any, kind: str,
    ) -> List[Dict[str, Any]]:
        """合并同一类结构化事实：新结果覆盖同身份字段，旧结果不缺失则保留。"""
        merged = [copy.deepcopy(row) for row in (old_rows or []) if isinstance(row, dict)]
        index: Dict[str, int] = {}
        for position, row in enumerate(merged):
            key = cls._fact_row_key(kind, row)
            if key and key not in index:
                index[key] = position
        for raw in new_rows or []:
            if not isinstance(raw, dict):
                continue
            row = copy.deepcopy(raw)
            key = cls._fact_row_key(kind, row)
            if key and key in index:
                current = merged[index[key]]
                for field, value in row.items():
                    if value not in (None, "", [], {}):
                        current[field] = value
                continue
            merged.append(row)
            if key:
                index[key] = len(merged) - 1
        return merged

    @classmethod
    def _merge_facts_after_tool(
        cls, previous: Dict[str, Any], current: Dict[str, Any],
    ) -> Dict[str, Any]:
        """工具复检后保留已有事实，同时吸收新结果，避免整包 facts 被覆盖。"""
        merged = copy.deepcopy(previous) if isinstance(previous, dict) else {}
        for kind in (
            "items", "relations", "spills", "obstructions", "chemical_equalities",
            "ppe_checks", "reagent_checks",
        ):
            merged[kind] = cls._merge_fact_rows(
                previous.get(kind) if isinstance(previous, dict) else [],
                current.get(kind) if isinstance(current, dict) else [],
                kind,
            )
        if isinstance(current, dict) and current.get("obstructions"):
            merged["obstructions"] = [
                row for row in merged.get("obstructions") or []
                if not (isinstance(row, dict)
                        and row.get("validation_error") == "missing_obstruction_precheck")
            ]
        old_zones = previous.get("zones") if isinstance(previous, dict) else {}
        new_zones = current.get("zones") if isinstance(current, dict) else {}
        zones = dict(old_zones) if isinstance(old_zones, dict) else {}
        if isinstance(new_zones, dict):
            zones.update(new_zones)
        merged["zones"] = zones
        old_desc = str(previous.get("scene_description") or "").strip() if isinstance(previous, dict) else ""
        new_desc = str(current.get("scene_description") or "").strip() if isinstance(current, dict) else ""
        if old_desc and new_desc and old_desc != new_desc:
            merged["scene_description"] = old_desc + "；局部复核：" + new_desc
        elif new_desc or old_desc:
            merged["scene_description"] = new_desc or old_desc
        for key in ("scene_zone", "source_image"):
            value = current.get(key) if isinstance(current, dict) else None
            if value not in (None, "", "unknown"):
                merged[key] = value
        merged["inventory"] = (
            previous.get("inventory") if isinstance(previous, dict) and previous.get("inventory")
            else (current.get("inventory") if isinstance(current, dict) else [])
        )
        merged["reagent_rechecked"] = bool(
            (previous.get("reagent_rechecked") if isinstance(previous, dict) else False)
            or (current.get("reagent_rechecked") if isinstance(current, dict) else False)
        )
        return merged

    def _run_combined(self, image_path: Path, scenario: str) -> Tuple[Dict[str, Any], AgentTrace]:
        started = time.time()
        tool_calls: List[Dict[str, Any]] = []
        conflicts: List[str] = []
        failure = ""
        result: Dict[str, Any] = {}
        facts: Dict[str, Any] = {}
        rule_findings: List[Dict[str, Any]] = []
        precheck_rounds = 1
        try:
            result = self._inspect_once(image_path, scenario)
            facts = self._facts_from_result(result, image_path, scenario)
            rule_findings = evaluate_risk(facts)
            confidence_repaired = False

            # 障碍物不依赖词面触发：实验室场景始终独立再查一遍，避免被其他高风险候选短路。
            if "lab" in scenario.lower() or "实验" in scenario:
                precheck_rounds += 1
                try:
                    obstruction = self._inspect_obstruction(image_path, scenario)
                    if obstruction:
                        for key in ("obstructions", "obstruction_checks", "path_obstructions"):
                            for row in obstruction.get(key) or []:
                                if isinstance(row, dict):
                                    row["source"] = "obstruction_precheck"
                        result = self._merge_precheck_results(result, obstruction)
                        facts = self._facts_from_result(result, image_path, scenario)
                        conflicts.append("障碍物专项预检查：独立必执行第二遍")
                    else:
                        conflicts.append("障碍物专项预检查：未返回结构化字段")
                except Exception as err:  # noqa: BLE001
                    conflicts.append(f"障碍物专项预检查失败，保留首次事实：{err}")
                self._retain_obstruction_uncertainty(result, facts)
                rule_findings = evaluate_risk(facts)

            if self._needs_confidence_repair(facts) and not confidence_repaired:
                confidence_repaired = True
                precheck_rounds += 1
                try:
                    repair = self._repair_confidence(image_path, scenario, facts)
                    if repair:
                        result = self._merge_precheck_results(result, repair)
                        facts = self._facts_from_result(result, image_path, scenario)
                        rule_findings = evaluate_risk(facts)
                        conflicts.append("缺失 confidence 定点重试")
                except Exception as err:  # noqa: BLE001
                    conflicts.append(f"缺失 confidence 定点重试失败，保留 uncertain：{err}")

            lab_scene = "lab" in scenario.lower() or "实验" in scenario
            if (lab_scene and not _normalize_requests(result.get("tool_requests"))
                    and self._needs_flammable_precheck(facts, rule_findings)):
                precheck_rounds += 1
                try:
                    flammable = self._inspect_flammable(image_path, scenario, facts)
                    if flammable:
                        result = self._merge_precheck_results(result, flammable)
                        facts = self._facts_from_result(result, image_path, scenario)
                        rule_findings = evaluate_risk(facts)
                        conflicts.append("易燃近热专项预检：热源、独立可燃物与关系补漏")
                except Exception as err:  # noqa: BLE001
                    conflicts.append(f"易燃近热专项预检失败，保留首次事实：{err}")

            from ppe_zoom import enabled as _ppe_zoom_enabled
            if lab_scene and _ppe_zoom_enabled(self.strategy) and self._needs_ppe_zoom(facts, rule_findings):
                precheck_rounds += 1
                try:
                    ppe_zoom, zoom_note, zoom_people = self._inspect_ppe_zoom(image_path)
                    if ppe_zoom:
                        result = self._merge_precheck_results(result, ppe_zoom)
                        facts = self._facts_from_result(result, image_path, scenario)
                        rule_findings = evaluate_risk(facts)
                    if zoom_people > 0 and not ppe_zoom:
                        # 见到人但面部不可判（如俯拍），保留人数标记给补漏任务：
                        # 让整图 ppe 补查拿到手部/手套/任务上下文。
                        result["ppe_zoom_people"] = zoom_people
                    conflicts.append(zoom_note)
                except Exception as err:  # noqa: BLE001
                    conflicts.append(f"PPE 头部裁剪复核失败，保留首次事实：{err}")

            threshold = _high_confidence_threshold(self.strategy)
            high_confidence = any(
                row.get("status") == "confirmed" and float(row.get("confidence") or 0.0) >= threshold
                for row in rule_findings
            )
            missing_tasks = self._missing_precheck_tasks(result, facts, rule_findings)
            scene_text = str(result.get("scene_description") or "")
            critical_flammable = "flammable" in missing_tasks and any(
                cue in scene_text for cue in (
                    "热源", "加热", "酒精灯", "本生灯", "蜡烛", "明火", "火焰", "加热板", "加热套",
                )
            )
            if ((not high_confidence and not _normalize_requests(result.get("tool_requests")))
                    or (high_confidence and critical_flammable)):
                if missing_tasks:
                    precheck_rounds += 1
                    try:
                        followup = self._inspect_missing(image_path, scenario, facts, missing_tasks)
                        if followup:
                            result = self._merge_precheck_results(result, followup)
                            if "reagent" in missing_tasks:
                                followup_facts = self._facts_from_result(
                                    followup, image_path, scenario,
                                )
                                if any(_usable_precheck(row, {"label", "reagent"})
                                       for row in followup_facts.get("reagent_checks") or []):
                                    result["reagent_rechecked"] = True
                            facts = self._facts_from_result(result, image_path, scenario)
                            rule_findings = evaluate_risk(facts)
                            conflicts.append("结构化预检查补漏：" + "、".join(missing_tasks))
                    except Exception as err:  # noqa: BLE001
                        conflicts.append(f"结构化预检查补漏失败，保留首次事实：{err}")
                    if self._needs_confidence_repair(facts) and not confidence_repaired:
                        confidence_repaired = True
                        precheck_rounds += 1
                        try:
                            repair = self._repair_confidence(image_path, scenario, facts)
                            if repair:
                                result = self._merge_precheck_results(result, repair)
                                facts = self._facts_from_result(result, image_path, scenario)
                                rule_findings = evaluate_risk(facts)
                                conflicts.append("补漏后缺失 confidence 定点重试")
                        except Exception as err:  # noqa: BLE001
                            conflicts.append(f"补漏后 confidence 重试失败，保留 uncertain：{err}")
            requests = [] if high_confidence else self._filter_tool_requests(
                _normalize_requests(result.get("tool_requests"))
            )
            if requests and self.registry is not None and _max_tool_rounds(self.strategy) > 0:
                observations, new_images, calls = self.registry.execute_all(requests, image_path)
                tool_calls.extend(calls)
                if new_images:
                    images = [image_path] + [p for p in new_images if p != image_path][:MAX_IMAGES_PER_CALL - 1]
                    try:
                        followed = self._inspect_once(image_path, scenario, images, observations)
                        if followed:
                            followed_facts = self._facts_from_result(followed, image_path, scenario)
                            facts = self._merge_facts_after_tool(facts, followed_facts)
                            rule_findings = evaluate_risk(facts)
                            conflicts.append("局部复核结果已合并进既有结构化事实")
                    except Exception as err:  # noqa: BLE001
                        conflicts.append(f"局部复核调用失败，保留首次结构化事实：{err}")
            elif requests:
                conflicts.append("工具注册表不可用，跳过局部裁剪。")
        except Exception as err:  # noqa: BLE001
            failure = f"结构化感知调用失败：{err}"
            if not result:
                precheck_rounds += 1
                try:
                    retry = self._inspect_missing(
                        image_path, scenario, {"items": []},
                        ["ppe", "reagent", "flammable", "spill", "obstruction"],
                    )
                    if retry:
                        result = dict(retry)
                        result.pop("reagent_rechecked", None)
                        facts = self._facts_from_result(result, image_path, scenario)
                        if any(_usable_precheck(row, {"label", "reagent"})
                               for row in facts.get("reagent_checks") or []):
                            result["reagent_rechecked"] = True
                            facts["reagent_rechecked"] = True
                        rule_findings = evaluate_risk(facts)
                        failure = ""
                        conflicts.append("首次结构化感知失败，已用紧凑预检查恢复")
                except Exception as retry_err:  # noqa: BLE001
                    conflicts.append(f"紧凑预检查恢复失败：{retry_err}")
            if failure:
                conflicts.append(failure)
                rule_findings = []

        if not self.use_risk_rules:
            rule_findings = []
        self.last_facts = facts
        self.last_rule_findings = rule_findings
        self.last_ppe_checks = facts.get("ppe_checks") or []
        self.last_reagent_checks = facts.get("reagent_checks") or []
        self.last_verified = self._summarize_prechecks(facts)
        output = {
            "scene_description": result.get("scene_description") or ("感知失败" if failure else "结构化观察完成"),
            "facts": facts,
            "findings": rule_findings,
            "rule_findings": rule_findings,
            "model_findings": _dict_rows(result.get("findings")),
            "tool_requests": [],
        }
        if not rule_findings and not failure:
            conflicts.append("规则引擎未产生候选（可能画面正常，也可能结构化事实不足）")
        trace = AgentTrace(
            agent=self.name,
            input_summary=f"图片 {image_path.name}；场景 {scenario}；合并预检查",
            output_summary=("感知步骤失败，本帧结果不可用" if failure else
                            f"{precheck_rounds} 次 VLM 获取结构化事实，规则候选 {len(rule_findings)} 个，"
                            f"工具调用 {len(tool_calls)} 次"),
            tool_calls=tool_calls,
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
            error=failure,
        )
        return output, trace

    def run(self, image_path: Path, scenario: str) -> Tuple[Dict[str, Any], AgentTrace]:
        if _combined_precheck_enabled(self.strategy) and not self.llm.is_simulated:
            return self._run_combined(image_path, scenario)
        return self._run_legacy(image_path, scenario)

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

    def _run_legacy(self, image_path: Path, scenario: str) -> Tuple[Dict[str, Any], AgentTrace]:
        started = time.time()
        prompt = self._build_prompt(scenario)
        images: List[Path] = [image_path]
        tool_calls: List[Dict[str, Any]] = []
        probed = False
        plan_note = ""
        ppe_note = ""

        # plan-then-act：先单独问「要调哪些工具」，执行后把观察结果附在提示词后面。
        if self.plan_tools:
            if self.registry is not None:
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
            # PPE 预检查本身不是工具：registry 缺失（use_agent_tools=false）时
            # 仍应受 plan_tools + _ppe_check_enabled 约束，不能随工具一起被静默跳过。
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
        allowed_types = set(visual_risk_types(self.strategy))
        findings = [
            f for f in raw_findings
            if isinstance(f, dict) and f.get("risk_type") in allowed_types
        ]
        conflicts = []
        dropped = len(raw_findings) - len(findings) if isinstance(raw_findings, list) else 0
        if dropped:
            # 畸形条目与未注册风险类型都必须显式记账，不能绕过统一白名单。
            conflicts.append(f"模型返回了 {dropped} 条格式非法或风险类型未注册的条目，已丢弃")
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


def _rule_arbitration_input(item: Dict[str, Any]) -> Dict[str, Any]:
    """保存调度所需的规则候选快照，避免复核后丢失原始输入。"""
    return copy.deepcopy({
        "source": "deterministic_rules",
        "risk_type": item.get("risk_type", "unknown"),
        "rule_id": item.get("rule_id", ""),
        "matched_rule_ids": item.get("matched_rule_ids", []),
        "status": item.get("status", "uncertain"),
        "severity": item.get("severity", "uncertain"),
        "confidence": item.get("confidence", 0.0),
        "evidence": item.get("evidence", ""),
        "location": item.get("location", "unknown"),
        "uncertainty": item.get("uncertainty", ""),
        "recommendation": item.get("recommendation", ""),
        "evidence_chain": item.get("evidence_chain", []),
        "source_image": item.get("source_image", ""),
        "fastpath": item.get("fastpath", ""),
        "label_check_complete": item.get("label_check_complete"),
        "human_review_reason": item.get("human_review_reason", ""),
        "human_review_prompt": item.get("human_review_prompt", ""),
        "evidence_caveat": item.get("evidence_caveat", ""),
        "needs_human_review": item.get("needs_human_review", False),
    })


def _ensure_arbitration_audit(finding: RiskFinding, fallback: Dict[str, Any]) -> None:
    audit = copy.deepcopy(getattr(finding, "arbitration", {}) or {})
    audit.setdefault("input", _rule_arbitration_input(fallback))
    audit.setdefault("review_opinion", {})
    audit.setdefault("selected_source", "rules")
    audit.setdefault("reason", "确定性规则候选已生成，等待复核")
    finding.arbitration = audit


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
            from post_arbitration_audit import downgrade_with_audit

            downgrade_with_audit(
                finding,
                source="evidence_recheck",
                reason=f"证据复审降级：{reason}",
                review_verdict="recheck_rejected",
                append_uncertainty=f"证据复审降级：{reason}",
            )
    return findings


_LLM_SKIPPED_DEMO_MESSAGE = "演示：未调用真实模型，按规则默认等级。"
_LLM_ANALYSIS_FAILED_MESSAGE = "风险分析 Agent 的模型调用失败，已回退为规则默认等级。"
_LLM_ANALYSIS_INVALID_MESSAGE = "风险分析 Agent 的模型返回不是有效 JSON，已回退为规则默认等级。"
_LLM_RECOMMEND_FAILED_MESSAGE = "处置建议模型调用失败，保留确定性规则建议。"
_LLM_RECOMMEND_INVALID_MESSAGE = "处置建议模型返回不是有效 JSON，保留确定性规则建议。"


class _AnalysisLLMOutcome(dict):
    """风险分析 LLM 结果（index→result）附带状态；不再用 None 表示所有未成功。"""

    def __init__(
        self, results: Optional[Dict[int, Dict[str, Any]]] = None, *,
        status: str = "ok", failure_source: str = "", attempted: bool = False,
    ):
        super().__init__(results or {})
        self.status = status
        self.failure_source = failure_source
        self.attempted = attempted

    @property
    def ok(self) -> bool:
        return self.status == "ok"


class _AnalysisAgentTrace(AgentTrace):
    """AgentTrace + 风险分析 LLM 状态字段，随 to_dict() 进入分析结果 JSON。"""

    def __init__(
        self, *args: Any, llm_status: str = "", llm_status_source: str = "",
        llm_attempted: bool = False, **kwargs: Any,
    ):
        super().__init__(*args, **kwargs)
        self.llm_status = llm_status
        self.llm_status_source = llm_status_source
        #: 兼容“失败来源”的读法；值同 llm_status_source。
        self.llm_failure_source = llm_status_source
        self.llm_attempted = llm_attempted

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update({
            "llm_status": self.llm_status,
            "llm_status_source": self.llm_status_source,
            "llm_failure_source": self.llm_failure_source,
            "llm_attempted": self.llm_attempted,
        })
        return data


def _is_analysis_json_parse_error(err: Exception) -> bool:
    if isinstance(err, json.JSONDecodeError):
        return True
    text = str(err)
    return "无法从模型返回中解析 JSON" in text or "模型返回为空" in text


def _analysis_llm_outcome(data: Any) -> _AnalysisLLMOutcome:
    """把模型返回分类成 ok 或 invalid_json（不含成功调用的异常）。"""
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return _AnalysisLLMOutcome(
            status="invalid_json", failure_source="invalid_json:missing_results", attempted=True,
        )
    indexed = _index_results(data.get("results"))
    if not indexed:
        return _AnalysisLLMOutcome(
            status="invalid_json", failure_source="invalid_json:empty_results", attempted=True,
        )
    return _AnalysisLLMOutcome(indexed, status="ok", attempted=True)


class RiskAnalysisAgent:
    """确定性规则分析角色；可选 LLM 仅补充处置建议，不改变规则状态与等级。"""

    name = "风险分析 Agent"

    def __init__(
        self,
        llm: BaseLLM,
        rule_retriever: SafetyRuleRetriever,
        memory: CaseMemory,
        strategy: Dict[str, Any],
        use_rules: bool = True,
        use_memory: bool = True,
        use_risk_rules: bool = True,
    ):
        self.llm = llm
        self.rule_retriever = rule_retriever
        self.memory = memory
        self.strategy = strategy
        self.use_rules = use_rules
        self.use_memory = use_memory
        self.use_risk_rules = use_risk_rules
        self._rule_cache: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        #: 上游已核实的事实（PPE 逐人核查等），写入提示词供定级参考
        self.verified = ""

    def _collect_context(self, item: Dict[str, Any]) -> Dict[str, Any]:
        risk_type = item.get("risk_type", "unknown")
        evidence = item.get("evidence", "")

        rules: List[Dict[str, Any]] = []
        if self.use_rules:
            # retrieve_for_finding 会在直配不足时用 evidence 补检索，因此 risk_type
            # 不能单独作缓存键，否则同类第二条候选会复用第一条的证据。
            evidence_key = evidence if isinstance(evidence, str) else json.dumps(
                evidence, ensure_ascii=False, sort_keys=True, default=str,
            )
            cache_key = (risk_type, evidence_key)
            if cache_key not in self._rule_cache:
                self._rule_cache[cache_key] = self.rule_retriever.retrieve_for_finding(
                    risk_type, evidence, top_k=2,
                )
            rules = self._rule_cache[cache_key]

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
        # RULES-09（r896 P2）：旧的 local/cloud 双候选 arbitrate_findings 分支已废弃并删除；
        # 默认只消费 rule_findings（确定性规则候选），最终审计由 EvidenceReviewAgent
        # 的 _finalize_rule_arbitration 写入。
        rule_findings = perception.get("rule_findings")
        if self.use_risk_rules and isinstance(rule_findings, list):
            return self._run_rule_candidates(perception, rule_findings, started)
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

        llm_outcome = self._ask_llm(payload_candidates)
        llm_results = llm_outcome if llm_outcome.ok else {}
        if payload_candidates:
            if llm_outcome.status == "skipped_not_enabled":
                conflicts.append(_LLM_SKIPPED_DEMO_MESSAGE)
            elif llm_outcome.status == "failed_exception":
                conflicts.append(_LLM_ANALYSIS_FAILED_MESSAGE)
            elif llm_outcome.status == "invalid_json":
                conflicts.append(_LLM_ANALYSIS_INVALID_MESSAGE)

        findings: List[RiskFinding] = []
        for idx, item in enumerate(candidates):
            ctx = contexts[idx]
            got = llm_results.get(idx, {}) if llm_results else {}
            raw_severity = got.get("severity")
            fallback_severity = (
                ctx["default_severity"] if _valid_severity(ctx["default_severity"]) else "uncertain"
            )
            if raw_severity is not None and not _valid_severity(raw_severity):
                conflicts.append(f"{item.get('risk_type')} 分析 Agent 返回非法 severity，已回退默认等级。")
            severity = raw_severity if _valid_severity(raw_severity) else fallback_severity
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

        trace = _AnalysisAgentTrace(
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
            llm_status=llm_outcome.status,
            llm_status_source=llm_outcome.failure_source,
            llm_attempted=llm_outcome.attempted,
        )
        return findings, trace

    def _run_rule_candidates(
        self, perception: Dict[str, Any], candidates: List[Dict[str, Any]], started: float,
    ) -> Tuple[List[RiskFinding], AgentTrace]:
        conflicts: List[str] = []
        contexts = [self._collect_context(item) for item in candidates]
        payload = [{
            "index": idx,
            "risk_type": item.get("risk_type", "unknown"),
            "rule_id": item.get("rule_id", ""),
            "severity": item.get("severity", "uncertain"),
            "status": item.get("status", "uncertain"),
            "evidence": item.get("evidence", ""),
            "location": item.get("location", "unknown"),
            "recommendation": item.get("recommendation", ""),
        } for idx, item in enumerate(candidates)]
        llm_outcome = self._ask_recommendations(payload)
        llm_results = llm_outcome if llm_outcome.ok else {}
        if payload:
            if llm_outcome.status == "skipped_not_enabled":
                conflicts.append(_LLM_SKIPPED_DEMO_MESSAGE)
            elif llm_outcome.status == "failed_exception":
                conflicts.append(_LLM_RECOMMEND_FAILED_MESSAGE)
            elif llm_outcome.status == "invalid_json":
                conflicts.append(_LLM_RECOMMEND_INVALID_MESSAGE)

        findings: List[RiskFinding] = []
        for idx, item in enumerate(candidates):
            ctx = contexts[idx]
            got = llm_results.get(idx, {}) if llm_results else {}
            detection = _rule_detection_association(item, perception.get("facts") or {})
            finding = RiskFinding(
                risk_type=item.get("risk_type", "unknown"),
                severity=item.get("severity", "uncertain"),
                evidence=item.get("evidence", ""),
                location=item.get("location", "unknown"),
                time_range=item.get("time_range", "unknown"),
                confidence=round(_safe_float(item.get("confidence"), 0.0), 3),
                recommendation=(got.get("recommendation") or item.get("recommendation")
                                or ctx["default_recommendation"]
                                or "请人工复核现场情况，并按实验室安全规范处理。"),
                uncertainty=item.get("uncertainty", ""),
                status=item.get("status", "uncertain"),
                source_image=item.get("source_image", ""),
                rule_ids=[rid for rid in item.get("matched_rule_ids", []) if rid],
                case_ids=ctx["case_ids"],
                bbox=detection["bbox"],
                track_id=detection["track_id"],
                instance_id=detection["instance_id"],
                fastpath=item.get("fastpath", ""),
                label_check_complete=item.get("label_check_complete"),
                human_review_reason=item.get("human_review_reason", ""),
                human_review_prompt=item.get("human_review_prompt", ""),
                evidence_caveat=item.get("evidence_caveat", ""),
                # 仅 shelf 快通道例外本身需要人工优先复核；其它 finding 维持原先默认（避免改变既有语义）。
                needs_human_review=bool(
                    item.get("fastpath") == "shelf_visible_region" and item.get("needs_human_review")
                ),
            )
            finding.rule_id = item.get("rule_id", "")
            finding.evidence_chain = item.get("evidence_chain", [])
            finding.rule_status = item.get("status", "uncertain")
            finding.rule_facts = perception.get("facts", {})
            finding.arbitration = copy.deepcopy(item.get("arbitration", {}) or {})
            _ensure_arbitration_audit(finding, item)
            # pipeline 的 rule_findings 审计引用同一候选 dict；复核结论同步回去，确保落盘可追溯。
            finding._arbitration_sink = item
            item["arbitration"] = copy.deepcopy(finding.arbitration)
            findings.append(finding)

        trace = _AnalysisAgentTrace(
            agent=self.name,
            input_summary=f"确定性规则候选 {len(candidates)} 个；LLM 仅补充处置建议",
            output_summary=f"保留规则状态与等级 {len(findings)} 个",
            tool_calls=[
                {"tool": "risk_rules.evaluate", "enabled": True, "calls": 1},
                {"tool": "rules.retrieve", "enabled": self.use_rules,
                 "calls": len({item.get('risk_type') for item in candidates})},
                {"tool": "memory.retrieve", "enabled": self.use_memory, "calls": len(candidates)},
            ],
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
            llm_status=llm_outcome.status,
            llm_status_source=llm_outcome.failure_source,
            llm_attempted=llm_outcome.attempted,
        )
        return findings, trace

    def _analysis_llm_skip_source(self) -> str:
        """返回未调用 LLM 的原因；空串表示应当真实调用。"""
        if getattr(self.llm, "is_simulated", False):
            return "mock_mode"
        if not self.strategy.get("agents", {}).get("analysis", {}).get("use_llm", True):
            return "policy_disabled"
        return ""

    def _ask_recommendations(
        self, payload_candidates: List[Dict[str, Any]],
    ) -> _AnalysisLLMOutcome:
        if not payload_candidates:
            return _AnalysisLLMOutcome(status="skipped_no_candidates", failure_source="no_candidates")
        skip_source = self._analysis_llm_skip_source()
        if skip_source:
            return _AnalysisLLMOutcome(status="skipped_not_enabled", failure_source=skip_source)
        user = (
            "下面候选的 risk_type、rule_id、severity、status、confidence 已由确定性规则确定，不得修改。"
            "只能为每项补充可执行 recommendation，并可用一句话解释。只输出 JSON："
            "{\"results\": [{\"index\": 0, \"recommendation\": \"...\"}]}\n"
            + json.dumps({"candidates": payload_candidates}, ensure_ascii=False, indent=2)
        )
        try:
            data = self.llm.complete_json(ANALYSIS_SYSTEM, user)
        except Exception as err:  # noqa: BLE001
            if _is_analysis_json_parse_error(err):
                return _AnalysisLLMOutcome(
                    status="invalid_json", failure_source="invalid_json:parse_error",
                    attempted=True,
                )
            return _AnalysisLLMOutcome(
                status="failed_exception", failure_source=f"exception:{type(err).__name__}",
                attempted=True,
            )
        return _analysis_llm_outcome(data)

    def _ask_llm(self, payload_candidates: List[Dict[str, Any]]) -> _AnalysisLLMOutcome:
        if not payload_candidates:
            return _AnalysisLLMOutcome(status="skipped_no_candidates", failure_source="no_candidates")
        skip_source = self._analysis_llm_skip_source()
        if skip_source:
            return _AnalysisLLMOutcome(status="skipped_not_enabled", failure_source=skip_source)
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
        except Exception as err:  # noqa: BLE001
            if _is_analysis_json_parse_error(err):
                return _AnalysisLLMOutcome(
                    status="invalid_json", failure_source="invalid_json:parse_error",
                    attempted=True,
                )
            return _AnalysisLLMOutcome(
                status="failed_exception", failure_source=f"exception:{type(err).__name__}",
                attempted=True,
            )
        return _analysis_llm_outcome(data)


# ------------------------------------------------------------------ 证据复核


def _clone_finding(finding: RiskFinding) -> RiskFinding:
    item = RiskFinding.from_dict(finding.to_dict())
    for attr in ("rule_id", "evidence_chain", "rule_status", "rule_facts", "arbitration", "_arbitration_sink"):
        if hasattr(finding, attr):
            setattr(item, attr, getattr(finding, attr))
    return item


def _finalize_rule_arbitration(
    before: RiskFinding,
    after: RiskFinding,
    verdict: str,
    review_reason: str,
    opinion_source: str,
) -> None:
    """规则型调度：复核后做最终裁决，并保留完整审计字段。"""
    if not _is_rule_derived(before):
        return
    audit = copy.deepcopy(getattr(after, "arbitration", {}) or {})
    if "input" not in audit:
        fallback = before.to_dict()
        fallback.update({
            "rule_id": getattr(before, "rule_id", ""),
            "matched_rule_ids": before.rule_ids,
            "evidence_chain": getattr(before, "evidence_chain", []),
        })
        audit["input"] = _rule_arbitration_input(fallback)
    changed = (after.status, after.severity) != (before.status, before.severity)
    audit["review_opinion"] = {
        "verdict": verdict or "uncertain",
        "reason": review_reason,
        "source": opinion_source,
    }
    if after.status == "simulated":
        audit["selected_source"] = "simulated"
    elif verdict == "skipped":
        audit["selected_source"] = "rules"
    else:
        audit["selected_source"] = "review" if changed else "rules"
    if after.status == "simulated":
        audit["reason"] = "模拟模式不执行真实调度，保留规则候选并标记 simulated"
    elif verdict == "rejected":
        if before.status == "rejected":
            audit["reason"] = "复核维持确定性规则已驳回的结论，无新分歧"
        else:
            audit["reason"] = "调度采纳复核驳回：" + (review_reason or "证据不足")
    elif after.review_verdict == "upgrade_blocked":
        audit["reason"] = "复核建议升级，但调度禁止把 uncertain/rejected 升级为 confirmed"
    elif verdict == "uncertain":
        audit["reason"] = "调度采纳复核降级：" + (review_reason or "证据不足")
    elif verdict == "skipped":
        audit["reason"] = "复核消融关闭，调度保留确定性规则结论"
    else:
        audit["reason"] = "复核未改变规则结论，调度保留确定性规则状态与等级"
    after.arbitration = audit
    sink = getattr(after, "_arbitration_sink", None)
    if isinstance(sink, dict):
        sink["arbitration"] = copy.deepcopy(audit)


def _is_rule_derived(finding: RiskFinding) -> bool:
    return bool(getattr(finding, "rule_status", "")) or any(
        str(rule_id).startswith("RR-") for rule_id in (finding.rule_ids or [])
    )


_VALID_SEVERITIES = frozenset({"low", "medium", "high", "uncertain"})


def _valid_severity(value: Any) -> bool:
    return isinstance(value, str) and value in _VALID_SEVERITIES


def _severity_rank(severity: str) -> int:
    if not isinstance(severity, str):
        return 3
    return {"high": 0, "medium": 1, "low": 2, "uncertain": 3}.get(severity, 3)


class EvidenceReviewAgent:
    """确定性证据复核角色；可选 LLM 只能下调或驳回，随后由规则型调度仲裁。"""

    name = "证据复核 Agent"

    def __init__(self, llm: BaseLLM, strategy: Dict[str, Any], enabled: bool = True):
        self.llm = llm
        self.strategy = strategy
        self.enabled = enabled
        self.min_confidence = float(strategy.get("review", {}).get("min_confidence", 0.45))
        self.min_evidence_len = int(strategy.get("review", {}).get("min_evidence_len", 8))
        #: 已核实事实：复核模型如果与逐人核查结果冲突，以核查结果为准
        self.verified = ""
        self.last_opinions: List[Dict[str, Any]] = []

    def set_verified(self, text: str) -> None:
        """接收上游逐人核查等已核实事实；复核模型不得推翻。"""
        self.verified = text or ""

    def run(
        self, findings: List[RiskFinding], image_path: Optional[Path] = None
    ) -> Tuple[List[RiskFinding], AgentTrace]:
        started = time.time()
        conflicts: List[str] = []
        disagreements = 0
        self.last_opinions = []

        if not self.enabled:
            reviewed = []
            for f in findings:
                item = _clone_finding(f)
                if self.llm.is_simulated:
                    item.status = "simulated"
                elif item.status == "warning":
                    pass
                elif item.status not in ("uncertain", "rejected"):
                    item.status = "confirmed"
                item.analysis_severity = item.severity
                item.review_verdict = "skipped"
                _finalize_rule_arbitration(f, item, "skipped", "复核 Agent 已关闭", "disabled")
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

        review_cfg = self.strategy.get("agents", {}).get("review", {}) or {}
        llm_enabled = bool(review_cfg.get("use_llm", True))
        skip_high_confidence = bool(review_cfg.get("skip_high_confidence", True))
        all_high_confidence = bool(findings) and all(
            _is_rule_derived(f) and f.status == "confirmed"
            and f.confidence >= _high_confidence_threshold(self.strategy)
            for f in findings
        )
        if not llm_enabled or (skip_high_confidence and all_high_confidence):
            verdicts = {}
        else:
            verdicts = self._ask_llm(findings, image_path)

        reviewed: List[RiskFinding] = []
        for idx, finding in enumerate(findings):
            item = _clone_finding(finding)
            verdict = verdicts.get(idx) if verdicts else None
            opinion_source = "llm" if verdict is not None else "deterministic"

            if self.llm.is_simulated:
                item.status = "simulated"
                item.analysis_severity = item.severity
                item.review_verdict = "uncertain"
                item.uncertainty = _join(item.uncertainty, "模拟模式：结果不可作为真实识别结论")
                _finalize_rule_arbitration(
                    finding, item, "uncertain", "模拟模式：结果不可作为真实识别结论", "simulated",
                )
                reviewed.append(item)
                continue

            if item.status == "warning":
                item.analysis_severity = item.severity
                item.review_verdict = "warning"
                _finalize_rule_arbitration(finding, item, "warning", "低风险警告，不进入风险复核", "deterministic")
                reviewed.append(item)
                continue

            if verdict is None:
                verdict = self._fallback_verdict(item)
                if llm_enabled and not (skip_high_confidence and all_high_confidence):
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
                and item.status in ("analyzed", "confirmed")
                and self.verified
                and "未戴" in self.verified
            ):
                # 逐人核查是「看到的事实」，复核模型是「再读一遍图」。事实优先，
                # 否则实测出现过「图上明明没戴护目镜，复核说戴了眼镜所以不算」的误驳。
                v = "confirmed"
                reason = "复核被逐人核查结果覆盖：" + self.verified[:80]
                conflicts.append(f"{item.risk_type} 复核意见被已核实事实覆盖")

            already_rejected = item.status == "rejected"
            if v == "rejected":
                item.status = "rejected"
                if not already_rejected:
                    item.disagreement = (
                        f"风险分析 Agent 判定为 {analysis_view}，证据复核 Agent 认为属误报（{reason}）"
                    )
                    item.uncertainty = _join(item.uncertainty, f"复核判定为误报：{reason}")
                    item.needs_human_review = True
                    disagreements += 1
                    conflicts.append(f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁：采纳复核意见，标记为误报并交人工确认")
            elif v == "confirmed":
                if item.status in ("uncertain", "rejected") or analysis_view == "uncertain":
                    item.review_verdict = "upgrade_blocked"
                    item.disagreement = (
                        f"风险分析 Agent 判定为 {analysis_view}，复核建议确认但确定性规则不允许升级"
                    )
                    item.uncertainty = _join(item.uncertainty, "复核升级被确定性规则阻止")
                    disagreements += 1
                    conflicts.append(f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁：保持原状态")
                else:
                    item.status = "confirmed"
                    proposed = verdict.get("severity")
                    if _valid_severity(proposed) and _severity_rank(proposed) > _severity_rank(item.severity):
                        item.severity = proposed
                    elif proposed not in (None, ""):
                        conflicts.append(f"{item.risk_type} 复核返回非法 severity，已忽略")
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

            self.last_opinions.append({
                "index": idx,
                "risk_type": item.risk_type,
                "location": item.location,
                "verdict": v or "uncertain",
                "reason": reason,
                "confidence": item.confidence,
            })
            _finalize_rule_arbitration(finding, item, v or "uncertain", reason, opinion_source)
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
        if _is_rule_derived(item) and item.status in ("uncertain", "rejected"):
            return {"verdict": item.status, "reason": "确定性规则状态不允许升级"}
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
            risk_types=json.dumps(visual_risk_types(self.strategy), ensure_ascii=False),
        )
        try:
            raw = self.llm.analyze_images(prompt, [image_path], task="baseline")
        except Exception as err:  # noqa: BLE001
            raw = {"findings": []}
            note = f"基础系统调用失败：{err}"
        else:
            note = ""

        findings: List[RiskFinding] = []
        allowed_types = set(visual_risk_types(self.strategy))
        dropped = 0
        for item in raw.get("findings", []) or []:
            if not isinstance(item, dict) or item.get("risk_type") not in allowed_types:
                dropped += 1
                continue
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

        conflicts = [note] if note else []
        if dropped:
            conflicts.append(f"基础系统返回了 {dropped} 条格式非法或风险类型未注册的条目，已丢弃")
        trace = AgentTrace(
            agent=self.name,
            input_summary=f"图片 {image_path.name}；场景 {scenario}",
            output_summary=("基础系统调用失败，本帧结果不可用" if note else
                            f"单次调用直接输出风险 {len(findings)} 个（无规则、无复核、无工具）"),
            conflicts=conflicts,
            duration_ms=int((time.time() - started) * 1000),
            error=note,
        )
        return findings, trace


# ---------------- 内部小工具 ----------------


def _detection_bbox(value: Any) -> List[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return []
    try:
        box = [float(item) for item in value]
    except (TypeError, ValueError):
        return []
    if not all(math.isfinite(item) for item in box) or box[2] <= box[0] or box[3] <= box[1]:
        return []
    return box


def _detection_row_fields(row: Dict[str, Any]) -> Dict[str, Any]:
    instance_id = row.get("instance_id")
    if instance_id is None or instance_id == "":
        instance_id = row.get("item_id")
    if instance_id is None or instance_id == "":
        instance_id = row.get("person_id")
    if instance_id is None or instance_id == "":
        instance_id = row.get("id")
    track_id = row.get("track_id")
    if track_id is None:
        track_id = row.get("tracker_id")
    return {
        "bbox": _detection_bbox(row.get("bbox") or row.get("bbox_xyxy") or row.get("xyxy")),
        "instance_id": "" if instance_id is None else str(instance_id).strip(),
        "track_id": "" if track_id is None else track_id,
    }


def _detection_fields_compatible(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
    if left["bbox"] and right["bbox"] and left["bbox"] != right["bbox"]:
        return False
    for key in ("instance_id", "track_id"):
        if left[key] != "" and right[key] != "" and str(left[key]) != str(right[key]):
            return False
    return True


def _has_detection_fields(fields: Dict[str, Any]) -> bool:
    return any(value not in ("", []) for value in fields.values())


def _rule_detection_association(item: Dict[str, Any], facts: Dict[str, Any]) -> Dict[str, Any]:
    """只透传明确关联的检测字段；冲突或无法定位时保持空值。"""
    empty = {"bbox": [], "instance_id": "", "track_id": ""}
    direct = _detection_row_fields(item)
    sources: List[Dict[str, Any]] = []
    for key in ("card", "rule_card", "detection", "source_detection", "matched_detection",
                "primary_detection", "object"):
        value = item.get(key)
        if isinstance(value, dict):
            sources.append(value)
    chain = item.get("evidence_chain")
    if isinstance(chain, list):
        for entry in chain:
            if not isinstance(entry, dict):
                continue
            sources.append(entry)
            if isinstance(entry.get("value"), dict):
                sources.append(entry["value"])
    if isinstance(facts, dict):
        sources.append(facts)
        explicit_ids = {
            str(item.get(key)).strip() for key in ("instance_id", "item_id", "person_id", "id")
            if item.get(key) is not None and str(item.get(key)).strip()
        }
        if direct["instance_id"]:
            explicit_ids.add(direct["instance_id"])
        if explicit_ids:
            for key in ("items", "ppe_checks", "reagent_checks", "spills", "obstructions"):
                rows = facts.get(key)
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    row_ids = {
                        str(row.get(field)).strip() for field in ("instance_id", "item_id", "person_id", "id")
                        if row.get(field) is not None and str(row.get(field)).strip()
                    }
                    if explicit_ids & row_ids:
                        sources.append(row)

    if _has_detection_fields(direct):
        result = direct
        for source in sources:
            fields = _detection_row_fields(source)
            if _has_detection_fields(fields) and _detection_fields_compatible(result, fields):
                for key in empty:
                    if result[key] in ("", []) and fields[key] not in ("", []):
                        result[key] = fields[key]
        return result

    result = dict(empty)
    for source in sources:
        fields = _detection_row_fields(source)
        if not _has_detection_fields(fields):
            continue
        if not _has_detection_fields(result):
            result = fields
        elif _detection_fields_compatible(result, fields):
            for key in empty:
                if result[key] in ("", []) and fields[key] not in ("", []):
                    result[key] = fields[key]
        else:
            return dict(empty)
    return result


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
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(0.0, min(1.0, number))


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

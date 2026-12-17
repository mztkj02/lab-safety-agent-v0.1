"""Focused DeepSeek second opinion for ambiguous lab-risk findings."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from models import RiskFinding

PROMPTS = {
    "ppe_missing": "检查图中做实验的人是否戴手套、护目镜、实验服，并判断此人是否正在明确操作化学品/实验器皿。护目镜必须覆盖眼睛；推到额头、挂在脖子上、拿在手里都不算。只输出 JSON：{\"people\":[{\"gloves\":true/false/null,\"goggles\":true/false/null,\"coat\":true/false/null,\"chemical_handling\":true/false/null,\"goggles_position\":\"on_eyes|on_forehead|around_neck|in_hand|absent|unknown\",\"evidence\":\"\"}]}。",
    "flammable_near_heat": "检查图中热源（加热板、加热套、本生灯、酒精灯等）周围是否有纸巾、纸盒、纸张、塑料瓶、塑料量筒、洗瓶等可燃物。只输出 JSON：{\"has_heat_source\":true/false,\"has_combustible_near_heat\":true/false,\"items\":[],\"evidence\":\"\"}。",
    "food_or_drink": "检查实验台或实验区内是否有食物、饮料、水杯、餐盒等。只输出 JSON：{\"has_food_or_drink\":true/false,\"items\":[],\"evidence\":\"\"}。",
    "reagent_management": "只检查明确装有化学试剂的容器标签是否缺失、脱落或无法辨认；不要检查空玻璃器皿、试管、烧杯、容量瓶、样本瓶、显微镜载玻片、食品/药品包装，也不要把只有品牌/容量标签的空瓶当试剂。只输出 JSON：{\"has_label_issue\":true/false,\"containers\":[{\"is_chemical_reagent\":true/false,\"label_status\":\"missing|illegible|present|unknown\",\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "spill_or_obstruction": "检查图中通道、过道、门口是否有纸箱、塑料筐、推车等障碍物阻塞，或地面是否有明显液体洒漏。只输出 JSON：{\"has_spill_or_obstruction\":true/false,\"kind\":\"spill|obstruction|none\",\"evidence\":\"\"}。",
    "packaging_damage": "只检查食品、药品、试剂或医疗用品的包装是否破损，并导致无菌屏障破坏或内容物暴露。破碎玻璃器皿、破裂容器、鼓胀容器、普通纸盒/塑料袋不算。只输出 JSON：{\"has_packaging_damage\":true/false,\"items\":[{\"is_packaging\":true/false,\"sterile_barrier_damaged\":true/false,\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "container_bulging": "检查图中罐头、瓶罐或其他容器是否鼓胀、歪斜或严重变形；不要因为标签卷曲或包装皱褶判断。只输出 JSON：{\"has_container_bulging\":true/false,\"items\":[],\"evidence\":\"\"}。",
}


def enabled() -> bool:
    return (os.getenv("SAFETY_FOCUSED_DS_REVIEW") or "").strip().lower() in {"1", "true", "on", "yes", "triggered", "all"}


def _api_key() -> str:
    key = os.getenv("SAFETY_FOCUSED_DS_API_KEY") or os.getenv("COMMANDCODE_API_KEY")
    if key:
        return key
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
            return str(winreg.QueryValueEx(handle, "COMMANDCODE_API_KEY")[0])
    except Exception:  # noqa: BLE001
        return ""


def _trigger_types(findings: List[RiskFinding], lab_items: List[Dict[str, Any]], image_path: Optional[Path] = None) -> set[str]:
    uncertain = {row.risk_type for row in findings if row.status == "uncertain"}
    confirmed = {row.risk_type for row in findings if row.status == "confirmed"}
    text = " ".join(str(row.get("name") or "") for row in lab_items).casefold()
    triggers = set(uncertain)
    if "显微镜" in text or "microscope" in text:
        triggers.add("ppe_missing")
    if any(cue in text for cue in ("加热", "heat", "hot_plate", "heating", "蜡烛", "燃烧", "明火", "火焰", "酒精灯", "本生灯")):
        triggers.add("flammable_near_heat")
    if image_path is not None:
        try:
            from PIL import Image
            from ppe_zoom import _default_weights, _person_boxes

            if _person_boxes(Image.open(image_path).convert("RGB"), _default_weights()):
                triggers.add("ppe_missing")
        except Exception:  # noqa: BLE001
            pass
    if confirmed:
        triggers.add("food_or_drink")
    return triggers & set(PROMPTS)


def _hit(risk_type: str, answer: Dict[str, Any]) -> bool:
    if risk_type == "ppe_missing":
        for person in answer.get("people") or []:
            if not isinstance(person, dict):
                continue
            if any(person.get(key) is False for key in ("gloves", "goggles", "coat")):
                return True
            if person.get("goggles_position") in {"on_forehead", "around_neck", "in_hand", "absent"}:
                return True
        return False
    if risk_type == "flammable_near_heat":
        return answer.get("has_heat_source") is True and answer.get("has_combustible_near_heat") is True
    if risk_type == "food_or_drink":
        return answer.get("has_food_or_drink") is True
    if risk_type == "reagent_management":
        return any(
            row.get("is_chemical_reagent") is True
            and row.get("label_status") in {"missing", "illegible"}
            for row in (answer.get("containers") or []) if isinstance(row, dict)
        )
    if risk_type == "packaging_damage":
        return any(
            row.get("is_packaging") is True and row.get("sterile_barrier_damaged") is True
            for row in (answer.get("items") or []) if isinstance(row, dict)
        )
    if risk_type == "container_bulging":
        return answer.get("has_container_bulging") is True
    return answer.get("has_spill_or_obstruction") is True


def _ppe_status_severity(answer: Dict[str, Any]) -> tuple[str, str]:
    people = answer.get("people") or []
    if any(
        person.get("chemical_handling") is True
        and (person.get("goggles") is False or person.get("gloves") is False or person.get("coat") is False)
        for person in people
    ):
        return "confirmed", "high" if any(
            person.get("chemical_handling") is True and person.get("goggles") is False for person in people
        ) else "medium"
    return "warning", "low"


def review_image(image_path: Path, findings: List[RiskFinding], lab_items: List[Dict[str, Any]]) -> List[RiskFinding]:
    if not enabled():
        return []
    mode = (os.getenv("SAFETY_FOCUSED_DS_REVIEW") or "").strip().lower()
    triggered = _trigger_types(findings, lab_items, image_path)
    if mode == "all":
        excluded = {"reagent_management", "packaging_damage", "container_bulging"}
        if (os.getenv("SAFETY_FOCUSED_DS_INCLUDE_NEW") or "").strip().lower() in {"1", "true", "on", "yes"}:
            excluded -= {"packaging_damage", "container_bulging"}
        triggers = (set(PROMPTS) - excluded) | triggered
    else:
        triggers = triggered
    # Focused PPE 目前缺少 visible/部位可见性/confidence 的结构化门控，直接产出会绕过规则。
    # 现有 PPE 正例均由 RR-PPE-MISSING-001 命中；恢复前需先落结构化 ppe_check 再走规则。
    triggers.discard("ppe_missing")
    already = {row.risk_type for row in findings if row.status in {"confirmed", "warning"}}
    triggers -= already
    if not triggers:
        return []
    key = _api_key()
    if not key:
        return []
    from llm import OpenAICompatibleVisionLLM

    llm = OpenAICompatibleVisionLLM(
        api_key=key,
        base_url=os.getenv("SAFETY_FOCUSED_DS_BASE_URL") or "https://api.commandcode.ai/provider/v1",
        model=os.getenv("SAFETY_FOCUSED_DS_MODEL") or "deepseek/deepseek-v4.1-flash",
        timeout=180,
        max_retries=1,
        rate_limit_retries=2,
    )
    llm.image_format = "data_uri"
    llm.reasoning_effort = "off"
    additions = []
    for risk_type in sorted(triggers):
        try:
            answer = llm.analyze_images(PROMPTS[risk_type], [image_path], task=f"focused_{risk_type}")
        except Exception:  # noqa: BLE001
            continue
        try:
            hit = isinstance(answer, dict) and _hit(risk_type, answer)
        except (AttributeError, TypeError):
            hit = False
        if not hit:
            continue
        evidence = str(answer.get("evidence") or "")
        status, severity = "confirmed", "high" if risk_type in {"flammable_near_heat", "spill_or_obstruction", "container_bulging"} else "medium"
        if risk_type == "ppe_missing":
            evidence = "；".join(str(row.get("evidence") or "") for row in answer.get("people") or [] if row.get("evidence")) or evidence
            status, severity = _ppe_status_severity(answer)
        additions.append(RiskFinding(
            risk_type=risk_type,
            severity=severity,
            evidence=f"Focused DeepSeek 复核：{evidence}",
            location=image_path.name,
            confidence=0.85 if status == "confirmed" else 0.6,
            recommendation="按对应风险类型复核现场并处置。",
            status=status,
            source_image=image_path.name,
            rule_ids=[f"FOCUSED-DS-{risk_type.upper()}"],
            rule_id=f"FOCUSED-DS-{risk_type.upper()}",
            evidence_chain=[{"fact": "Focused DeepSeek 复核", "source": "commandcode", "value": answer}],
            review_verdict=status,
        ))
    return additions

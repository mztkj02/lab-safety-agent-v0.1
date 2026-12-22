"""Focused DeepSeek second opinion for ambiguous lab-risk findings."""
from __future__ import annotations

import copy
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from models import RiskFinding
from risk_rules import MAX_HEAT_DISTANCE_CM, MIN_FACT_CONFIDENCE

CALIBRATED_DISTANCE_CONFIDENCE = 0.85
MIN_REAGENT_LIQUID_CONFIDENCE = 0.8

REAGENT_PROMPT = "只检查明确装有化学试剂的容器：1)标签是否缺失、脱落或无法辨认；2)是否明显未分类混放、易燃/腐蚀性试剂放入不兼容柜体、或试剂堆积溢出。不要检查空玻璃器皿、试管、烧杯、容量瓶、样本瓶、显微镜载玻片、食品/药品包装，也不要把只有品牌/容量标签的空瓶当试剂。只输出 JSON：{\"has_label_issue\":true/false,\"has_storage_issue\":true/false,\"containers\":[{\"is_chemical_reagent\":true/false,\"label_status\":\"missing|illegible|present|unknown\",\"storage_issue\":true/false,\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。"

REAGENT_LIQUID_PROMPT = (
    "只检查实验区内明显装有液体的容器，以及明确装有化学试剂的容器。"
    "未标注液体容器候选必须同时满足：contains_liquid=true、in_lab_area=true、"
    "label_visible=false、is_food_or_drink=false、is_empty_glassware=false。"
    "contains_liquid=true 必须有可见液面、液体体积、颜色或透明度等证据，不能只凭瓶桶外形猜测；"
    "in_lab_area=true 仅限实验台、试剂柜、通风橱等实验操作或储存区域，休息区/办公室/室外填 false；"
    "label_visible=false 只在实际检查到的容器表面没有标签、字迹或 GHS 时填写，背面/遮挡/不可见填 unknown；"
    "有标签但字迹无法辨认时 label_visible=true、label_status=illegible。"
    "食品、饮料、水杯、餐盒以及空烧杯/空试管/空容量瓶等空玻璃器皿必须排除，"
    "只有品牌/容量标签的空瓶也不能当未标注液体容器。"
    "逐个输出容器，只输出 JSON：{\"has_label_issue\":true/false,\"has_storage_issue\":true/false,"
    "\"has_unlabeled_liquid_container\":true/false,\"containers\":[{\"name\":\"\","
    "\"container_type\":\"bottle|jug|bucket|canister|tube|glassware|other\",\"contains_liquid\":true/false/null,"
    "\"in_lab_area\":true/false/null,\"label_visible\":true/false/null,"
    "\"label_status\":\"missing|detached|illegible|present|unknown\","
    "\"is_chemical_reagent\":true/false/null,\"is_food_or_drink\":true/false/null,"
    "\"is_empty_glassware\":true/false/null,\"storage_issue\":true/false/null,"
    "\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。"
)

PROMPTS = {
    "ppe_missing": "检查图中做实验的人是否戴手套、护目镜、实验服，并判断此人是否正在明确操作化学品/实验器皿。护目镜必须覆盖眼睛；推到额头、挂在脖子上、拿在手里都不算。只输出 JSON：{\"people\":[{\"gloves\":true/false/null,\"goggles\":true/false/null,\"coat\":true/false/null,\"chemical_handling\":true/false/null,\"goggles_position\":\"on_eyes|on_forehead|around_neck|in_hand|absent|unknown\",\"evidence\":\"\"}]}。",
    "flammable_near_heat": "检查图中正在工作的热源（加热板、加热套、本生灯、酒精灯等）周围是否有纸巾、纸盒、纸张、塑料瓶、塑料量筒、洗瓶等可燃物。逐对报告候选关系：仅同一台面、无有效防火隔挡且可靠距离不超过 50 cm 或直接接触/紧贴的组合才合格；正在正常加热的反应容器本身不算。只输出 JSON：{\"has_heat_source\":true/false,\"has_combustible_near_heat\":true/false,\"pairs\":[{\"heat\":\"本生灯\",\"heat_active\":true/false/null,\"fuel\":\"纸巾\",\"is_combustible\":true/false/null,\"same_surface\":true/false/null,\"distance_cm\":10,\"distance_verified\":true/false,\"touching\":true/false,\"protective_barrier\":true/false/null,\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "food_or_drink": "只检查位于实验区、实验台或实验操作区内的食物、饮料、水杯、餐盒等；明确在休息区、办公室、室外等非实验区的不算，培养物、谷物/粉末样品等非食用实验样本也不算。逐项输出；仅实验区内的非实验样本才把 is_food_or_drink 置 true。只输出 JSON：{\"has_food_or_drink\":true/false,\"food_items\":[{\"name\":\"香蕉\",\"is_food_or_drink\":true/false/null,\"in_lab_area\":true/false/null,\"is_lab_sample\":true/false/null,\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "reagent_management": REAGENT_PROMPT,
    "spill_or_obstruction": "检查图中通道、过道、门口是否有纸箱、塑料筐、推车等障碍物阻塞，或地面是否有明显液体洒漏。只输出 JSON：{\"has_spill_or_obstruction\":true/false,\"kind\":\"spill|obstruction|none\",\"confidence\":0.0,\"evidence\":\"\"}。",
    "packaging_damage": "只检查食品、药品、试剂或医疗用品的包装是否破损，并导致无菌屏障破坏或内容物暴露。破碎玻璃器皿、破裂容器、鼓胀容器、普通纸盒/塑料袋不算。只输出 JSON：{\"has_packaging_damage\":true/false,\"items\":[{\"is_packaging\":true/false,\"sterile_barrier_damaged\":true/false,\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。",
    "container_bulging": "检查图中罐头、瓶罐或其他容器是否鼓胀、歪斜或严重变形；不要因为标签卷曲或包装皱褶判断。逐项输出，只有明确是容器且明确鼓胀才算；只输出 JSON：{\"has_container_bulging\":true/false,\"items\":[{\"is_container\":true/false,\"bulging\":true/false,\"confidence\":0.0,\"evidence\":\"\"}],\"evidence\":\"\"}。",
}

FLAMMABLE_STORAGE_PROMPT = "只检查图中加热设备（加热板、烘箱、干燥箱、加热套等）的门、表面或紧贴位置是否放有或粘贴纸张、滤纸、纸巾、纸盒、泡沫等可燃物。只看是否放置，不管设备是否点亮，也不判断距离。只输出 JSON：{\"heating_equipment\":true/false,\"combustible_on_equipment\":true/false,\"items\":[{\"item\":\"纸张\",\"is_combustible\":true/false,\"on_or_touching_equipment\":true/false,\"confidence\":0.0,\"evidence\":\"\"}]}。"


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
    text = " ".join(
        str(row.get(key) or "") for row in lab_items for key in ("name", "kind", "category")
    ).casefold()
    triggers = set(uncertain)
    if "显微镜" in text or "microscope" in text:
        triggers.add("ppe_missing")
    if any(cue in text for cue in ("加热", "heat", "hot_plate", "heating", "蜡烛", "燃烧", "明火", "火焰", "酒精灯", "本生灯")):
        triggers.add("flammable_near_heat")
    if any(cue in text for cue in (
        "试剂", "溶剂", "瓶", "桶", "容器", "罐", "液体",
        "reagent", "solvent", "bottle", "jug", "bucket", "container", "canister", "liquid",
    )):
        triggers.add("reagent_management")
    if image_path is not None:
        try:
            from PIL import Image
            from ppe_zoom import _default_weights, _person_boxes

            if _person_boxes(Image.open(image_path).convert("RGB"), _default_weights()):
                triggers.add("ppe_missing")
        except Exception:  # noqa: BLE001
            pass
    return triggers & set(PROMPTS)


def _reagent_liquid_hit(answer: Dict[str, Any]) -> bool:
    if answer.get("has_unlabeled_liquid_container") is False:
        return False
    for row in answer.get("containers") or []:
        if not isinstance(row, dict):
            continue
        # shortcut: fallback only covers storage containers; open glassware/tubes need a separate verified construct.
        if row.get("container_type") not in {"bottle", "jug", "bucket", "canister"}:
            continue
        confidence = row.get("confidence")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not confidence >= MIN_REAGENT_LIQUID_CONFIDENCE:
            continue
        if not str(row.get("evidence") or "").strip():
            continue
        if (
            row.get("contains_liquid") is True
            and row.get("in_lab_area") is True
            and row.get("label_visible") is False
            and row.get("label_status") in {"missing", "detached"}
            and row.get("is_food_or_drink") is False
            and row.get("is_empty_glassware") is False
        ):
            return True
    return False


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
        if answer.get("has_heat_source") is not True or answer.get("has_combustible_near_heat") is not True:
            return False
        for pair in answer.get("pairs") or []:
            if not isinstance(pair, dict):
                continue
            if pair.get("heat_active") is not True or pair.get("is_combustible") is not True:
                continue
            if pair.get("same_surface") is not True or pair.get("protective_barrier") is not False:
                continue
            confidence = pair.get("confidence")
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not confidence >= MIN_FACT_CONFIDENCE:
                continue
            distance = pair.get("distance_cm")
            if isinstance(distance, bool) or not isinstance(distance, (int, float)):
                distance = None
            if pair.get("touching") is True:
                if distance is None or 0 <= distance <= MAX_HEAT_DISTANCE_CM:
                    return True
                continue
            if distance is None:
                continue
            if pair.get("distance_verified") is not True and confidence < CALIBRATED_DISTANCE_CONFIDENCE:
                continue
            if 0 <= distance <= MAX_HEAT_DISTANCE_CM:
                return True
        return False
    if risk_type == "food_or_drink":
        if answer.get("has_food_or_drink") is not True:
            return False
        for row in answer.get("food_items") or []:
            if not isinstance(row, dict):
                continue
            confidence = row.get("confidence")
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not confidence >= MIN_FACT_CONFIDENCE:
                continue
            if (
                row.get("is_food_or_drink") is True
                and row.get("in_lab_area") is True
                and row.get("is_lab_sample") is False
            ):
                return True
        return False
    if risk_type == "reagent_management":
        explicit = any(
            row.get("is_chemical_reagent") is True
            and (row.get("label_status") in {"missing", "illegible"} or row.get("storage_issue") is True)
            and not isinstance(row.get("confidence"), bool)
            and isinstance(row.get("confidence"), (int, float))
            and row.get("confidence") >= MIN_FACT_CONFIDENCE
            and str(row.get("evidence") or "").strip()
            for row in (answer.get("containers") or []) if isinstance(row, dict)
        )
        return explicit or _reagent_liquid_hit(answer)
    if risk_type == "packaging_damage":
        return any(
            row.get("is_packaging") is True and row.get("sterile_barrier_damaged") is True
            and not isinstance(row.get("confidence"), bool)
            and isinstance(row.get("confidence"), (int, float))
            and row.get("confidence") >= MIN_FACT_CONFIDENCE
            and str(row.get("evidence") or "").strip()
            for row in (answer.get("items") or []) if isinstance(row, dict)
        )
    if risk_type == "container_bulging":
        if answer.get("has_container_bulging") is not True:
            return False
        return any(
            row.get("is_container") is True and row.get("bulging") is True
            and not isinstance(row.get("confidence"), bool)
            and isinstance(row.get("confidence"), (int, float))
            and row.get("confidence") >= MIN_FACT_CONFIDENCE
            and str(row.get("evidence") or "").strip()
            for row in (answer.get("items") or []) if isinstance(row, dict)
        )
    if answer.get("has_spill_or_obstruction") is not True:
        return False
    confidence = answer.get("confidence")
    return (
        not isinstance(confidence, bool)
        and isinstance(confidence, (int, float))
        and confidence >= MIN_FACT_CONFIDENCE
        and bool(str(answer.get("evidence") or "").strip())
    )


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


def _flammable_storage_hit(answer: Dict[str, Any]) -> bool:
    if answer.get("heating_equipment") is not True or answer.get("combustible_on_equipment") is not True:
        return False
    # R2-SRC-LAB-05：storage 回退也要置信度 + 逐项证据门，不能纯布尔就 0.85 命中。
    for row in (answer.get("items") or []):
        if not isinstance(row, dict):
            continue
        if row.get("is_combustible") is not True or row.get("on_or_touching_equipment") is not True:
            continue
        confidence = row.get("confidence")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            continue
        try:
            confidence = float(confidence)  # R8-B-01：10**400 这类大整数 float() 会 OverflowError
        except (OverflowError, ValueError):
            continue
        if not math.isfinite(confidence) or confidence < MIN_FACT_CONFIDENCE:
            continue  # R7-B-02：NaN/Inf 不能绕过置信度门
        if not str(row.get("evidence") or "").strip():
            continue
        return True
    return False


def review_image(image_path: Path, findings: List[RiskFinding], lab_items: List[Dict[str, Any]]) -> List[RiskFinding]:
    if not enabled():
        return []
    mode = (os.getenv("SAFETY_FOCUSED_DS_REVIEW") or "").strip().lower()
    triggered = _trigger_types(findings, lab_items, image_path)
    if mode == "all":
        excluded = {"reagent_management", "packaging_damage", "container_bulging"}
        if (os.getenv("SAFETY_FOCUSED_DS_INCLUDE_NEW") or "").strip().lower() in {"1", "true", "on", "yes"}:
            excluded -= {"reagent_management", "packaging_damage", "container_bulging"}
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
            if risk_type != "reagent_management":
                continue
            answer = {}
        try:
            hit = isinstance(answer, dict) and _hit(risk_type, answer)
        except (AttributeError, TypeError):
            hit = False
        if risk_type == "reagent_management" and not hit:
            try:
                liquid_answer = llm.analyze_images(
                    REAGENT_LIQUID_PROMPT, [image_path], task="focused_reagent_unlabeled_liquid",
                )
            except Exception:  # noqa: BLE001
                liquid_answer = {}
            if isinstance(liquid_answer, dict) and _reagent_liquid_hit(liquid_answer):
                answer, hit = liquid_answer, True
        if risk_type == "flammable_near_heat" and not hit:
            try:
                storage = llm.analyze_images(FLAMMABLE_STORAGE_PROMPT, [image_path], task="focused_flammable_storage")
            except Exception:  # noqa: BLE001
                storage = {}
            if isinstance(storage, dict) and _flammable_storage_hit(storage):
                evidence = next((str(row.get("evidence") or "") for row in storage.get("items") or [] if isinstance(row, dict) and row.get("evidence")), "加热设备表面或紧贴位置放有可燃物")
                answer = {"evidence": evidence, "storage": storage}
                hit = True
        if not hit:
            continue
        evidence = str(answer.get("evidence") or "")
        if risk_type == "reagent_management" and not evidence.strip():
            evidence = next((
                str(row.get("evidence") or "") for row in answer.get("containers") or []
                if isinstance(row, dict) and str(row.get("evidence") or "").strip()
            ), "")
        if not evidence.strip():
            continue
        candidate_status, candidate_severity = "confirmed", "high" if risk_type in {"flammable_near_heat", "spill_or_obstruction", "container_bulging"} else "medium"
        # R7-B-03：storage 回退的置信度由验证过的 item confidence 推导（之前固定 0.85）。
        candidate_confidence = 0.85
        _storage = answer.get("storage")
        if risk_type == "flammable_near_heat" and isinstance(_storage, dict):
            _confs = []
            for _row in _storage.get("items") or []:
                if not isinstance(_row, dict):
                    continue
                if _row.get("is_combustible") is not True or _row.get("on_or_touching_equipment") is not True:
                    continue
                if not str(_row.get("evidence") or "").strip():
                    continue  # R9-A-03：无证据的布尔行不能抬置信度
                _c = _row.get("confidence")
                if isinstance(_c, bool) or not isinstance(_c, (int, float)):
                    continue
                try:
                    _cf = float(_c)
                except (OverflowError, ValueError):
                    continue
                if math.isfinite(_cf) and _cf >= MIN_FACT_CONFIDENCE:
                    _confs.append(_cf)
            if _confs:
                candidate_confidence = max(0.0, min(1.0, max(_confs)))
        rule_id = f"FOCUSED-DS-{risk_type.upper()}"
        if risk_type == "reagent_management" and _reagent_liquid_hit(answer):
            rule_id = "FOCUSED-DS-REAGENT-UNLABELED-LIQUID"
        if risk_type == "ppe_missing":
            evidence = "；".join(str(row.get("evidence") or "") for row in answer.get("people") or [] if row.get("evidence")) or evidence
            candidate_status, candidate_severity = _ppe_status_severity(answer)
        chain = [{
            "fact": "Focused 第二意见复核",
            "source": "focused_review",
            "value": {
                "answer": answer,
                "provider": "commandcode" if "commandcode" in (getattr(llm, "base_url", "") or "") else "custom",
                "model": getattr(llm, "model", "") or "",
                "base_url": getattr(llm, "base_url", "") or "",
            },
        }]
        # focused 是未经风险规则/统一仲裁的第二意见：禁止直接写 confirmed。
        # 保留候选等级供人审，但最终状态只能 uncertain + 优先人工复核。
        audit = {
            "input": {
                "risk_type": risk_type, "rule_id": rule_id, "status": "candidate",
                "severity": candidate_severity, "confidence": candidate_confidence,
                "evidence": f"Focused DeepSeek 复核：{evidence}",
                "evidence_chain": copy.deepcopy(chain), "source_image": image_path.name,
            },
            "review_opinion": {
                "verdict": "uncertain",
                "reason": "focused_review 仅作第二意见，未经过风险规则与统一仲裁，不得直接 confirmed",
                "source": "focused_review",
            },
            "selected_source": "focused_second_opinion",
            "reason": "focused 第二意见命中，但未经规则/统一仲裁，降为 uncertain 并转人工复核",
            "independent_verified": False,
        }
        additions.append(RiskFinding(
            risk_type=risk_type,
            severity="uncertain",
            evidence=f"Focused DeepSeek 复核：{evidence}",
            location=image_path.name,
            confidence=candidate_confidence if candidate_status == "confirmed" else 0.6,
            recommendation="按对应风险类型复核现场并处置。",
            status="uncertain",
            source_image=image_path.name,
            rule_ids=[rule_id],
            rule_id=rule_id,
            rule_status="second_opinion",
            evidence_chain=chain,
            review_verdict="second_opinion",
            analysis_severity=candidate_severity,
            needs_human_review=True,
            uncertainty="focused_review 第二意见未经确定性规则与统一仲裁，仅作人工复核候选，不作为 confirmed 风险。",
            arbitration=audit,
        ))
    return additions

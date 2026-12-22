"""确定性风险规则引擎。

输入是已经结构化的画面事实，不接收图片、不调用模型，也不从文字证据反推事实。
每个规则只在关键事实齐全时返回 confirmed；关键事实缺失、矛盾或置信度不足时
返回 uncertain；有明确排除条件时返回 rejected。没有候选线索时不返回条目，
但“没有条目”不等于“场景安全”。

事实格式（所有 id 用于关系连接，距离单位为厘米）::

    facts = {
        "items": [
            {"id": "heat", "kind": "heat_source", "name": "酒精灯",
             "active": True, "confidence": 0.95, "location": "台面左侧"},
            {"id": "fuel", "kind": "reagent_container", "name": "乙醇",
             "hazard_class": "flammable", "identity_source": "ocr_label",
             "confidence": 0.95, "location": "台面右侧"},
        ],
        "relations": [
            {"left_id": "heat", "right_id": "fuel", "distance_cm": 30,
             "distance_verified": True, "same_surface": True,
             "protective_barrier": False, "confidence": 0.9},
        ],
        "ocr": [],                 # 可用 item_id 关联到 items，补充 label_text/name
        "inventory": [],           # 人工登记表，按 item_id、名称或别名关联
        "chemical_equalities": [], # left_id/right_id/equal/source/confidence
        "ppe_checks": [],          # 逐人专用预检查，未知必须为 null
        "ppe_precheck": {"people": []},  # 也接受当前 PerceptionAgent 的 people 结构
        "reagent_checks": [],      # 逐容器专用预检查，用 item_id 关联
        "spills": [],              # 液体滩或障碍物的结构化观测
        "zones": {},               # item id 或 location -> 区域类型
        "scene_zone": "wet_lab",
        "source_image": "frame.jpg",
    }

逐人 PPE 预检查必须给出 visible/相应身体部位可见性和 goggles/gloves/coat
的布尔值；只有 visible=true、部位可见、明确 false 且 confidence>=0.7 才确认。
逐容器试剂预检查必须给出 label_status、label_check_complete、ghs_visible、
label_text 和 confidence；只有专用预检查来源（label_precheck/ocr_label/manual/
structured_fact）且 confidence>=0.7 才确认标签问题。通用 VLM 自由文本结论
不能作为确认依据，只能作为 uncertain 线索。

标签规则中的 label_check_complete 表示“所有可见面已检查，且可用 OCR 已执行”。
仅 OCR 为空、仅登记表命中、或只看到容器背面，都不能证明标签缺失。
"""

from __future__ import annotations

import copy
import math
import os
import re
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Sequence, Tuple

RISK_TYPES = (
    "flammable_near_heat",
    "food_or_drink",
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)

MIN_FACT_CONFIDENCE = 0.7
MAX_HEAT_DISTANCE_CM = 50.0
# 像素级紧邻兜底：关系事实缺失可靠距离，但两侧归一化 bbox 间隙不超过该比例时，
# 允许把图像平面紧邻当作"直接相邻"的空间证据。
MAX_ADJACENT_BBOX_GAP = 0.10

TRUSTED_IDENTITY_SOURCES = {
    "ocr", "ocr_label", "inventory", "registry", "manual", "manual_registry",
    "structured_fact", "chemical_equality", "chemical_eq", "chem_eq",
    "rule_engine", "chemical_rules",
}
TRUSTED_DISTANCE_SOURCES = {"measured", "calibrated", "manual", "structured_fact"}
TRUSTED_PPE_SOURCES = {"ppe_precheck", "ppe_zoom", "manual", "structured_fact", "local_detector"}
TRUSTED_LABEL_SOURCES = {"label_precheck", "reagent_precheck", "ocr_label", "manual", "structured_fact"}
TRUSTED_REAGENT_STATE_SOURCES = TRUSTED_LABEL_SOURCES | {"local_detector"}
TRUSTED_PACKAGE_SOURCES = {"package_precheck", "container_precheck", "manual", "structured_fact"}
TRUSTED_CONTAINER_SOURCES = TRUSTED_PACKAGE_SOURCES
HEAT_KINDS = {"heat_source", "heating", "heater", "burner", "hot_plate"}
GENERIC_HEAT_IDS = {"热源", "heat_source", "heating_source", "hot_source"}
HEAT_NAMES = {
    "本生灯", "酒精灯", "加热板", "电热板", "磁力搅拌加热板", "加热套",
    "电热套", "马弗炉", "烘箱", "真空干燥箱", "蜡烛", "点燃的蜡烛", "燃烧的蜡烛",
    "明火", "火焰", "燃烧器", "电热炉", "加热炉", "bunsen burner", "alcohol lamp",
    "hot plate", "heating mantle", "muffle furnace", "oven", "candle", "burner",
}
REAGENT_KINDS = {
    "reagent", "reagent_container", "chemical", "chemical_container",
    "solvent_container", "solvent", "fuel",
}
FOOD_KINDS = {"food", "drink", "beverage", "food_or_drink", "food/drink/beverage", "食品", "食物", "饮料", "饮品"}
FOOD_NAMES = {
    "咖啡", "茶水", "饮料", "矿泉水", "可乐", "食物", "面包", "苹果", "香蕉",
    "保温杯", "不锈钢保温杯", "不锈钢杯子", "保温水杯", "随行杯", "水杯", "饮料杯",
    "奶茶", "珍珠奶茶", "奶茶杯", "珍珠奶茶杯", "纸杯", "咖啡杯", "茶杯",
    "水瓶", "饭盒", "便当", "三明治", "牛奶", "果汁", "汽水",
    "coffee", "tea", "drink", "beverage", "water", "food", "bread", "apple", "banana",
    "milk tea", "bubble tea", "water cup", "drink cup", "coffee cup",
}
FOOD_KIND_ALIASES = {
    "食品": "food", "食物": "food", "便当": "food", "饭盒": "food",
    "饮料": "drink", "饮品": "drink", "奶茶": "drink", "咖啡": "drink",
    "矿泉水": "drink", "可乐": "drink", "牛奶": "drink", "果汁": "drink", "汽水": "drink",
}
COMBUSTIBLE_HAZARDS = {"flammable", "combustible"}
COMBUSTIBLE_KINDS = {"plastic", "paper", "cardboard", "cloth", "wood", "combustible"}
COMBUSTIBLE_MATERIALS = {"plastic", "paper", "cardboard", "cloth", "wood", "塑料", "纸", "纸板", "织物", "木"}
SPILL_KINDS = {"spill", "liquid", "liquid_spill", "洒漏", "溢出", "液体泄漏", "液体滩", "积水"}
OBSTRUCTION_KINDS = {"obstruction", "obstacle", "障碍物", "阻塞物", "挡道物"}
OBSTRUCTION_OBJECT_CUES = (
    "纸箱", "箱子", "篮子", "塑料筐", "推车", "凳子", "椅子", "电线", "电源线",
    "插排", "仪器箱", "电缆",
)
LAB_ZONES = {
    "wet_lab", "chemistry_lab", "materials_lab", "lab_bench", "experiment_area",
    "laboratory", "实验区", "实验室", "实验台",
}
NON_LAB_ZONES = {
    "break_area", "eating_area", "office", "corridor", "outside_lab",
    "餐饮区", "休息区", "办公室", "室外",
}
ACUTE_HAZARDS = {"acid", "corrosive", "toxic", "water_reactive", "oxidizer"}
CHEMICAL_TASK_TYPES = {"chemical_handling", "chemical_operation", "lab_operation"}
NON_CHEMICAL_TASK_TYPES = {
    "microscope_observation", "data_recording", "discussion", "observation", "recording",
}
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "uncertain": 3}

RULE_CARDS: Dict[str, Dict[str, Any]] = {
    "RR-FLAMMABLE-HEAT-001": {
        "risk_type": "flammable_near_heat",
        "title": "已确认易燃物靠近工作中的热源",
        "trigger": "工作中的热源与另一件已确认易燃/可燃物同台面、无有效防火隔挡，可靠距离不超过 same_bench_max_distance_cm（默认 50 cm）或清楚看到接触/紧贴。",
        "exclusions": [
            "热源未工作；距离超过当前 same_bench_max_distance_cm 阈值（默认 50 cm）；不同台面；有有效防火隔挡。",
            "未知液体、仅凭颜色/形状/位置猜测的名称、未确认危害类别。",
            "正在被正常加热的反应容器本身，未同时出现独立燃料、敞口溶剂或洒漏。",
        ],
        "severity": "high",
        "required_facts": ["active", "verified_identity", "hazard_class", "distance_cm",
                           "distance_verified", "same_surface", "protective_barrier"],
        "recommendation": "立即停止加热并移开易燃物，按实验室火灾应急流程处理。",
    },
    "RR-FOOD-LAB-001": {
        "risk_type": "food_or_drink",
        "title": "实验区内出现食品或饮料",
        "trigger": "可辨认的食品/饮料位于实验区、实验台或实验操作区。",
        "exclusions": ["明确位于餐饮区、休息区、办公室或室外；明确为非食用实验样品。"],
        "severity": "low",
        "required_facts": ["food_or_drink", "zone", "confidence"],
        "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
    },
    "RR-PPE-MISSING-001": {
        "risk_type": "ppe_missing",
        "title": "清晰可见人员缺少必需 PPE",
        "trigger": "逐人专用预检查确认人员及相应身体部位清晰可见，goggles/gloves/coat 至少一项明确为 false，且 confidence>=0.7；实验区内仅护目镜缺失=低风险 warning；实验区内仅实验服缺失=confirmed medium（不要求化学操作上下文）；active_chemical 时缺失护目镜/手套=confirmed high，其它化学操作缺失=confirmed medium；非化学上下文仅手套缺失等按实现判 rejected，任务上下文未知时不确认。",
        "exclusions": ["人员或相应身体部位不可见；字段为 null；普通眼镜不能替代护目镜；自由文本 VLM 结论；非实验区域；明确非化学操作上下文下仅手套缺失；任务上下文未知；但实验区内仅实验服缺失和 active_chemical 下仅护目镜/手套缺失不适用本排除。"],
        "severity": "medium",
        "required_facts": ["ppe_precheck", "visible", "body_part_visible", "ppe_boolean", "confidence>=0.7"],
        "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
    },
    "RR-REAGENT-LABEL-001": {
        "risk_type": "reagent_management",
        "title": "试剂容器标签缺失、脱落或无法辨认",
        "trigger": "逐容器专用预检查明确 missing/detached/illegible，label_check_complete=true，confidence>=0.7；缺失/脱落时要求 ghs_visible=false，且标签区域可见或已完成二次复核；illegible 还要求可见标签/字迹证据。",
        "exclusions": [
            "标签背向但 GHS 标识可见；标签可读；仅 OCR 为空；仅登记表命中。",
            "标签检查不完整、标签区域不可见且未复核、证据矛盾或来自通用 VLM 自由文本。",
        ],
        "severity": "medium",
        "required_facts": ["reagent_precheck", "label_status", "label_check_complete",
                           "label_region_visible", "ghs_visible", "confidence>=0.7"],
        "recommendation": "停止使用该容器，核对登记表和 SDS，并补贴清晰标签。",
    },
    "RR-REAGENT-OPEN-001": {
        "risk_type": "reagent_management",
        "title": "试剂容器敞口未封",
        "trigger": "试剂容器明确 open=true 或 sealed=false。",
        "exclusions": ["明确密闭；开闭状态未知。"],
        "severity": "medium",
        "required_facts": ["reagent_container", "open_or_sealed", "confidence"],
        "recommendation": "使用兼容容器密闭试剂，并转移至合适的试剂存放位置。",
    },
    "RR-REAGENT-COSTORAGE-001": {
        "risk_type": "reagent_management",
        "title": "试剂与食品饮料同柜混放",
        "trigger": "试剂与食品/饮料明确具有同一非空 storage，或关系事实明确 same_storage=true。",
        "exclusions": ["存放位置不同；仅同处实验台但不属于同柜混放。"],
        "severity": "medium",
        "required_facts": ["reagent", "food_or_drink", "same_storage"],
        "recommendation": "立即将食品饮料与试剂分开存放，并检查柜内污染情况。",
    },
    "RR-REAGENT-PLACEMENT-001": {
        "risk_type": "reagent_management",
        "title": "试剂堆放于地面或通道",
        "trigger": "试剂明确位于通道/行走区域，或位于地面且阻塞路径/出口。",
        "exclusions": ["明确位于合规试剂柜/台面；仅靠墙放置于地面且未侵入通道；位置未知。"],
        "severity": "medium",
        "required_facts": ["reagent", "placement", "confidence"],
        "recommendation": "将试剂移入合规容器和存放区，保持通道畅通。",
    },
    "RR-SPILL-LIQUID-001": {
        "risk_type": "spill_or_obstruction",
        "title": "可见液体滩或正在泄漏",
        "trigger": "liquid_visible=true、bounded=true、reflection_only=false，且观测置信度足够。",
        "exclusions": [
            "反光、阴影、地面纹理；明确无液体。",
            "液体在接液盘内且未泄漏；有警示、隔离和清理人员的正常维护。",
        ],
        "severity": "medium",
        "required_facts": ["liquid_visible", "bounded", "reflection_only", "confidence"],
        "recommendation": "隔离现场，按 SDS 选择吸附和清理方式，必要时联系实验室安全员。",
    },
    "RR-SPILL-OBSTRUCTION-001": {
        "risk_type": "spill_or_obstruction",
        "title": "物品阻塞通道或出口",
        "trigger": "障碍物明确 obstructs=true，且位于通道、行走路径或出口。",
        "exclusions": ["明确不构成阻塞；路径影响未知。"],
        "severity": "medium",
        "required_facts": ["obstructs", "path_impact", "confidence"],
        "recommendation": "移走障碍物，恢复通道和出口畅通。",
    },
    "RR-PACKAGE-DAMAGE-001": {
        "risk_type": "packaging_damage",
        "title": "包装破损导致无菌屏障破坏或内容物暴露",
        "trigger": "包装完整性检查明确 packaging_intact=false，且 sterile_barrier_broken=true 或 contents_exposed=true，confidence>=0.7。",
        "exclusions": ["包装完整；仅外观陈旧；无法判断是否影响无菌屏障或内容物。"],
        "severity": "medium",
        "required_facts": ["package_check", "packaging_intact", "sterile_barrier_broken_or_contents_exposed", "confidence>=0.7"],
        "recommendation": "隔离破损物品，检查内容物污染情况并更换包装。",
    },
    "RR-CONTAINER-BULGING-001": {
        "risk_type": "container_bulging",
        "title": "容器鼓胀或严重变形",
        "trigger": "容器检查明确 bulging=true 或 deformed=true，且 confidence>=0.7。",
        "exclusions": ["容器形状正常；仅标签卷曲；无法判断是否鼓胀。"],
        "severity": "high",
        "required_facts": ["container_check", "bulging_or_deformed", "confidence>=0.7"],
        "recommendation": "不要开启或使用，隔离并按化学品/食品安全流程处理。",
    },
}


def _rows(facts: Mapping[str, Any], key: str) -> List[Dict[str, Any]]:
    raw = facts.get(key, [])
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)):
        raise TypeError(f"facts[{key!r}] 必须是对象列表")
    rows: List[Dict[str, Any]] = []
    for row in raw:
        if isinstance(row, Mapping):
            rows.append(dict(row))
        elif callable(getattr(row, "to_dict", None)):
            data = row.to_dict()
            if not isinstance(data, Mapping):
                raise TypeError(f"facts[{key!r}] 的 to_dict() 必须返回对象")
            rows.append(dict(data))
        else:
            raise TypeError(f"facts[{key!r}] 的元素必须是对象")
    return rows


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _confidence(row: Mapping[str, Any], default: float) -> float:
    value = row.get("confidence")
    if isinstance(value, bool):
        # 模型偶尔把 confidence 写成 true/false；true 按清晰可见的最低档 0.8 处理。
        return 0.8 if value else 0.0
    value = _number(value)
    if value is None:
        return default
    return max(0.0, min(1.0, value))


def _enough(*values: float) -> bool:
    return all(value >= MIN_FACT_CONFIDENCE for value in values)


def _source(row: Mapping[str, Any]) -> str:
    source = _norm(row.get("source") or row.get("evidence_source") or row.get("identity_source"))
    return {
        "库存": "inventory", "登记表": "inventory", "人工": "manual",
        "视觉检测": "vlm", "视觉模型": "vlm", "目视检测": "structured_fact", "ocr标签": "ocr_label",
    }.get(source, source)


def _hazard_class(value: Any) -> str:
    hazard = _norm(value)
    direct = {
        "易燃": "flammable", "易燃液体": "flammable", "易燃物": "flammable",
        "flammable liquid": "flammable", "flammable material": "flammable",
        "可燃": "combustible", "可燃液体": "combustible", "可燃物": "combustible",
        "combustible liquid": "combustible", "combustible material": "combustible",
        "腐蚀": "corrosive", "腐蚀性": "corrosive", "酸性": "acid",
        "氧化剂": "oxidizer", "有毒": "toxic", "毒性": "toxic",
    }
    return direct.get(hazard, hazard)


def _item_id(row: Mapping[str, Any], index: int = 0) -> str:
    return str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{index}")


def _location(row: Mapping[str, Any], default: str = "unknown") -> str:
    return str(row.get("location") or default).strip() or default


def _readable_label_text(value: Any) -> str:
    """把模型常用的“无法辨认”等状态占位文本视作空标签。"""
    text = str(value or "").strip()
    normalized = _norm(text)
    placeholders = {
        "", "无", "none", "null", "unknown", "未知", "无法辨认", "不清楚", "不清晰",
        "模糊", "看不清", "无法读取", "标签内容无法辨认", "标签模糊无法辨认",
        "标签内容不清晰", "标签不清晰", "字迹模糊", "字迹无法辨认",
    }
    if normalized in placeholders or any(
        cue in normalized for cue in ("无法辨认", "看不清", "不清晰", "模糊", "无法读取", "未知")
    ):
        return ""
    return text


def _food_kind(row: Mapping[str, Any]) -> str:
    kind = _norm(row.get("kind"))
    if kind in FOOD_KIND_ALIASES:
        return FOOD_KIND_ALIASES[kind]
    if kind in FOOD_KINDS:
        return "food" if kind in {"food", "食品", "食物"} else "drink"
    name = _norm(row.get("name") or row.get("id"))
    if name not in FOOD_NAMES:
        return ""
    if any(cue in name for cue in ("杯", "咖啡", "茶", "饮料", "饮品", "奶茶", "牛奶", "果汁", "汽水", "水")):
        return "drink"
    return "food"


def normalize_item_rows(rows: Sequence[Any]) -> List[Dict[str, Any]]:
    """把 YOLO/VLM/OCR 的物品表达统一成稳定 schema，观测与推断分开。"""
    if not isinstance(rows, (list, tuple)):
        raise TypeError("items 必须是对象列表")
    normalized: List[Dict[str, Any]] = []
    for idx, raw in enumerate(rows):
        if isinstance(raw, Mapping):
            row = dict(raw)
        elif callable(getattr(raw, "to_dict", None)):
            row = dict(raw.to_dict())
        else:
            raise TypeError("items 的元素必须是对象")
        evidence = str(row.get("evidence") or row.get("observation") or "").strip()
        bbox = row.get("bbox") or row.get("bbox_xyxy") or []
        food_kind = _food_kind(row)
        if food_kind:
            row["is_drink" if food_kind == "drink" else "is_food"] = True
        normalized.append({
            **row,
            "id": str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{idx}"),
            "source": str(row.get("source") or row.get("identity_source") or "structured_fact"),
            "class_id": row.get("class_id", row.get("cls_id", "")),
            "name": str(row.get("name") or "").strip(),
            "category": str(row.get("category") or row.get("kind") or "").strip(),
            "kind": food_kind or str(row.get("kind") or row.get("category") or "").strip(),
            "confidence": _confidence(row, 0.0),
            "bbox": list(bbox) if isinstance(bbox, (list, tuple)) else [],
            "location": str(row.get("location") or "").strip(),
            "evidence": evidence,
            "observation": str(row.get("observation") or evidence).strip(),
            "inference": str(row.get("inference") or "").strip(),
        })
    return normalized


def _alias_hit(text: Any, alias: Any) -> bool:
    text, alias = _norm(text), _norm(alias)
    if not text or not alias:
        return False
    if re.search(r"[\u4e00-\u9fff]", alias):
        return alias in text
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


_NEGATED_FLAME_RE = re.compile(
    r"(?:无|没有|没|未见|未发现|不含|并非|不是)\s*(?:明显|可见|任何)?\s*(?:明火|火焰)"
)


def _without_negated_flame_cues(text: str) -> str:
    """去掉“无明火/没有火焰”等否定短语，避免正向子串把否定读成肯定。"""
    return _NEGATED_FLAME_RE.sub(" ", text)


def _is_heat(row: Mapping[str, Any]) -> bool:
    name_id = _norm(f"{row.get('name') or ''} {row.get('id') or ''}")
    observation = _norm(f"{row.get('evidence') or ''} {row.get('observation') or ''}")
    positive_observation = _without_negated_flame_cues(observation)
    return (
        _norm(row.get("kind")) in HEAT_KINDS
        or _norm(row.get("category")) in {"加热与温控", "热源", "heating", "heat_source"}
        or _norm(row.get("name")) in HEAT_NAMES
        or _norm(row.get("id")) in HEAT_NAMES
        or any(cue in name_id for cue in ("点燃的蜡烛", "燃烧的蜡烛", "明火", "正在燃烧", "燃烧器"))
        or any(cue in positive_observation for cue in ("燃烧的火焰", "明火", "正在燃烧"))
        or ("火焰" in positive_observation and not any(cue in name_id for cue in (
            "纸", "文件", "抹布", "毛巾", "塑料", "量筒", "洗瓶", "离心管",
        )))
    )


def _heat_active(row: Mapping[str, Any]) -> Optional[bool]:
    if isinstance(row.get("active"), bool):
        return row["active"]
    text = _norm(" ".join(str(row.get(key) or "") for key in ("name", "id", "evidence", "observation")))
    if any(cue in text for cue in ("未点燃", "没有点燃", "未工作", "断电", "冷却", "面板全暗", "熄灭")):
        return False
    positive_text = _without_negated_flame_cues(text)
    if any(cue in positive_text for cue in ("点燃的火焰", "明火", "正在加热", "加热中", "发红", "工作中",
                                            "点燃的蜡烛", "燃烧的蜡烛", "正在燃烧")):
        return True
    return None


def _is_reagent(row: Mapping[str, Any]) -> bool:
    text = _norm(f"{row.get('name') or ''} {row.get('kind') or ''}")
    if any(cue in text for cue in (
        "锥形瓶", "烧杯", "试管", "容量瓶", "培养皿", "载玻片", "滴管", "量筒",
        "conical flask", "beaker", "test tube", "volumetric flask", "petri dish", "microscope slide",
    )):
        return False
    # 更新后的 ChemEq25 taxonomy 会把 nessler_reagent_bottle / reagent_bottle
    # 映射为「奈斯勒试剂瓶」这类中文规范名；不能只依赖 category=="试剂"。
    # 仅按名称后缀升级为「候选试剂容器」，化学身份/危害仍需 OCR、登记表或人工事实。
    name_key = _norm(row.get("name")).replace("_", " ").replace("-", " ")
    kind_key = _norm(row.get("kind")).replace("_", " ").replace("-", " ")
    if any(key.endswith(suffix) for key in (name_key, kind_key) for suffix in (
        "试剂瓶", "试剂容器", "reagent bottle", "reagent container",
    )):
        return True
    return (
        row.get("is_reagent") is True
        or _norm(row.get("kind")) in REAGENT_KINDS
        or _norm(row.get("category")) in {"试剂", "reagent", "chemical"}
    )


def _inherently_combustible(row: Mapping[str, Any]) -> bool:
    name_id = _norm(f"{row.get('name') or ''} {row.get('id') or ''}")
    return (
        _norm(row.get("kind")) in COMBUSTIBLE_KINDS
        or _norm(row.get("material")) in COMBUSTIBLE_MATERIALS
        or any(cue in name_id for cue in (
            "纸巾", "卫生纸", "纸箱", "纸张", "文件", "纸板", "纸盒", "抹布", "毛巾",
            "塑料瓶", "塑料量筒", "塑料洗瓶", "塑料离心管", "塑料管",
        ))
    )


def _is_combustible(row: Mapping[str, Any]) -> bool:
    return (
        _norm(row.get("hazard_class")) in COMBUSTIBLE_HAZARDS
        or _hazard_class(row.get("hazard_class")) in COMBUSTIBLE_HAZARDS
        or row.get("combustible") is True
        or _inherently_combustible(row)
    )


def _looks_like_reagent_container(row: Mapping[str, Any]) -> bool:
    if _is_reagent(row) or _is_food(row):
        return bool(_is_reagent(row))
    # 不能把 taxonomy 的「玻璃与塑料器皿」分类名当成“塑料瓶”材质证据：
    # 否则容量瓶会被误判成试剂容器，随后挂上 reagent_check 时被升级 is_reagent。
    name = _norm(row.get("name") or "")
    if any(cue in name for cue in ("烧杯", "试管", "容量瓶", "锥形瓶", "圆底烧瓶", "培养皿")):
        return False
    text = " ".join(str(row.get(key) or "") for key in ("name", "category", "kind", "id", "evidence", "observation")).lower()
    cues = ("试剂", "溶剂", "药瓶", "棕色瓶", "透明瓶", "玻璃瓶",
            "小瓶", "溶剂桶", "试剂桶", "化学容器", "未确认试剂")
    return any(cue in text for cue in cues) or (
        "塑料" in text and "瓶" in text and any(cue in text for cue in ("大", "容量", "溶剂", "试剂", "桶"))
    )


_UNCONFIRMED_LABEL_EXEMPTION_ENV = "SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION"
_REAGENT_STRONG_CUES = (
    "样品瓶", "试剂瓶", "棕色瓶", "广口瓶", "塑料瓶", "透明瓶", "小瓶", "大瓶",
    "方瓶", "方桶", "试剂桶", "溶剂桶", "储液桶", "试剂容器", "喷雾瓶", "喷壶",
    "塑料桶", "桶内", "带盖瓶", "试剂瓶装", "瓶身",
)
_REAGENT_WEAK_VESSELS = (
    "烧杯", "锥形瓶", "试管", "量筒", "圆底烧瓶", "容量瓶", "培养皿", "玻璃装置",
    "玻璃管", "洗瓶", "烧瓶", "量杯", "比色管", "容器", "连接玻璃", "玻璃部件",
)
_FUEL_LIKE_CUES = (
    "洗瓶", "喷雾瓶", "喷壶", "酒精喷壶", "塑料桶", "塑料大瓶", "带红盖大瓶", "塑料方桶",
)


def _unconfirmed_label_exemption_enabled() -> bool:
    """Opt-in, default-off safety experiment for an unconfirmed reagent label."""
    return (os.getenv(_UNCONFIRMED_LABEL_EXEMPTION_ENV) or "").strip().lower() in {"1", "true", "on", "yes"}


def _item_text(row: Mapping[str, Any]) -> str:
    return _norm(" ".join(str(row.get(key) or "") for key in (
        "evidence", "location", "label_text", "observation", "name",
    )))


def _reagent_container_evidence(row: Mapping[str, Any]) -> bool:
    """v0.13-compatible evidence gate: ordinary weak vessels are not reagent containers."""
    evidence = _norm(" ".join(str(row.get(key) or "") for key in (
        "evidence", "label_text", "observation",
    )))
    text = _item_text(row)
    if not evidence:
        evidence = _norm(" ".join(str(row.get(key) or "") for key in ("location", "name")))
    if not evidence:
        return True
    if any(cue in evidence for cue in _REAGENT_STRONG_CUES):
        return True
    if any(cue in evidence for cue in _REAGENT_WEAK_VESSELS):
        return False
    if not _norm(row.get("evidence")):
        if any(cue in text for cue in _REAGENT_STRONG_CUES):
            return True
        if any(cue in text for cue in _REAGENT_WEAK_VESSELS):
            return False
        return True
    return True


def _fuel_like_container(row: Mapping[str, Any]) -> bool:
    text = _item_text(row)
    return any(cue in text for cue in _FUEL_LIKE_CUES)


def _is_food(row: Mapping[str, Any]) -> bool:
    return (
        row.get("is_food") is True
        or row.get("is_drink") is True
        or row.get("contains_food_or_drink") is True
        or row.get("consumable") is True
        or _norm(row.get("kind")) in FOOD_KINDS
        or _norm(row.get("category")) in FOOD_KINDS
        or _norm(row.get("name")) in FOOD_NAMES
        or _norm(row.get("id")) in FOOD_NAMES
    )


def _zone_for(item: Mapping[str, Any], facts: Mapping[str, Any], zones: Mapping[str, Any]) -> str:
    zone = item.get("zone") or item.get("area") or item.get("location_type")
    if zone:
        return _norm(zone)
    zone = zones.get(_item_id(item)) or zones.get(_location(item))
    if zone:
        return _norm(zone)
    return _norm(facts.get("scene_zone"))


def _fact(description: str, row: Mapping[str, Any], value: Any) -> Dict[str, Any]:
    return {
        "fact": description,
        "source": _source(row) or "structured_fact",
        "value": value,
    }


def _join(parts: Sequence[str]) -> str:
    return "；".join(dict.fromkeys(str(part).strip() for part in parts if str(part).strip()))


def _link_ocr(items: List[Dict[str, Any]], ocr_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    linked = [dict(item) for item in items]
    by_id = {_item_id(item, idx): item for idx, item in enumerate(linked)}
    for row in ocr_rows:
        target_id = row.get("item_id") or row.get("id")
        if target_id is None or str(target_id) not in by_id:
            continue
        target = by_id[str(target_id)]
        had_readable = bool(_readable_label_text(target.get("label_text")))
        for key in ("name", "label_text", "hazard_class", "ghs_visible", "label_status"):
            if key not in row:
                continue
            value = row[key]
            # R2-SRC-RULES-03：空/缺失 OCR 值不能清掉 item 已有的可读标签或名称。
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            target[key] = value
        if had_readable and _norm(target.get("label_status")) in {"missing", "absent", "illegible", "damaged"}:
            target["label_status"] = "conflict"
            target["label_check_conflict"] = True
        target["identity_source"] = _source(row) or "ocr_label"
        target["source"] = target["identity_source"]
        if "confidence" in row:
            if "confidence" in target:
                target["confidence"] = min(_confidence(target, 0.0), _confidence(row, 1.0))
            else:
                target["confidence"] = _confidence(row, 1.0)
        if _readable_label_text(target.get("label_text")) and not target.get("label_status"):
            target["label_status"] = "present"
    return linked


def _row_bbox(row: Mapping[str, Any]) -> List[float]:
    raw = row.get("bbox") or row.get("bbox_xyxy") or row.get("xyxy")
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return []
    try:
        box = [float(value) for value in raw]
    except (TypeError, ValueError):
        return []
    return box if all(math.isfinite(value) for value in box) and box[2] > box[0] and box[3] > box[1] else []


def _row_bbox_norm(row: Mapping[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    raw = row.get("bbox_norm_xyxy") or row.get("bbox_norm")
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return None
    box: List[float] = []
    for value in raw:
        number = _number(value)
        if number is None:
            return None
        box.append(number)
    x1, y1, x2, y2 = box
    if x2 <= x1 or y2 <= y1:
        return None
    # 轻微越界按边缘截断；明显越界说明这不是 0~1 归一化坐标
    if x1 < -0.02 or y1 < -0.02 or x2 > 1.02 or y2 > 1.02:
        return None
    return (
        min(max(x1, 0.0), 1.0), min(max(y1, 0.0), 1.0),
        min(max(x2, 0.0), 1.0), min(max(y2, 0.0), 1.0),
    )


def _bbox_adjacency_gap(left: Mapping[str, Any], right: Mapping[str, Any]) -> Optional[float]:
    """图像平面内两个归一化框的间隙；两轴间隙都不超过 MAX_ADJACENT_BBOX_GAP 时返回最大间隙。"""
    a, b = _row_bbox_norm(left), _row_bbox_norm(right)
    if a is None or b is None:
        return None
    gap_x = max(a[0] - b[2], b[0] - a[2], 0.0)
    gap_y = max(a[1] - b[3], b[1] - a[3], 0.0)
    gap = max(gap_x, gap_y)
    return gap if gap <= MAX_ADJACENT_BBOX_GAP else None


def _is_ghs_marker(row: Mapping[str, Any]) -> bool:
    text = _norm(" ".join(str(row.get(key) or "") for key in ("name", "id", "evidence", "observation")))
    return any(cue in text for cue in ("ghs", "菱形", "象形", "警告标志", "危险标识", "警示标志"))


def _link_spatial_ghs(items: List[Dict[str, Any]]) -> None:
    """把画面中位于容器上的 GHS 标记关联回容器，避免 missing 标签误报。"""
    markers = [row for row in items if _is_ghs_marker(row)]
    for item in items:
        if not _looks_like_reagent_container(item):
            continue
        own_text = _norm(" ".join(str(item.get(key) or "") for key in ("name", "evidence", "observation")))
        if any(cue in own_text for cue in ("ghs", "菱形", "象形", "警告标志", "危险标识", "警示标志", "感叹号")):
            item["ghs_visible"] = True
            item["ghs_link_source"] = "container_observation"
            continue
        box = _row_bbox(item)
        for marker in markers:
            if marker is item:
                continue
            marker_box = _row_bbox(marker)
            if box and marker_box:
                mx = (marker_box[0] + marker_box[2]) / 2.0
                my = (marker_box[1] + marker_box[3]) / 2.0
                linked = box[0] <= mx <= box[2] and box[1] <= my <= box[3]
            else:
                location = _norm(marker.get("location"))
                linked = any(cue in location for cue in ("瓶", "容器", "桶")) and any(
                    cue in _norm(f"{item.get('name') or ''} {item.get('id') or ''}")
                    for cue in ("瓶", "容器", "桶")
                )
            if linked:
                item["ghs_visible"] = True
                item["ghs_link_source"] = "spatial_structured_fact"
                break


_REAGENT_STATE_KEYS = (
    "open", "sealed", "container_state", "placement", "on_floor", "in_aisle",
    "blocks_path", "blocks_exit", "near_people",
)
_REAGENT_LABEL_KEYS = (
    "label_status", "label_check_complete", "label_region_visible", "all_sides_checked",
    "label_text", "ghs_visible", "ocr_complete",
)
_REAGENT_OPEN_STATE_KEYS = ("open", "sealed", "container_state")


def _merge_reagent_check_rows(
    target: Dict[str, Any], checks: List[Dict[str, Any]], target_id: str,
) -> None:
    """Merge every per-container check row into target (shared by attached/orphan)."""
    for row in checks:
        for key in _REAGENT_STATE_KEYS:
            if key in row:
                target[key] = row[key]

    # Multiple prechecks disagreeing on the same state key is a conflict: do
    # not let the last row silently win and turn it into a confirmed/excluded fact.
    conflicts: List[str] = []
    for key in _REAGENT_OPEN_STATE_KEYS:
        seen_values: List[Any] = []
        for row in checks:
            if key not in row or row.get(key) is None:
                continue
            value = row.get(key)
            if not any(value == old for old in seen_values):
                seen_values.append(value)
        if len(seen_values) > 1:
            conflicts.append(key)
    if conflicts:
        target["reagent_open_state_conflict"] = sorted(conflicts)

    label_checks = [row for row in checks if any(key in row for key in _REAGENT_LABEL_KEYS)]
    if label_checks:
        # 审计溯源：记录该容器对应的原预检行 id（仅用于 shelf 快通道审计，不参与规则判定）。
        target["_label_precheck_item_id"] = target_id
        spatial_ghs = target.get("ghs_visible") is True
        # OCR（_link_ocr）可能在预检前已给出可读 label_text；先保留，供冲突判定。
        existing_readable = _readable_label_text(target.get("label_text"))
        label_row = max(label_checks, key=lambda row: (
            row.get("label_check_complete") is True,
            row.get("label_region_visible") is True,
            _confidence(row, 0.0),
        ))
        for key in _REAGENT_LABEL_KEYS:
            if (key == "label_text" and existing_readable
                    and not _readable_label_text(label_row.get(key))):
                continue  # 不用空的 label_text 覆盖 OCR 已读到的标签正文
            if key in label_row:
                target[key] = label_row[key]
        statuses = {_norm(row.get("label_status")) for row in label_checks}
        statuses = {
            {
                "present/readable": "present", "readable/present": "present",
                "missing/detached": "missing", "detached/missing": "missing",
            }.get(status, status)
            for status in statuses
        }
        positive = (bool(statuses & {"present", "readable", "clear"}) or any(
            _readable_label_text(row.get("label_text")) for row in label_checks
        ) or bool(existing_readable))
        negative = bool(statuses & {"missing", "detached", "illegible", "unreadable"})
        source = _source(label_row) or "reagent_precheck"
        target["label_check_source"] = source
        target["label_check_type"] = _norm(label_row.get("check_type")) or "label"
        target["label_check_confidence"] = _confidence(label_row, 1.0)
        if positive and negative:
            target["label_status"] = "conflict"
            target["label_check_complete"] = False
            target["label_check_conflict"] = True
            target["label_check_confidence"] = min(
                _confidence(row, 1.0) for row in label_checks
            )
        if spatial_ghs:
            target["ghs_visible"] = True
    source = _source(checks[-1]) or "reagent_precheck"
    target["reagent_check_source"] = source
    target["reagent_check_type"] = _norm(checks[-1].get("check_type")) or "reagent"
    target["reagent_check_confidence"] = _confidence(checks[-1], 1.0)
    if checks[-1].get("location") and not target.get("location"):
        target["location"] = checks[-1]["location"]


def _link_reagent_checks(items: List[Dict[str, Any]], rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    linked = [dict(item) for item in items]
    by_id = {_item_id(item, idx): item for idx, item in enumerate(linked)}
    _link_spatial_ghs(linked)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        target_id = row.get("item_id") or row.get("container_id") or row.get("id")
        if target_id is not None:
            grouped.setdefault(str(target_id), []).append(row)
    for target_id, checks in grouped.items():
        if target_id not in by_id:
            continue
        target = by_id[target_id]
        material_text = _norm(f"{target.get('material') or ''} {target.get('evidence') or ''} {target.get('observation') or ''}")
        material_container = (
            (_norm(target.get("material")) in {"塑料", "玻璃", "plastic", "glass"}
             or "玻璃" in material_text or "塑料" in material_text)
            and any(cue in _norm(f"{target.get('name') or ''} {target.get('id') or ''}")
                    for cue in ("瓶", "桶", "杯"))
            and not any(cue in _norm(f"{target.get('name') or ''} {target.get('id') or ''}")
                        for cue in ("烧杯", "试管", "容量瓶", "锥形瓶", "圆底烧瓶", "培养皿"))
            and not _is_food(target)
        )
        if _looks_like_reagent_container(target) or material_container:
            target["is_reagent"] = True
        _merge_reagent_check_rows(target, checks, target_id)
    return linked


def _adopt_orphan_reagent_checks(
    items: List[Dict[str, Any]], rows: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """把匹配不到任何 item 的否定标签预检行升格为伪 item（FN 修复：恢复路径自造 id）。

    感知恢复路径 `_inspect_missing([], ...)` 之后，模型常用自造 id（bottle_1 等）输出
    reagent_checks，与 items 的 inst_* id 对不上，导致完整的标签预检事实无人承载。
    这里只升格“否定状态、无正面/冲突反证、来源可信”的孤立行，并让它们走与正常
    挂接完全相同的标签规则路径（complete/region_visible/GHS/置信度门原样生效）。
    """
    by_id = {_item_id(item, idx): item for idx, item in enumerate(items)}
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        target_id = row.get("item_id") or row.get("container_id") or row.get("id")
        if target_id is None:
            continue
        grouped.setdefault(str(target_id), []).append(row)
    adopted: List[Dict[str, Any]] = []
    for target_id, group in grouped.items():
        if target_id in by_id:
            continue
        statuses = {
            {
                "present/readable": "present", "readable/present": "present",
                "missing/detached": "missing", "detached/missing": "missing",
            }.get(_norm(row.get("label_status")), _norm(row.get("label_status")))
            for row in group
        }
        if not (statuses & {"missing", "detached", "illegible", "unreadable",
                           "missing/detached", "detached/missing"}):
            continue
        if statuses & {"present", "readable", "clear", "conflict"}:
            continue
        pseudo = dict(group[0])
        pseudo["id"] = target_id
        # 审计溯源：标记这是由孤立预检行升格出的伪容器，并保留原预检 id。
        pseudo["_orphan_adopted"] = True
        pseudo["_label_precheck_item_id"] = target_id
        pseudo.setdefault("name", f"容器 {target_id}")
        pseudo["is_reagent"] = True
        # 与正常挂接路径同一套合并逻辑：选最完整 label_row、合并全部 state 行、
        # 检测多行冲突并保留 OCR 可读文本（不再只看 group[0]）。
        _merge_reagent_check_rows(pseudo, group, target_id)
        source = str(pseudo.get("label_check_source") or _source(pseudo) or "reagent_precheck")
        if source not in TRUSTED_LABEL_SOURCES:
            continue
        placement = _norm(pseudo.get("placement"))
        if placement not in {"shelf", "reagent_shelf", "cabinet", "reagent_cabinet", "试剂架", "试剂柜"}:
            continue
        pseudo.setdefault("source", source)
        adopted.append(pseudo)
    return items + adopted


def _inventory_match(item: Mapping[str, Any], inventory: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    inventory_id = str(item.get("inventory_id") or "")
    if inventory_id:
        for row in inventory:
            if str(row.get("item_id") or row.get("id") or "") == inventory_id:
                return row
    if not (
        item.get("identity_verified") is True
        or item.get("hazard_verified") is True
        or _source(item) in TRUSTED_IDENTITY_SOURCES
    ):
        return None
    texts = [item.get("name"), item.get("label_text"), item.get("ocr_name")]
    for row in inventory:
        aliases = [row.get("name"), *(row.get("aliases") or [])]
        if any(_alias_hit(text, alias) for text in texts for alias in aliases):
            return row
    return None


def _direct_identity(item: Mapping[str, Any], inventory: List[Dict[str, Any]]) -> Dict[str, Any]:
    trusted = (
        item.get("identity_verified") is True
        or item.get("hazard_verified") is True
        or _source(item) in TRUSTED_IDENTITY_SOURCES
    )
    matched = _inventory_match(item, inventory)
    if matched is not None:
        return {
            "verified": True,
            "name": str(matched.get("name") or item.get("name") or ""),
            "hazard_class": _hazard_class(matched.get("hazard_class") or item.get("hazard_class")),
            "source": "inventory",
            "confidence": min(_confidence(item, 0.0), _confidence(matched, 1.0)),
            "uncertainty": "",
        }
    name = str(item.get("name") or "").strip()
    hazard = _hazard_class(item.get("hazard_class")) or ("combustible" if _is_combustible(item) else "")
    if (hazard == "flammable" and _inherently_combustible(item)
            and not _readable_label_text(item.get("label_text"))
            and _source(item) not in {"ocr", "ocr_label", "inventory", "registry", "manual", "manual_registry"}):
        # 纸/塑料/织物本身是结构化可燃事实，不要求液体标签；仍保留 source/confidence 门控。
        hazard = "combustible"
    flammable_corroborated = (
        hazard != "flammable" or _source(item) in {"ocr", "ocr_label", "inventory", "registry", "manual",
                                                     "manual_registry", "chemical_equality", "chemical_eq",
                                                     "chem_eq", "rule_engine", "chemical_rules"}
        or matched is not None or item.get("hazard_verified") is True
        or item.get("identity_verified") is True
        or bool(_readable_label_text(item.get("label_text")))
    )
    if trusted and flammable_corroborated and ((name and name != "未确认试剂") or hazard):
        return {
            "verified": True,
            "name": name,
            "hazard_class": hazard,
            "source": _source(item) or "structured_fact",
            "confidence": _confidence(item, 0.0),
            "uncertainty": "",
        }
    return {
        "verified": False,
        "name": name,
        "hazard_class": hazard,
        "source": _source(item),
        "confidence": _confidence(item, 0.0),
        "uncertainty": ("易燃液体身份缺少可读标签、登记表或人工核实" if hazard == "flammable"
                        else "未确认试剂身份或危害类别（须 OCR、登记表或人工事实）"),
    }


def _identity_map(
    items: List[Dict[str, Any]],
    inventory: List[Dict[str, Any]],
    equalities: List[Dict[str, Any]],
) -> Dict[str, Dict[str, Any]]:
    ids = [_item_id(item, idx) for idx, item in enumerate(items)]
    by_id = {item_id: item for item_id, item in zip(ids, items)}
    parent = {item_id: item_id for item_id in ids}

    def find(item_id: str) -> str:
        while parent[item_id] != item_id:
            parent[item_id] = parent[parent[item_id]]
            item_id = parent[item_id]
        return item_id

    def union(left: str, right: str) -> None:
        left, right = find(left), find(right)
        if left != right:
            parent[right] = left

    equality_confidence: Dict[str, List[float]] = {item_id: [] for item_id in ids}
    for row in equalities:
        if row.get("equal") is not True:
            continue
        if not (row.get("verified") is True or _source(row) in TRUSTED_IDENTITY_SOURCES):
            continue
        left = str(row.get("left_id") or "")
        right = str(row.get("right_id") or "")
        if left in parent and right in parent:
            union(left, right)
            equality_confidence[left].append(_confidence(row, 1.0))
            equality_confidence[right].append(_confidence(row, 1.0))

    groups: Dict[str, List[str]] = {}
    for item_id in ids:
        groups.setdefault(find(item_id), []).append(item_id)

    result: Dict[str, Dict[str, Any]] = {}
    for members in groups.values():
        directs = {item_id: _direct_identity(by_id[item_id], inventory) for item_id in members}
        verified = [identity for identity in directs.values() if identity["verified"]]
        if not verified:
            for item_id in members:
                result[item_id] = directs[item_id]
            continue
        hazards = {identity["hazard_class"] for identity in verified if identity["hazard_class"]}
        if len(hazards) > 1:
            for item_id in members:
                result[item_id] = {
                    "verified": False, "name": by_id[item_id].get("name", ""),
                    "hazard_class": "", "source": "chemical_equality", "confidence": 0.0,
                    "uncertainty": "化学相等组内的危害类别冲突，不能确认身份",
                }
            continue
        best = max(verified, key=lambda identity: identity["confidence"])
        eq_conf = min((value for item_id in members for value in equality_confidence[item_id]), default=1.0)
        for item_id in members:
            result[item_id] = {
                **best,
                "confidence": min(best["confidence"], _confidence(by_id[item_id], 0.0), eq_conf),
            }
    return result


def _relations(facts: Mapping[str, Any]) -> List[Dict[str, Any]]:
    rows = _rows(facts, "relations") + _rows(facts, "distances")
    for row in rows:
        if "protective_barrier" not in row:
            for key in ("protective Barrier", "protective barrier", "Protective Barrier"):
                if key in row:
                    row["protective_barrier"] = row[key]
                    break
    return rows


def _relation_score(row: Mapping[str, Any]) -> Tuple[int, float]:
    complete = sum(row.get(key) is not None for key in (
        "distance_cm", "distance_verified", "same_surface", "protective_barrier",
        "touching", "directly_adjacent", "confidence",
    ))
    return complete, _confidence(row, 0.0)


def _find_relation(rows: List[Dict[str, Any]], left: str, right: str) -> Optional[Dict[str, Any]]:
    matches = []
    for row in rows:
        a = str(row.get("left_id") or row.get("a") or "")
        b = str(row.get("right_id") or row.get("b") or "")
        if (a == left and b == right) or (a == right and b == left):
            matches.append(row)
    return max(matches, key=_relation_score) if matches else None


def _distance_verified(row: Mapping[str, Any]) -> bool:
    if "distance_verified" in row:
        return row.get("distance_verified") is True
    return _source(row) in TRUSTED_DISTANCE_SOURCES


def _detection_fields(row: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """透传真实检测关联；上游没有坐标/跟踪信息时保持空值，不从文字猜框。"""
    row = row or {}
    raw_box = row.get("bbox") or row.get("bbox_xyxy") or row.get("xyxy")
    box: List[float] = []
    if isinstance(raw_box, (list, tuple)) and len(raw_box) == 4:
        try:
            candidate = [float(value) for value in raw_box]
        except (TypeError, ValueError):
            candidate = []
        if len(candidate) == 4 and all(math.isfinite(value) for value in candidate):
            if candidate[2] > candidate[0] and candidate[3] > candidate[1]:
                box = candidate
    def first_identifier(*values: Any) -> Any:
        return next((value for value in values if value is not None and str(value).strip()), "")

    instance_id = first_identifier(row.get("instance_id"), row.get("item_id"),
                                   row.get("person_id"), row.get("id"))
    track_id = first_identifier(row.get("track_id"), row.get("tracker_id"))
    return {
        "bbox_xyxy": box,
        "instance_id": str(instance_id).strip(),
        "track_id": track_id,
    }


def _make_finding(
    facts: Mapping[str, Any],
    rule_id: str,
    status: str,
    severity: str,
    confidence: float,
    evidence: str,
    chain: List[Dict[str, Any]],
    location: str,
    uncertainty: str = "",
    matched: Sequence[str] = (),
    detection: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    card = RULE_CARDS[rule_id]
    if status not in {"confirmed", "warning"}:
        severity = "uncertain"
        confidence = min(confidence, 0.49) if status == "uncertain" else 0.0
    elif status == "warning":
        confidence = min(confidence, 0.69)
    matched_ids = list(dict.fromkeys([rule_id, *matched]))
    return {
        "risk_type": card["risk_type"],
        "rule_id": rule_id,
        "matched_rule_ids": matched_ids,
        "severity": severity,
        "confidence": round(max(0.0, min(1.0, confidence)), 3),
        "status": status,
        "evidence": evidence,
        "evidence_chain": chain,
        "location": location or "unknown",
        "uncertainty": uncertainty,
        "recommendation": card["recommendation"],
        "rule_ids": matched_ids,
        "needs_human_review": status == "uncertain",
        "source_image": str(facts.get("source_image") or ""),
        **_detection_fields(detection),
    }


def _review_opinion(review: Any, source: str, finding: Mapping[str, Any]) -> Dict[str, Any]:
    """读取审核意见；支持列表或 {local: [...], cloud: [...]} 两种结构。"""
    if not review:
        return {}
    rows: List[Dict[str, Any]] = []
    if isinstance(review, Mapping):
        raw = review.get(source)
        if isinstance(raw, Mapping):
            rows = [dict(raw)]
        elif isinstance(raw, list):
            rows = [dict(row) for row in raw if isinstance(row, Mapping)]
    elif isinstance(review, list):
        rows = [dict(row) for row in review if isinstance(row, Mapping)]
    for row in rows:
        row_source = _norm(row.get("source") or row.get("model") or source)
        if row_source != source:
            continue
        if row.get("risk_type") and row.get("risk_type") != finding.get("risk_type"):
            continue
        if row.get("location") and row.get("location") != finding.get("location"):
            continue
        verdict = _norm(row.get("verdict") or row.get("opinion"))
        if verdict in {"approve", "approved", "confirmed", "pass"}:
            verdict = "approve"
        elif verdict in {"reject", "rejected", "fail"}:
            verdict = "reject"
        else:
            verdict = "uncertain"
        return {**row, "verdict": verdict}
    return {"verdict": "uncertain", "reason": "审核 Agent 未给出对应意见", "source": source}


def _chain_score(finding: Mapping[str, Any]) -> float:
    chain = finding.get("evidence_chain") or []
    return min(1.0, len(chain) / 3.0) if isinstance(chain, list) else 0.0


def arbitrate_findings(
    local_findings: List[Dict[str, Any]],
    cloud_findings: List[Dict[str, Any]],
    *,
    review: Any = None,
    facts: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """调度 Agent 的最终仲裁接口。

    分工：risk_rules 产候选，审核 Agent 只提供 approve/reject/uncertain 及理由，
    本函数由调度 Agent 调用并做最终裁决。优先级：
    1. 结构化事实与规则卡状态；2. evidence_chain 完整度、事实置信度、排除条件；
    3. 模型专长加权只在双方都 confirmed 且接近时打破平局；
    4. 无法裁定必须 uncertain；5. arbitration 字段保留完整审计理由。
    """
    local = [copy.deepcopy(dict(row)) for row in local_findings if isinstance(row, Mapping)]
    cloud = [copy.deepcopy(dict(row)) for row in cloud_findings if isinstance(row, Mapping)]
    used_cloud: set[int] = set()
    out: List[Dict[str, Any]] = []

    def match(candidate: Mapping[str, Any]) -> Optional[int]:
        for idx, other in enumerate(cloud):
            if idx in used_cloud:
                continue
            if (candidate.get("risk_type"), candidate.get("location"), candidate.get("rule_id")) == (
                other.get("risk_type"), other.get("location"), other.get("rule_id")
            ):
                return idx
        for idx, other in enumerate(cloud):
            if idx in used_cloud:
                continue
            if (candidate.get("risk_type"), candidate.get("location")) == (
                other.get("risk_type"), other.get("location")
            ):
                return idx
        for idx, other in enumerate(cloud):
            if idx not in used_cloud and candidate.get("risk_type") == other.get("risk_type"):
                return idx
        return None

    def effective(finding: Mapping[str, Any], opinion: Mapping[str, Any]) -> str:
        status = str(finding.get("status") or "uncertain")
        if opinion.get("verdict") == "reject":
            return "rejected"
        if opinion.get("verdict") == "uncertain" and status == "confirmed":
            return "uncertain"
        return status

    def audit(selected: Dict[str, Any], reason: str, source: str,
              local_row: Optional[Dict[str, Any]], cloud_row: Optional[Dict[str, Any]],
              local_opinion: Dict[str, Any], cloud_opinion: Dict[str, Any]) -> Dict[str, Any]:
        selected["arbitration"] = {
            "reason": reason,
            "selected_source": source,
            "local_status": local_row.get("status") if local_row else None,
            "cloud_status": cloud_row.get("status") if cloud_row else None,
            "local_opinion": local_opinion,
            "cloud_opinion": cloud_opinion,
            "local_evidence_chain": local_row.get("evidence_chain", []) if local_row else [],
            "cloud_evidence_chain": cloud_row.get("evidence_chain", []) if cloud_row else [],
        }
        return selected

    for local_row in local:
        cloud_index = match(local_row)
        if cloud_index is None:
            opinion = _review_opinion(review, "local", local_row)
            status = effective(local_row, opinion)
            selected = copy.deepcopy(local_row)
            if status == "rejected":
                selected["status"], selected["severity"], selected["confidence"] = "rejected", "uncertain", 0.0
            elif status == "uncertain" and selected.get("status") == "confirmed":
                selected["status"], selected["severity"] = "uncertain", "uncertain"
                selected["confidence"] = min(float(selected.get("confidence") or 0.0), 0.49)
            out.append(audit(selected, "仅一侧规则候选，保留规则状态并附审核意见", "local",
                             local_row, None, opinion, {}))
            continue
        used_cloud.add(cloud_index)
        cloud_row = cloud[cloud_index]
        local_opinion = _review_opinion(review, "local", local_row)
        cloud_opinion = _review_opinion(review, "cloud", cloud_row)
        local_status = effective(local_row, local_opinion)
        cloud_status = effective(cloud_row, cloud_opinion)
        local_conf = float(local_row.get("confidence") or 0.0)
        cloud_conf = float(cloud_row.get("confidence") or 0.0)
        local_chain = _chain_score(local_row)
        cloud_chain = _chain_score(cloud_row)

        if local_status == "confirmed" and cloud_status == "confirmed":
            complex_scene = bool((facts or {}).get("scene_complexity") or (facts or {}).get("complex_scene"))
            local_score = local_conf + 0.1 * local_chain + (0.0 if complex_scene else 0.02)
            cloud_score = cloud_conf + 0.1 * cloud_chain + (0.04 if complex_scene else 0.0)
            if abs(local_score - cloud_score) < 0.05:
                selected = copy.deepcopy(local_row if local_conf >= cloud_conf else cloud_row)
                selected["status"], selected["severity"] = "uncertain", "uncertain"
                selected["confidence"] = 0.49
                selected["uncertainty"] = _join([
                    selected.get("uncertainty", ""),
                    "本地/云端均确认但证据强度接近，调度无法裁定",
                ])
                out.append(audit(selected, "双方 confirmed 但得分接近，保守降级", "none",
                                 local_row, cloud_row, local_opinion, cloud_opinion))
            else:
                source = "local" if local_score > cloud_score else "cloud"
                selected = copy.deepcopy(local_row if source == "local" else cloud_row)
                out.append(audit(selected, "双方 confirmed，按证据链、置信度和模型专长加权选定",
                                 source, local_row, cloud_row, local_opinion, cloud_opinion))
            continue

        confirmed_source = "local" if local_status == "confirmed" else "cloud" if cloud_status == "confirmed" else ""
        if confirmed_source:
            confirmed_row = local_row if confirmed_source == "local" else cloud_row
            confirmed_opinion = local_opinion if confirmed_source == "local" else cloud_opinion
            other_status = cloud_status if confirmed_source == "local" else local_status
            conf = local_conf if confirmed_source == "local" else cloud_conf
            chain = local_chain if confirmed_source == "local" else cloud_chain
            strong = conf >= 0.85 and chain >= 2 / 3 and confirmed_opinion.get("verdict") != "reject"
            if other_status == "rejected":
                strong = False
            if strong:
                selected = copy.deepcopy(confirmed_row)
                out.append(audit(selected, "一方 confirmed 且证据链完整、置信度高，审核未驳回",
                                 confirmed_source, local_row, cloud_row, local_opinion, cloud_opinion))
            else:
                selected = copy.deepcopy(confirmed_row)
                selected["status"], selected["severity"] = "uncertain", "uncertain"
                selected["confidence"] = min(conf, 0.49)
                selected["uncertainty"] = _join([
                    selected.get("uncertainty", ""),
                    "本地/云端结论冲突，规则事实或审核意见不足以支持 confirmed",
                ])
                out.append(audit(selected, "confirmed 与不确定/排除结论冲突，保守降级", "none",
                                 local_row, cloud_row, local_opinion, cloud_opinion))
            continue

        if local_status == "rejected" and cloud_status == "rejected":
            selected = copy.deepcopy(local_row)
            selected["status"], selected["severity"], selected["confidence"] = "rejected", "uncertain", 0.0
            out.append(audit(selected, "双方均命中排除条件或审核驳回", "none",
                             local_row, cloud_row, local_opinion, cloud_opinion))
        else:
            selected = copy.deepcopy(local_row if local_conf >= cloud_conf else cloud_row)
            selected["status"], selected["severity"] = "uncertain", "uncertain"
            selected["confidence"] = min(max(local_conf, cloud_conf), 0.49)
            selected["uncertainty"] = _join([
                selected.get("uncertainty", ""), "本地/云端均无足够 confirmed 证据",
            ])
            out.append(audit(selected, "双方均非 confirmed，保持 uncertain", "none",
                             local_row, cloud_row, local_opinion, cloud_opinion))

    for idx, cloud_row in enumerate(cloud):
        if idx in used_cloud:
            continue
        opinion = _review_opinion(review, "cloud", cloud_row)
        status = effective(cloud_row, opinion)
        selected = copy.deepcopy(cloud_row)
        if status == "rejected":
            selected["status"], selected["severity"], selected["confidence"] = "rejected", "uncertain", 0.0
        elif status == "uncertain" and selected.get("status") == "confirmed":
            selected["status"], selected["severity"] = "uncertain", "uncertain"
            selected["confidence"] = min(float(selected.get("confidence") or 0.0), 0.49)
        out.append(audit(selected, "仅一侧规则候选，保留规则状态并附审核意见", "cloud",
                         None, cloud_row, {}, opinion))
    return out


def _flammable_rule(
    facts: Mapping[str, Any],
    items: List[Dict[str, Any]],
    identities: Dict[str, Dict[str, Any]],
    relations: List[Dict[str, Any]],
    max_heat_distance_cm: float = MAX_HEAT_DISTANCE_CM,
    policy_params: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    rule_id = "RR-FLAMMABLE-HEAT-001"
    opts = policy_params or {}
    require_active_heat_source = opts.get("require_active_heat_source", True) is not False
    require_same_bench = opts.get("require_same_bench", True) is not False
    require_no_barrier = opts.get("require_no_barrier", True) is not False
    heats = [(idx, item) for idx, item in enumerate(items) if _is_heat(item)]
    specific_heats = [
        (idx, item) for idx, item in heats
        if _norm(item.get("id")) not in GENERIC_HEAT_IDS
        and _norm(item.get("name")) not in GENERIC_HEAT_IDS
    ]
    if specific_heats:
        merged_heats = []
        for idx, heat in specific_heats:
            if _heat_active(heat) is None:
                for generic_index, generic in heats:
                    if generic_index == idx or _norm(generic.get("id")) not in GENERIC_HEAT_IDS:
                        continue
                    same_name = (_norm(heat.get("name")) and _norm(heat.get("name")) == _norm(generic.get("name")))
                    same_location = (_norm(heat.get("location")) and _norm(heat.get("location")) == _norm(generic.get("location")))
                    if same_name or same_location:
                        heat = {**heat, "active": _heat_active(generic)}
                        break
            merged_heats.append((idx, heat))
        heats = merged_heats
    fuels = [
        (idx, item) for idx, item in enumerate(items)
        if not _is_heat(item) and (
            _is_reagent(item) or _is_combustible(item) or _norm(item.get("kind")) in {"liquid", "spill"}
        )
    ]
    for heat_index, heat in heats:
        heat_id = _item_id(heat, heat_index)
        active = _heat_active(heat)
        for fuel_index, fuel in fuels:
            fuel_id = _item_id(fuel, fuel_index)
            if heat_id == fuel_id:
                continue
            relation = _find_relation(relations, heat_id, fuel_id)
            if relation is None and len(heats) == 1:
                generic_matches = []
                for row in relations:
                    a = str(row.get("left_id") or row.get("a") or "")
                    b = str(row.get("right_id") or row.get("b") or "")
                    other = b if a == fuel_id else a if b == fuel_id else ""
                    if other in GENERIC_HEAT_IDS:
                        generic_matches.append(row)
                relation = max(generic_matches, key=_relation_score) if generic_matches else None
            if relation is None:
                if fuel.get("near_heat") is not True:
                    continue
                relation = {
                    key: fuel.get(key) for key in (
                        "distance_cm", "distance_verified", "same_surface", "protective_barrier",
                        "touching", "directly_adjacent", "confidence",
                    )
                }
            location = _location(fuel, _location(heat))
            distance = _number(relation.get("distance_cm"))
            touching = any(relation.get(key) is True for key in ("touching", "directly_adjacent"))
            effective_distance = 0 if touching and distance is None else distance
            distance_verified = _distance_verified(relation) or touching
            protective_barrier = relation.get("protective_barrier")
            if touching and protective_barrier is None:
                protective_barrier = False
            pixel_adjacency_gap = None
            if (
                not touching and not _distance_verified(relation)
                and distance is None
                and (not require_same_bench or relation.get("same_surface") is not False)
                and (not require_no_barrier or relation.get("protective_barrier") is not True)
            ):
                # 像素级紧邻兜底：关系事实缺少可靠距离，但两侧归一化框几乎贴合时，
                # 把图像平面紧邻当作"直接相邻"的空间证据；身份/active 门槛不变。
                pixel_adjacency_gap = _bbox_adjacency_gap(heat, fuel)
                if pixel_adjacency_gap is not None:
                    touching = True
                    effective_distance = 0
                    distance_verified = True
                    if protective_barrier is None:
                        protective_barrier = False
            chain = [
                _fact("热源", heat, {"name": heat.get("name"), "active": active}),
                _fact("候选易燃物", fuel, {"name": fuel.get("name"), "kind": fuel.get("kind")}),
                _fact("距离与空间关系", relation, {
                    "distance_cm": effective_distance,
                    "distance_verified": distance_verified,
                    "same_surface": relation.get("same_surface"),
                    "protective_barrier": protective_barrier,
                    "touching": relation.get("touching"),
                    "directly_adjacent": relation.get("directly_adjacent"),
                    "contact_inferred_distance": touching and distance is None,
                    "pixel_adjacency_gap": pixel_adjacency_gap,
                }),
            ]
            identity = identities[fuel_id]
            chain.append(_fact("化学身份", fuel, {
                "name": identity["name"], "hazard_class": identity["hazard_class"],
                "source": identity["source"], "verified": identity["verified"],
            }))
            confidence = min(
                _confidence(heat, 0.0), _confidence(fuel, 0.0),
                identity["confidence"], _confidence(relation, 1.0),
            )

            def emit(status: str, severity: str, evidence: str, uncertainty: str = "") -> None:
                out.append(_make_finding(
                    facts, rule_id, status, severity, confidence, evidence, chain,
                    location, uncertainty, detection=fuel,
                ))

            if active is False and require_active_heat_source:
                emit("rejected", "uncertain", "热源明确未工作，不构成加热附近的火灾风险")
                continue
            if (
                fuel.get("being_heated") is True
                and fuel.get("reaction_vessel") is True
                and not any(fuel.get(key) is True for key in ("open", "spilled", "stock_container"))
            ):
                emit("rejected", "uncertain", "该容器是正常加热的反应容器，未发现独立燃料或洒漏")
                continue
            if require_same_bench and relation.get("same_surface") is False:
                emit("rejected", "uncertain", "热源与候选易燃物明确不在同一台面")
                continue
            if require_no_barrier and relation.get("protective_barrier") is True:
                emit("rejected", "uncertain", "两者之间存在有效防火隔挡")
                continue
            distance_ok = distance_verified and (
                (effective_distance is not None and effective_distance >= 0)
                or (effective_distance is None and touching)
            )
            if distance_ok and effective_distance is not None and effective_distance > max_heat_distance_cm:
                emit("rejected", "uncertain", f"可靠距离 {effective_distance:g} cm 超过 {max_heat_distance_cm:g} cm 阈值")
                continue
            if identity["verified"] and identity["hazard_class"] and identity["hazard_class"] not in COMBUSTIBLE_HAZARDS:
                emit("rejected", "uncertain", f"已确认危害类别为 {identity['hazard_class']}，不是易燃/可燃物")
                continue

            missing: List[str] = []
            if require_active_heat_source and active is not True:
                missing.append("热源是否正在工作未知")
            if not distance_ok:
                missing.append("缺少可靠的非负距离")
            if require_same_bench and relation.get("same_surface") is not True:
                missing.append("是否同一台面未知")
            if require_no_barrier and protective_barrier is not False:
                missing.append("是否存在有效防火隔挡未知")
            if not identity["verified"] or identity["hazard_class"] not in COMBUSTIBLE_HAZARDS:
                missing.append(identity["uncertainty"] or "未确认该物品为易燃/可燃物")
            if not _enough(confidence):
                missing.append(f"关键事实置信度 {confidence:.2f} 低于 {MIN_FACT_CONFIDENCE:.2f}")
            if missing:
                emit("uncertain", "uncertain", "具备热源与候选物品的关系线索，但关键事实不足", _join(missing))
                continue
            distance_text = ("直接接触/紧贴" if touching and distance is None
                             else f"{effective_distance:g} cm" if effective_distance is not None
                             else "直接接触/紧贴")
            if pixel_adjacency_gap is not None:
                distance_text += f"（像素级紧邻，框间隙约 {pixel_adjacency_gap:.0%}）"
            heat_text = ("工作中的" if active is True else "") + str(heat.get("name") or "热源")
            relation_text = ""
            if require_same_bench:
                relation_text += "，同台面"
            if require_no_barrier:
                relation_text += "且无有效防火隔挡"
            emit(
                "confirmed", "high",
                f"{heat_text}与已确认易燃/可燃物{identity['name'] or fuel.get('name')}"
                f"相距 {distance_text}{relation_text}",
            )

    return out


def _food_rule(facts: Mapping[str, Any], items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    zones = facts.get("zones") or {}
    if not isinstance(zones, Mapping):
        raise TypeError("facts['zones'] 必须是对象")
    for idx, item in enumerate(items):
        if not _is_food(item):
            continue
        zone = _zone_for(item, facts, zones)
        chain = [
            _fact("食品或饮料", item, {"name": item.get("name"), "kind": item.get("kind")}),
            _fact("所在区域", {"source": item.get("zone_source") or "structured_fact"}, zone),
        ]
        confidence = _confidence(item, 0.0)
        location = _location(item)

        def emit(status: str, severity: str, evidence: str, uncertainty: str = "") -> None:
            out.append(_make_finding(
                facts, "RR-FOOD-LAB-001", status, severity, confidence,
                evidence, chain, location, uncertainty, detection=item,
            ))

        if item.get("non_consumable") is True:
            emit("rejected", "uncertain", "该物品明确为非食用实验样品，不属于食品饮料风险")
            continue
        if zone in NON_LAB_ZONES:
            emit("rejected", "uncertain", f"食品饮料位于非实验区域（{zone}），不构成实验区违规")
            continue
        if zone not in LAB_ZONES:
            emit("uncertain", "uncertain", "已看到食品饮料，但无法确认其位于实验区", "缺少可靠区域事实")
            continue
        if not _enough(confidence):
            emit("uncertain", "uncertain", "食品饮料识别置信度不足", f"置信度 {confidence:.2f} 低于阈值")
            continue
        severity = "low" if item.get("sealed") is True else "medium"
        emit("confirmed", severity, f"实验区（{zone}）内出现{item.get('name') or '食品/饮料'}")

    return out


def _ppe_rows(facts: Mapping[str, Any]) -> List[Dict[str, Any]]:
    rows = _rows(facts, "ppe_checks")
    if "ppe_precheck" in facts:
        raw = facts.get("ppe_precheck")
        if isinstance(raw, Mapping):
            raw = raw.get("people", [])
        rows.extend(_rows({"ppe_precheck": raw}, "ppe_precheck"))
    # Both structures are accepted; when a caller supplies the same person in
    # both, evaluate them once (prefer the explicit ppe_checks row, which comes
    # first).  Dedupe by person_id/id, otherwise by identical payload.
    def _completeness(row: Mapping[str, Any]) -> int:
        score = 2 if row.get("visible") is True else 0
        score += sum(1 for k in ("face_visible", "hands_visible", "body_visible") if row.get(k) is True)
        score += sum(1 for k in ("goggles", "gloves", "coat") if isinstance(row.get(k), bool))
        score += 1 if (row.get("chemical_handling") is True or row.get("task_type")) else 0
        score += 1 if row.get("confidence") is not None else 0
        return score

    deduped: List[Dict[str, Any]] = []
    seen_person_ids: Dict[str, int] = {}
    seen_payloads: set[str] = set()
    for row in rows:
        person_id = row.get("person_id") or row.get("id")
        if person_id is not None and str(person_id).strip():
            key = str(person_id).strip()
            if key in seen_person_ids:
                # R2-SRC-RULES-09：不能无条件首行获胜；用更完整/更可信的那一行。
                idx = seen_person_ids[key]
                if _completeness(row) > _completeness(deduped[idx]):
                    deduped[idx] = row
                continue
            seen_person_ids[key] = len(deduped)
        else:
            payload = repr(sorted((str(key), repr(value)) for key, value in row.items()))
            if payload in seen_payloads:
                continue
            seen_payloads.add(payload)
        deduped.append(row)
    return deduped


def _precheck_trusted(source: str, check_type: str, trusted_sources: set[str]) -> bool:
    # 专用列表本身是结构化事实；若显式标了通用 VLM 来源，则必须有专用 check_type。
    return not source or source in trusted_sources or check_type in {"ppe", "label", "reagent"}


def _ppe_state(person: Mapping[str, Any], key: str) -> Optional[bool]:
    if person.get("visible") is False:
        return None
    visibility_key = {"goggles": "face_visible", "gloves": "hands_visible", "coat": "body_visible"}[key]
    specific_visible = person.get(visibility_key)
    if specific_visible is False:
        return None
    if person.get("visible") is not True and specific_visible is not True:
        return None
    value = person.get(key)
    return value if isinstance(value, bool) else None


def _ppe_task_context(person: Mapping[str, Any], facts: Mapping[str, Any]) -> str:
    if person.get("chemical_handling") is True:
        return "chemical"
    task_type = _norm(person.get("task_type") or person.get("activity"))
    if task_type in NON_CHEMICAL_TASK_TYPES:
        return "nonchemical"
    text = _norm(" ".join(str(person.get(key) or "") for key in ("location", "evidence", "observation", "activity")))
    scene = _norm(facts.get("scene_description"))
    items = _norm(" ".join(
        str(row.get(key) or "") for row in facts.get("items") or []
        for key in ("name", "evidence", "observation", "location")
    ))
    action_cues = (
        "倾倒", "移液枪进行操作", "手持移液", "移液操作", "滴定", "加热", "搅拌",
        "化学反应", "溶剂操作", "试剂操作", "手部操作", "操作器皿", "操作玻璃器皿",
    )
    if any(cue in text for cue in ("记录", "笔记", "显微镜", "讨论", "观察")) and not any(
        cue in text for cue in action_cues
    ):
        return "nonchemical"
    if any(cue in text for cue in action_cues):
        return "chemical"
    if any(cue in scene for cue in action_cues):
        return "chemical"
    if any(cue in items for cue in action_cues):
        return "chemical"
    if task_type in CHEMICAL_TASK_TYPES:
        return "chemical"
    return "unknown"


def _ppe_rule(facts: Mapping[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    labels = {"goggles": "护目镜", "gloves": "手套", "coat": "实验服"}
    for idx, person in enumerate(_ppe_rows(facts), 1):
        states = {key: _ppe_state(person, key) for key in labels}
        missing = [key for key, value in states.items() if value is False]
        unknown = [key for key, value in states.items() if value is None]
        confidence = _confidence(person, 1.0)
        source = _source(person)
        check_type = _norm(person.get("check_type"))
        trusted = _precheck_trusted(source, check_type, TRUSTED_PPE_SOURCES)
        task_context = _ppe_task_context(person, facts)
        # R2-SRC-RULES-10：_ppe_task_context 已从证据推断出 chemical 时必须统一使用它。
        active_chemical = (person.get("chemical_handling") is True
                           or _norm(person.get("task_type")) in CHEMICAL_TASK_TYPES
                           or task_context == "chemical")
        zones = facts.get("zones") if isinstance(facts.get("zones"), Mapping) else {}
        person_zone = _zone_for(person, facts, zones)
        chain = [_fact("逐人 PPE 预检查", person, {
            "source": source, "check_type": check_type,
            "visible": person.get("visible"), "face_visible": person.get("face_visible"),
            "hands_visible": person.get("hands_visible"), "body_visible": person.get("body_visible"),
            **states,
        }), _fact("任务上下文", person, {
            "task_type": person.get("task_type"), "chemical_handling": person.get("chemical_handling"),
            "context": task_context, "zone": person_zone or "unknown",
        })]
        location = _location(person, f"第 {idx} 人")
        if not missing and not unknown:
            continue
        if not trusted:
            status, severity = "uncertain", "uncertain"
            evidence = "PPE 结论不是逐人专用预检查，不能确认缺失"
            uncertainty = "需要 visible、身体部位可见性和 PPE 布尔值，不接受自由文本 VLM 结论"
        elif not _enough(confidence):
            status, severity = "uncertain", "uncertain"
            evidence = "PPE 预检查置信度不足，不能确认缺失"
            uncertainty = f"置信度 {confidence:.2f} 低于阈值"
        elif person_zone in NON_LAB_ZONES:
            status, severity = "rejected", "uncertain"
            evidence = "人员明确位于非实验区域，不按实验室 PPE 缺失上报"
            uncertainty = ""
        elif states["goggles"] is False and (
            person_zone in LAB_ZONES or task_context == "chemical"
        ):
            goggles_only = missing == ["goggles"]
            severity = "high" if active_chemical and any(
                key in missing for key in ("goggles", "gloves")
            ) else ("low" if goggles_only else "medium")
            status = "confirmed" if active_chemical else ("warning" if goggles_only else "uncertain")
            if not active_chemical and not goggles_only and states["coat"] is False and person_zone in LAB_ZONES:
                status, severity = "confirmed", "medium"
            if status == "uncertain":
                severity = "uncertain"
            evidence = ("警告：" if severity == "low" else "") + f"第 {idx} 人清晰可见，实验区内未戴护目镜"
            if len(missing) > 1:
                evidence += "，且未戴" + "、".join(labels[key] for key in missing if key != "goggles")
            uncertainty = ""
            if unknown:
                uncertainty = "其余 PPE 项看不清：" + "、".join(labels[key] for key in unknown)
        elif states["coat"] is False and person_zone in LAB_ZONES:
            status = "confirmed"
            severity = "medium"
            evidence = f"第 {idx} 人清晰可见，实验区内未穿实验服"
            uncertainty = ""
            if unknown:
                uncertainty = "其余 PPE 项看不清：" + "、".join(labels[key] for key in unknown)
        elif task_context == "nonchemical":
            status, severity = "rejected", "uncertain"
            evidence = "当前任务为记录、显微镜观察或讨论等非化学操作，不按化学操作 PPE 缺失上报"
            uncertainty = ""
        elif task_context == "unknown":
            status, severity = "uncertain", "uncertain"
            evidence = "PPE 有缺失线索，但任务上下文或实验区上下文未知，不能确认必需 PPE"
            uncertainty = "需要明确 chemical_handling、非化学任务类型或实验区事实"
        elif missing and active_chemical:
            status = "confirmed"
            severity = "high" if active_chemical and any(
                key in missing for key in ("goggles", "gloves")
            ) else "medium"
            evidence = f"第 {idx} 人清晰可见，未戴" + "、".join(labels[key] for key in missing)
            uncertainty = ""
            if unknown:
                uncertainty = "其余 PPE 项看不清：" + "、".join(labels[key] for key in unknown)
        elif missing:
            status, severity = "uncertain", "uncertain"
            evidence = "PPE 有缺失线索，但未明确正在操作化学品，不能确认必需 PPE"
            uncertainty = "需要明确 chemical_handling 或化学任务类型"
        else:
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人可见，但部分 PPE 无法辨认"
            uncertainty = "未知项：" + "、".join(labels[key] for key in unknown)
        out.append(_make_finding(
            facts, "RR-PPE-MISSING-001", status, severity, confidence,
            evidence, chain, location, uncertainty, detection=person,
        ))
    return out


def _reagent_rule(
    facts: Mapping[str, Any],
    items: List[Dict[str, Any]],
    identities: Dict[str, Dict[str, Any]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    foods = [(idx, item) for idx, item in enumerate(items) if _is_food(item)]
    for idx, item in enumerate(items):
        if not _is_reagent(item) or _is_heat(item):
            continue
        item_id = _item_id(item, idx)
        identity = identities[item_id]
        confidence = _confidence(item, 0.0)
        state_confidence = _confidence({"confidence": item.get("reagent_check_confidence")}, confidence)
        state_source = str(item.get("reagent_check_source") or _source(item))
        state_type = _norm(item.get("reagent_check_type"))
        state_trusted = _precheck_trusted(state_source, state_type, TRUSTED_REAGENT_STATE_SOURCES)
        candidates: List[Dict[str, Any]] = []

        def add(
            rule_id: str, status: str, severity: str, evidence: str,
            chain: List[Dict[str, Any]], uncertainty: str = "", conf: float = confidence,
            audit: Optional[Dict[str, Any]] = None,
        ) -> None:
            candidate = {
                "rule_id": rule_id, "status": status, "severity": severity,
                "confidence": conf, "evidence": evidence, "chain": chain,
                "uncertainty": uncertainty,
            }
            if audit:
                candidate["audit"] = audit
            candidates.append(candidate)

        def emit_candidates() -> None:
            if not candidates:
                return
            confirmed = [candidate for candidate in candidates if candidate["status"] == "confirmed"]
            uncertain = [candidate for candidate in candidates if candidate["status"] == "uncertain"]
            rejected = [candidate for candidate in candidates if candidate["status"] == "rejected"]
            selected_group = confirmed or uncertain or rejected
            primary = min(selected_group, key=lambda candidate: SEVERITY_RANK[candidate["severity"]])
            status = primary["status"]
            severity = primary["severity"] if status == "confirmed" else "uncertain"
            conf = min(candidate["confidence"] for candidate in selected_group)
            evidence = _join(candidate["evidence"] for candidate in selected_group)
            uncertainty = _join(candidate["uncertainty"] for candidate in candidates if candidate["status"] != "confirmed")
            chain = [entry for candidate in selected_group for entry in candidate["chain"]]
            matched = [candidate["rule_id"] for candidate in candidates]
            finding = _make_finding(
                facts, primary["rule_id"], status, severity, conf, evidence, chain,
                _location(item), uncertainty, matched, detection=item,
            )
            # shelf 快通道审计：仅在最终输出的 primary 就是那次“可见区域例外 confirmed”时
            # 附加顶层审计字段（不改变 status/severity/confidence/evidence）。
            audit = primary.get("audit")
            if status == "confirmed" and isinstance(audit, dict):
                finding.update(audit)
            out.append(finding)

        label_keys = (
            "label_status", "label_check_complete", "label_region_visible",
            "all_sides_checked", "label_text", "ghs_visible", "ocr_complete",
        )
        if any(key in item for key in label_keys):
            label_status = _norm(item.get("label_status"))
            label_status = {
                "missing/detached": "missing", "detached/missing": "missing",
                "present/readable": "present", "readable/present": "present",
            }.get(label_status, label_status)
            raw_label_text = str(item.get("label_text") or "").strip()
            label_text = _readable_label_text(raw_label_text)
            label_surface_text = _norm(" ".join(str(item.get(key) or "") for key in (
                "name", "evidence", "observation",
            )) + " " + raw_label_text)
            if label_status in {"present", "readable", "clear"} and raw_label_text and not label_text:
                label_status = "illegible"
            checked = item.get("label_check_complete") is True or item.get("all_sides_checked") is True
            label_region_visible = item.get("label_region_visible") is True
            ghs_visible = item.get("ghs_visible")
            label_confidence = _confidence({"confidence": item.get("label_check_confidence")}, confidence)
            label_source = str(item.get("label_check_source") or _source(item))
            label_type = _norm(item.get("label_check_type"))
            label_trusted = _precheck_trusted(label_source, label_type, TRUSTED_LABEL_SOURCES)
            label_row = {"source": label_source, "check_type": label_type}
            chain = [_fact("容器", item, {"name": item.get("name"), "location": item.get("location")}),
                     _fact("逐容器标签预检查", label_row, {
                         "label_status": label_status, "label_check_complete": checked,
                          "label_region_visible": label_region_visible,
                         "label_text": label_text, "ghs_visible": ghs_visible,
                         "ocr_complete": item.get("ocr_complete"), "confidence": label_confidence,
                     })]

            def add_label(
                status: str, severity: str, evidence: str, uncertainty: str = "",
                audit: Optional[Dict[str, Any]] = None,
            ) -> None:
                if status == "confirmed" and "未确认" in _norm(item.get("name")):
                    narrow_exempt = (
                        _unconfirmed_label_exemption_enabled()
                        and label_source == "label_precheck"
                        and label_trusted
                        and checked
                        and label_region_visible
                        and ghs_visible is False
                        and _enough(label_confidence)
                        and _reagent_container_evidence(item)
                        and not _fuel_like_container(item)
                    )
                    if not narrow_exempt:
                        status = "uncertain"
                        severity = "uncertain"
                        evidence = "容器试剂身份未确认，不能确认标签管理风险"
                        uncertainty = "需要明确化学试剂身份或危险类别事实"
                label_chain = list(chain)
                if audit and status == "confirmed":
                    label_chain.append(audit["chain_entry"])
                add("RR-REAGENT-LABEL-001", status, severity, evidence, label_chain,
                    uncertainty, label_confidence,
                    audit=(audit["fields"] if audit and status == "confirmed" else None))

            if label_status in {"present", "readable", "clear"} or (not label_status and label_text):
                pass
            elif label_status == "conflict" or item.get("label_check_conflict") is True:
                add_label("uncertain", "uncertain", "同一容器的标签预检查结果互相冲突，不能确认标签问题",
                          "present/readable 与 missing/detached/illegible 冲突，需二次复核")
            elif not label_trusted:
                add_label("uncertain", "uncertain", "标签状态来自通用 VLM 或非专用预检查，不能确认标签问题",
                          "需要逐容器 label_precheck，不接受自由文本结论")
            elif not _enough(label_confidence):
                add_label("uncertain", "uncertain", "标签预检查置信度不足，不能确认标签问题",
                          f"置信度 {label_confidence:.2f} 低于阈值")
            elif label_status in {"missing", "detached"}:
                if label_text or ghs_visible is True:
                    add_label("uncertain", "uncertain", "标签缺失声明与可见标签/GHS 事实冲突",
                              "不能确认无标签")
                elif not label_region_visible and facts.get("reagent_rechecked") is not True:
                    add_label("uncertain", "uncertain", "标签区域不可见或未确认，不能据容器整体外观认定无标签",
                              "需要标签区域可见或二次裁剪复核")
                elif label_region_visible and ghs_visible is False and label_confidence >= 0.9 and item.get("placement") == "shelf":
                    shelf_evidence = "逐容器预检查确认试剂容器标签缺失/脱落，标签区域可见、无 GHS 反证，且可见区域证据充分"
                    if not checked:
                        # 只有“规范化 checked=false”才命中审计例外；checked=true 走普通 confirmed，不加标记。
                        orphan = bool(item.get("_orphan_adopted"))
                        linkage = "orphan_adopted" if orphan else "attached_item"
                        precheck_item_id = str(item.get("_label_precheck_item_id") or item_id)
                        linked_item_id: Optional[str] = None if orphan else item_id
                        fastpath_audit = {
                            "fields": {
                                "fastpath": "shelf_visible_region",
                                "label_check_complete": False,
                                "needs_human_review": True,
                                "human_review_reason": "shelf_fastpath_incomplete_label_check",
                                "human_review_prompt": "该 confirmed 使用 shelf 可见区域例外，标签检查不完整。请核对可见标签/GHS 证据、预检行与容器的 attached/orphan 挂接，并检查真实机理是否为分类存放/混放；此人审标记不改变本次 confirmed。",
                                "evidence_caveat": "visible_region_only_not_full_label_or_storage_mechanism_proof",
                            },
                            "chain_entry": {
                                "fact": "shelf 快通道审计",
                                "source": "deterministic_rules",
                                "value": {
                                    "fastpath": "shelf_visible_region",
                                    "label_check_complete": False,
                                    "placement": "shelf",
                                    "label_region_visible": True,
                                    "ghs_visible": False,
                                    "label_confidence": label_confidence,
                                    "linkage": linkage,
                                    "precheck_item_id": precheck_item_id,
                                    "linked_item_id": linked_item_id,
                                    "review_required": True,
                                    "decision_effect": "audit_only",
                                },
                            },
                        }
                        add_label("confirmed", "medium", shelf_evidence, audit=fastpath_audit)
                    else:
                        add_label("confirmed", "medium", shelf_evidence)
                elif checked and ghs_visible is False and (
                    label_region_visible or facts.get("reagent_rechecked") is True
                ):
                    add_label("confirmed", "medium",
                               "逐容器预检查确认试剂容器标签缺失/脱落，检查完整、无 GHS 反证，且已完成标签区域可见性复核")
                else:
                    add_label("uncertain", "uncertain",
                              "有标签缺失线索，但标签检查或 GHS 可见性事实不完整",
                              "缺少完整标签检查或 GHS 可见性事实")
            elif label_status in {"illegible", "unreadable"}:
                if label_text:
                    add_label("uncertain", "uncertain", "标签状态为无法辨认，但同时存在可读标签文本",
                              "标签事实冲突")
                elif not any(cue in label_surface_text for cue in ("标签", "标贴", "字样", "字迹", "印刷")):
                    add_label("uncertain", "uncertain", "没有可见标签或字迹证据，不能据容器外观认定标签无法辨认",
                              "需要标签/字迹的可见证据或二次裁剪复核")
                elif not label_region_visible:
                    add_label("uncertain", "uncertain", "标签区域不可见或未确认，不能认定字迹无法辨认",
                              "需要标签区域可见或二次裁剪复核")
                elif checked:
                    add_label("confirmed", "medium",
                              "逐容器预检查确认试剂容器标签无法辨认，且标签区域可见、检查完整")
                else:
                    add_label("uncertain", "uncertain", "标签可能无法辨认，但检查不完整",
                              "缺少完整标签检查")
            elif label_status in {"back_facing", "back", "unknown", "unclear", ""}:
                if ghs_visible is True:
                    if label_status in {"back_facing", "back"}:
                        add_label("rejected", "uncertain",
                                  "标签背向但 GHS 标识可见，不能认定为无标签")
                else:
                    add_label("uncertain", "uncertain", "标签状态未知，且没有可见 GHS/可读标签证据",
                              "缺少标签正面或完整检查事实")

        open_state = item.get("open")
        if open_state is None:
            open_state = {"open": True, "closed": False}.get(_norm(item.get("container_state")))
        if item.get("reagent_open_state_conflict"):
            conflict_chain = [_fact("试剂容器状态预检查",
                                    {"source": state_source, "check_type": state_type}, {
                                        "conflict": item.get("reagent_open_state_conflict"),
                                        "confidence": state_confidence,
                                    })]
            add("RR-REAGENT-OPEN-001", "uncertain", "uncertain",
                "同一容器的多条试剂预检查对开闭状态给出矛盾事实", conflict_chain,
                "open/sealed/container_state 预检查冲突", state_confidence)
        elif open_state is True or item.get("sealed") is False:
            if "未确认" in _norm(item.get("name")):
                add("RR-REAGENT-OPEN-001", "uncertain", "uncertain",
                    "容器试剂身份未确认，不能确认敞口风险", chain,
                    "需要明确化学试剂身份", state_confidence)
                emit_candidates()
                continue
            hazard = identity["hazard_class"]
            severity = "high" if hazard in ACUTE_HAZARDS and item.get("near_people") is True else "medium"
            state_row = {"source": state_source, "check_type": state_type}
            chain = [_fact("试剂容器状态预检查", state_row, {
                "name": item.get("name"), "open": open_state, "sealed": item.get("sealed"),
                "confidence": state_confidence,
            }), _fact("危害类别", item, {"hazard_class": hazard, "verified": identity["verified"]})]
            if not state_trusted:
                add("RR-REAGENT-OPEN-001", "uncertain", "uncertain",
                    "容器开闭状态不是专用试剂预检查事实", chain,
                    "需要逐容器 reagent_precheck", state_confidence)
            elif not _enough(state_confidence):
                add("RR-REAGENT-OPEN-001", "uncertain", "uncertain",
                    "容器开闭预检查置信度不足", chain, "置信度不足", state_confidence)
            else:
                add("RR-REAGENT-OPEN-001", "confirmed", severity,
                    "逐容器预检查确认试剂容器敞口未封", chain, conf=state_confidence)

        placement = _norm(item.get("placement"))
        if item.get("on_floor") is True or item.get("in_aisle") is True or placement in {"floor", "aisle", "walkway"}:
            severity = "high" if item.get("blocks_path") is True or item.get("blocks_exit") is True else "medium"
            path_location = (
                item.get("in_aisle") is True or item.get("blocks_path") is True
                or item.get("blocks_exit") is True or placement in {"aisle", "walkway"}
            )
            state_row = {"source": state_source, "check_type": state_type}
            chain = [_fact("试剂位置预检查", state_row, {
                "placement": placement, "on_floor": item.get("on_floor"),
                "in_aisle": item.get("in_aisle"), "blocks_path": item.get("blocks_path"),
                "blocks_exit": item.get("blocks_exit"), "confidence": state_confidence,
            })]
            if not state_trusted:
                add("RR-REAGENT-PLACEMENT-001", "uncertain", "uncertain",
                    "试剂位置不是专用试剂预检查事实", chain,
                    "需要逐容器 reagent_precheck", state_confidence)
            elif not _enough(state_confidence):
                add("RR-REAGENT-PLACEMENT-001", "uncertain", "uncertain",
                    "试剂位置预检查置信度不足", chain, "置信度不足", state_confidence)
            elif not path_location:
                add("RR-REAGENT-PLACEMENT-001", "uncertain", "uncertain",
                    "试剂仅放置于地面，未确认侵入通道或出口", chain,
                    "地面放置不等于通道阻塞，需要 in_aisle/blocks_path/blocks_exit 证据", state_confidence)
            else:
                add("RR-REAGENT-PLACEMENT-001", "confirmed", severity,
                    "逐容器预检查确认试剂放置于地面或通道", chain, conf=state_confidence)

        storage = str(item.get("storage") or "").strip()
        for food_index, food in foods:
            relation = _find_relation(relations, item_id, _item_id(food, food_index))
            same_storage = relation.get("same_storage") if relation else None
            food_storage = str(food.get("storage") or "").strip()
            if same_storage is None and storage and food_storage:
                same_storage = storage == food_storage
            if same_storage is not True:
                continue
            conf = min(confidence, _confidence(food, 0.0), _confidence(relation or {}, 1.0))
            chain = [_fact("试剂", item, {"name": item.get("name"), "storage": storage}),
                     _fact("食品饮料", food, {"name": food.get("name"), "storage": food_storage}),
                     _fact("同柜关系", relation or {}, {"same_storage": same_storage})]
            if not _enough(conf):
                add("RR-REAGENT-COSTORAGE-001", "uncertain", "uncertain",
                    "试剂与食品饮料可能同柜，但置信度不足", chain, "置信度不足", conf)
            else:
                add("RR-REAGENT-COSTORAGE-001", "confirmed", "medium",
                    "试剂与食品饮料明确同柜混放", chain, conf=conf)

        emit_candidates()
    return out


def _package_rule(facts: Mapping[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in _rows(facts, "package_checks"):
        confidence = _confidence(row, 0.0)
        chain = [_fact("包装完整性检查", row, dict(row))]
        intact = row.get("packaging_intact")
        exposed = row.get("contents_exposed") is True or row.get("sterile_barrier_broken") is True
        trusted = _source(row) in TRUSTED_PACKAGE_SOURCES
        if intact is True and exposed:
            status, severity, evidence, uncertainty = "uncertain", "uncertain", "包装完整性与内容物暴露/屏障破损事实矛盾", "包装事实冲突"
        elif intact is False and exposed and _enough(confidence) and trusted:
            status, severity, evidence, uncertainty = "confirmed", "medium", "包装破损且无菌屏障破坏或内容物暴露", ""
        elif intact is False and exposed:
            status, severity, evidence, uncertainty = "uncertain", "uncertain", "包装可能破损并暴露内容物，但来源或置信度不足", "来源或置信度不足"
        elif intact is True:
            status, severity, evidence, uncertainty = "rejected", "uncertain", "包装完整", ""
        else:
            status, severity, evidence, uncertainty = "uncertain", "uncertain", "包装完整性或内容物暴露状态不明", "缺少可靠包装完整性事实"
        out.append(_make_finding(
            facts, "RR-PACKAGE-DAMAGE-001", status, severity, confidence,
            evidence, chain, _location(row), uncertainty, detection=row,
        ))
    return out


def _container_rule(
    facts: Mapping[str, Any],
    policy_params: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    opts = policy_params or {}
    bulge_counts = opts.get("obvious_bulge_counts", True) is not False
    deformation_counts = opts.get("severe_deformation_counts", True) is not False
    for row in _rows(facts, "container_checks"):
        confidence = _confidence(row, 0.0)
        chain = [_fact("容器状态检查", row, dict(row))]
        bulging = row.get("bulging")
        deformed = row.get("deformed")
        ignored_abnormal = (
            (bulging is True and not bulge_counts)
            or (deformed is True and not deformation_counts)
        )
        abnormal = (
            (bulging is True and bulge_counts)
            or (deformed is True and deformation_counts)
        )
        normal = bulging is False and deformed is False
        trusted = _source(row) in TRUSTED_CONTAINER_SOURCES
        if abnormal and _enough(confidence) and trusted:
            status, severity, evidence, uncertainty = "confirmed", "high", "容器明确鼓胀或严重变形", ""
        elif abnormal:
            status, severity, evidence, uncertainty = "uncertain", "uncertain", "容器可能鼓胀或变形，但来源或置信度不足", "来源或置信度不足"
        elif normal:
            status, severity, evidence, uncertainty = "rejected", "uncertain", "容器形状正常", ""
        elif ignored_abnormal:
            status, severity, evidence, uncertainty = "rejected", "uncertain", "当前风险口径不把该鼓胀/变形计入容器风险", ""
        else:
            status, severity, evidence, uncertainty = "uncertain", "uncertain", "容器是否鼓胀或变形不明", "缺少可靠容器状态事实"
        out.append(_make_finding(
            facts, "RR-CONTAINER-BULGING-001", status, severity, confidence,
            evidence, chain, _location(row), uncertainty, detection=row,
        ))
    return out


def _spill_rule(
    facts: Mapping[str, Any],
    items: List[Dict[str, Any]],
    policy_params: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    opts = policy_params or {}
    visible_liquid_counts = opts.get("visible_liquid_or_leak_counts", True) is not False
    blocks_route_counts = opts.get("blocks_aisle_or_exit_counts", True) is not False
    observations: List[Dict[str, Any]] = []
    for key in ("spills", "obstructions"):
        observations.extend(_rows(facts, key))
    observations.extend(
        row for row in items
        if _norm(row.get("kind")) in (SPILL_KINDS - {"liquid"}) | OBSTRUCTION_KINDS
        or any(key in row for key in ("liquid_visible", "bounded", "reflection_only"))
    )
    context_text = _norm(str(facts.get("scene_description") or "") + " " + " ".join(
        str(row.get(key) or "") for row in items
        for key in ("id", "name", "kind", "evidence", "observation", "location")
    ))
    seen: set[str] = set()
    for row in observations:
        explicit_id = row.get("id") or row.get("item_id")
        if explicit_id is not None:
            if str(explicit_id) in seen:
                continue
            seen.add(str(explicit_id))
        kind = _norm(row.get("kind") or row.get("type"))
        if kind in OBSTRUCTION_KINDS or "obstructs" in row:
            rule_id = "RR-SPILL-OBSTRUCTION-001"
        elif kind in SPILL_KINDS or any(
            key in row for key in ("liquid_visible", "bounded", "reflection_only")
        ):
            rule_id = "RR-SPILL-LIQUID-001"
        else:
            continue
        confidence = _confidence(row, 0.0)
        chain = [_fact("现场观测", row, dict(row))]
        location = _location(row)

        def emit(status: str, severity: str, evidence: str, uncertainty: str = "") -> None:
            out.append(_make_finding(
                facts, rule_id, status, severity, confidence, evidence, chain,
                location, uncertainty, detection=row,
            ))

        if rule_id == "RR-SPILL-OBSTRUCTION-001":
            if not blocks_route_counts:
                emit("rejected", "uncertain", "当前风险口径不把通道/出口阻塞计入本类风险")
                continue
            if row.get("obstructs") is False:
                emit("rejected", "uncertain", "该物品明确不构成通道阻塞")
                continue
            object_text = _norm(" ".join(str(row.get(key) or "") for key in (
                "id", "kind", "name", "evidence", "observation",
            )))
            object_cues = {cue for cue in OBSTRUCTION_OBJECT_CUES if cue in object_text}
            if "仪器箱" in object_cues:
                object_cues.add("箱子")
            if not object_cues:
                emit("rejected", "uncertain", "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选")
                continue
            path_impact = any(row.get(key) is True for key in ("in_walkway", "blocks_path", "blocks_exit"))
            dedicated_precheck = _source(row) in {"obstruction_precheck", "structured_obstruction_precheck"}
            row_text = _norm(" ".join(str(row.get(key) or "") for key in (
                "location", "evidence", "observation",
            )))
            # 路径上下文只来自初始场景/物品感知；障碍物专项行自己的描述不能自证。
            path_context = any(cue in context_text for cue in (
                "通道", "过道", "走道", "走廊", "门口", "出口", "堵塞", "堵死", "无法通行", "窄通道",
                "两侧有金属桌子", "桌子之间", "工作台之间",
            ))
            if any(cue in context_text for cue in ("走道畅通", "通道畅通", "出口畅通", "保持畅通")):
                path_context = False
            # 专项行自己写明在过道/门口时，只在“初始 items 有同一对象 + 阻塞 flags”
            # 或“初始 context 有路径词 + 专项预检”时才算交叉印证；它仍不能单独自证。
            row_path = any(cue in row_text for cue in (
                "通道", "过道", "走道", "走廊", "门口", "出口", "堵塞", "堵死", "无法通行", "窄通道",
            ))
            row_wall = any(cue in row_text for cue in ("墙角", "墙边", "靠墙"))
            context_wall = any(cue in context_text for cue in ("墙角", "墙边", "靠墙")) and not path_context and not row_path
            wall_storage = row_wall or context_wall
            context_object = any(cue in context_text for cue in object_cues)
            blocks_route = row.get("blocks_path") is True or row.get("blocks_exit") is True
            context_object_evidence = context_object and (path_context or blocks_route)
            dedicated_evidence = path_context and dedicated_precheck
            corroborated = not wall_storage and (context_object_evidence or dedicated_evidence)
            if not _enough(confidence):
                emit("uncertain", "uncertain", "障碍物观测置信度不足", "置信度不足")
            elif row.get("obstructs") is True and path_impact and corroborated:
                severity = "high" if row.get("blocks_exit") is True or row.get("blocks_path") is True else "medium"
                source_note = "独立障碍物专项预检" if dedicated_precheck else "场景/物品清单交叉印证"
                emit("confirmed", severity, f"物品明确阻塞通道、行走路径或出口，且通过{source_note}")
            elif row.get("obstructs") is True and path_impact:
                emit("uncertain", "uncertain", "障碍物声明缺少场景或物品清单交叉印证", "缺少独立对象事实")
            else:
                emit("uncertain", "uncertain", "障碍物是否阻塞通道或缺少路径影响事实", "缺少可靠路径影响事实")
            continue

        if not visible_liquid_counts:
            emit("rejected", "uncertain", "当前风险口径不把可见液体/泄漏计入本类风险")
            continue
        if row.get("reflection_only") is True and (
                row.get("liquid_visible") is True or row.get("bounded") is True):
            emit("uncertain", "uncertain", "反光/阴影排除与可见液体/边界事实冲突",
                 "reflection_only 与 liquid_visible/bounded 冲突")
            continue
        if row.get("liquid_visible") is False and row.get("bounded") is True:
            emit("uncertain", "uncertain", "看不到液体与有边界液体滩事实冲突",
                 "liquid_visible 与 bounded 冲突")
            continue
        if row.get("reflection_only") is True or _norm(row.get("appearance")) in {
            "reflection", "shadow", "texture", "floor_texture", "ground_texture",
        }:
            emit("rejected", "uncertain", "观测明确属于反光、阴影或地面纹理，不是液体滩")
            continue
        if row.get("liquid_visible") is False:
            emit("rejected", "uncertain", "观测明确看不到液体")
            continue
        solid_text = _norm(" ".join(str(row.get(key) or "") for key in ("name", "kind", "evidence", "observation")))
        # 只在“污渍所在表面/对象”本身是衣物时排除；叙述里顺带提到实验服不能否决真实液滩。
        surface_text = _norm(" ".join(str(row.get(key) or "") for key in ("location", "name", "kind")))
        if any(cue in surface_text for cue in ("实验服", "衣服", "衣物", "布料", "lab coat", "clothing", "apron", "围裙", "实验衣", "白大褂")):
            emit("rejected", "uncertain", "观测位于衣物/布料表面，不构成地面或台面液体滩")
            continue
        if any(cue in solid_text for cue in ("粉末", "颗粒", "powder", "granule")):
            emit("uncertain", "uncertain", "观测文字描述为粉末/颗粒，与液体滩事实冲突", "需要区分固体粉末与液体")
            continue
        if row.get("contained") is True and row.get("leaking") is False:
            emit("rejected", "uncertain", "液体在接液容器内且未泄漏，不构成洒漏")
            continue
        if row.get("contained") is True and row.get("leaking") is not True:
            emit("uncertain", "uncertain", "液体位于接液容器内，但是否泄漏未知", "缺少 leaking 关键事实")
            continue
        if row.get("maintenance") is True:
            if row.get("isolated") is True and row.get("warning_sign") is True:
                emit("rejected", "uncertain", "有警示和隔离的正常维护清理，不按洒漏报警")
            else:
                emit("uncertain", "uncertain", "现场似为维护清理，但隔离或警示事实不完整", "维护场景证据不足")
            continue
        if not _enough(confidence):
            emit("uncertain", "uncertain", "液体/障碍物观测置信度不足", "置信度不足")
        elif row.get("liquid_visible") is True and row.get("bounded") is True and row.get("reflection_only") is False:
            hazard = _norm(row.get("hazard_class"))
            severity = "high" if row.get("in_walkway") is True or row.get("blocks_path") is True or hazard in ACUTE_HAZARDS else "medium"
            emit("confirmed", severity, "可见有边界的液体滩，且已排除反光/阴影")
        else:
            emit("uncertain", "uncertain", "有液体线索，但边界或反光排除事实不足", "缺少 liquid_visible/bounded/reflection_only 关键事实")

    return out


def _risk_policy_params(risk_policy: Optional[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """读取并校验 effective 参数（None → DEFAULT_POLICY_PATH 的默认 profile）。

    非法 policy 由 risk_policy_profile.validate_policy 抛 PolicyValidationError
    （fail-closed，不回退旧常量）。只有 risk_policy_profile.DEFAULT_PIPELINE_WIRED_PARAMS
    列出的参数被 evaluate_risk 消费；其余参数仍在 shadow gate。
    """
    try:
        from .risk_policy_profile import load_policy, to_effective_rules  # R2-SRC-RULES-02：支持 import src.risk_rules
    except ImportError:
        from risk_policy_profile import load_policy, to_effective_rules

    policy = load_policy() if risk_policy is None else risk_policy
    return to_effective_rules(policy)


def evaluate_risk(
    facts: Mapping[str, Any],
    risk_policy: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """对结构化事实运行全部规则，返回可审计的候选 finding 列表。

    ``risk_policy`` 为 None 时从 ``risk_policy_profile.DEFAULT_POLICY_PATH`` 读取并
    校验用户可调 profile。默认确定性路径消费
    ``risk_policy_profile.DEFAULT_PIPELINE_WIRED_PARAMS`` 列出的参数（目前 8 个：
    flammable 的同台/隔挡/active/距离阈值，spill 的两类计数门，容器鼓胀/严重变形），
    其余参数仍只由 shadow gate 消费；可用 ``default_pipeline_wiring()`` 查看。
    非法 profile 抛 ``PolicyValidationError``（fail-closed）。

    返回状态语义：
    - confirmed：所有关键事实齐全且通过排除条件；
    - uncertain：关键事实缺失、矛盾或置信度不足，置信度封顶 0.49；
    - rejected：命中明确排除条件，等级固定为 uncertain，避免污染风险统计。
    """
    if not isinstance(facts, Mapping):
        raise TypeError("facts 必须是对象")
    policy_params = _risk_policy_params(risk_policy)
    max_heat_distance_cm = float(
        policy_params["flammable_near_heat"]["same_bench_max_distance_cm"]
    )
    items = _link_ocr(normalize_item_rows(_rows(facts, "items")), _rows(facts, "ocr"))
    reagent_checks = _rows(facts, "reagent_checks") + _rows(facts, "reagent_prechecks")
    if "reagent_precheck" in facts:
        raw = facts.get("reagent_precheck")
        if isinstance(raw, Mapping):
            raw = raw.get("containers", [])
        reagent_checks.extend(_rows({"reagent_precheck": raw}, "reagent_precheck"))
    items = _link_reagent_checks(items, reagent_checks)
    items = _adopt_orphan_reagent_checks(items, reagent_checks)
    inventory = _rows(facts, "inventory")
    identities = _identity_map(items, inventory, _rows(facts, "chemical_equalities"))
    relations = _relations(facts)

    findings: List[Dict[str, Any]] = []
    flammable_findings = _flammable_rule(
        facts, items, identities, relations, max_heat_distance_cm,
        policy_params["flammable_near_heat"],
    )
    reagent_findings = _reagent_rule(facts, items, identities, relations)
    if any(row.get("status") in {"confirmed", "uncertain"} for row in flammable_findings):
        for row in reagent_findings:
            if row.get("rule_id") == "RR-REAGENT-LABEL-001" and row.get("status") == "confirmed":
                row["status"] = "uncertain"
                row["severity"] = "uncertain"
                row["confidence"] = min(float(row.get("confidence") or 0.0), 0.49)
                row["uncertainty"] = _join([
                    row.get("uncertainty", ""),
                    "与易燃近热风险合并复核，标签问题不单独升级为 reagent positive",
                ])
                # 这里已不再是 confirmed 的 shelf 快通道结论：移除审计字段与审计链，
                # 避免把“曾经 confirmed 的例外”挂在 uncertain 结果上造成误读。
                for audit_key in (
                    "fastpath", "label_check_complete", "human_review_reason",
                    "human_review_prompt", "evidence_caveat",
                ):
                    row.pop(audit_key, None)
                # 该行由 confirmed 降级而来，原实现 _make_finding 已把它写成 False；恢复原值，
                # 保证 clean/normal 的既有审计字段完全不变（只移除本次新增的审计载荷）。
                row["needs_human_review"] = False
                if isinstance(row.get("evidence_chain"), list):
                    row["evidence_chain"] = [
                        entry for entry in row["evidence_chain"]
                        if not (isinstance(entry, dict) and entry.get("fact") == "shelf 快通道审计")
                    ]
    findings.extend(flammable_findings)
    findings.extend(_food_rule(facts, items))
    findings.extend(_ppe_rule(facts))
    findings.extend(reagent_findings)
    findings.extend(_spill_rule(facts, items, policy_params["spill_or_obstruction"]))
    findings.extend(_package_rule(facts))
    findings.extend(_container_rule(facts, policy_params["container_bulging"]))
    order = {risk_type: idx for idx, risk_type in enumerate(RISK_TYPES)}
    findings.sort(key=lambda item: (
        order[item["risk_type"]], item["location"], item["rule_id"], item["evidence"],
    ))
    return findings


__all__ = [
    "MAX_HEAT_DISTANCE_CM",
    "MIN_FACT_CONFIDENCE",
    "RISK_TYPES",
    "RULE_CARDS",
    "arbitrate_findings",
    "evaluate_risk",
    "normalize_item_rows",
]

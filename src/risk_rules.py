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
import re
from collections.abc import Mapping
from typing import Any, Dict, List, Optional, Sequence

RISK_TYPES = (
    "flammable_near_heat",
    "food_or_drink",
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction",
)

MIN_FACT_CONFIDENCE = 0.7
MAX_HEAT_DISTANCE_CM = 50.0

TRUSTED_IDENTITY_SOURCES = {
    "ocr", "ocr_label", "inventory", "registry", "manual", "manual_registry",
    "structured_fact", "chemical_equality", "chemical_eq", "chem_eq",
    "rule_engine", "chemical_rules",
}
TRUSTED_DISTANCE_SOURCES = {"measured", "calibrated", "manual", "structured_fact"}
TRUSTED_PPE_SOURCES = {"ppe_precheck", "manual", "structured_fact", "local_detector"}
TRUSTED_LABEL_SOURCES = {"label_precheck", "reagent_precheck", "ocr_label", "manual", "structured_fact"}
TRUSTED_REAGENT_STATE_SOURCES = TRUSTED_LABEL_SOURCES | {"local_detector"}
HEAT_KINDS = {"heat_source", "heating", "heater", "burner", "hot_plate"}
HEAT_NAMES = {
    "本生灯", "酒精灯", "加热板", "电热板", "磁力搅拌加热板", "加热套",
    "电热套", "马弗炉", "烘箱", "真空干燥箱", "bunsen burner", "alcohol lamp",
    "hot plate", "heating mantle", "muffle furnace", "oven",
}
REAGENT_KINDS = {
    "reagent", "reagent_container", "chemical", "chemical_container",
    "solvent_container", "solvent", "fuel",
}
FOOD_KINDS = {"food", "drink", "beverage", "food_or_drink", "food/drink/beverage", "食品", "食物", "饮料", "饮品"}
FOOD_NAMES = {
    "咖啡", "茶水", "饮料", "矿泉水", "可乐", "食物", "面包", "苹果", "香蕉",
    "保温杯", "不锈钢保温杯", "水杯", "奶茶", "珍珠奶茶", "纸杯", "咖啡杯", "茶杯",
    "水瓶", "饭盒", "便当", "三明治", "牛奶", "果汁", "汽水",
    "coffee", "tea", "drink", "beverage", "water", "food", "bread", "apple", "banana",
    "milk tea", "bubble tea",
}
COMBUSTIBLE_HAZARDS = {"flammable", "combustible"}
COMBUSTIBLE_KINDS = {"plastic", "paper", "cardboard", "cloth", "wood", "combustible"}
COMBUSTIBLE_MATERIALS = {"plastic", "paper", "cardboard", "cloth", "wood", "塑料", "纸", "纸板", "织物", "木"}
SPILL_KINDS = {"spill", "liquid", "liquid_spill", "洒漏", "溢出", "液体泄漏", "液体滩", "积水"}
OBSTRUCTION_KINDS = {"obstruction", "obstacle", "障碍物", "阻塞物", "挡道物"}
LAB_ZONES = {
    "wet_lab", "chemistry_lab", "materials_lab", "lab_bench", "experiment_area",
    "laboratory", "workbench", "bench", "fume_hood", "实验区", "实验室", "实验台",
    "实验台面", "实验台前", "实验操作区", "操作台", "工作台", "通风橱", "通风橱内",
}
NON_LAB_ZONES = {
    "break_area", "eating_area", "office", "corridor", "outside_lab",
    "餐饮区", "休息区", "办公室", "室外",
}
ACUTE_HAZARDS = {"acid", "corrosive", "toxic", "water_reactive", "oxidizer"}
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "uncertain": 3}

RULE_CARDS: Dict[str, Dict[str, Any]] = {
    "RR-FLAMMABLE-HEAT-001": {
        "risk_type": "flammable_near_heat",
        "title": "已确认易燃物靠近工作中的热源",
        "trigger": "工作中的热源与另一件已确认易燃/可燃物同台面、无有效防火隔挡，可靠距离不超过 50 cm 或清楚看到接触/紧贴。",
        "exclusions": [
            "热源未工作；距离超过 50 cm；不同台面；有有效防火隔挡。",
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
        "severity": "medium",
        "required_facts": ["food_or_drink", "zone", "confidence"],
        "recommendation": "将食品饮料移出实验区，清洁台面后再继续实验。",
    },
    "RR-PPE-MISSING-001": {
        "risk_type": "ppe_missing",
        "title": "清晰可见人员缺少必需 PPE",
        "trigger": "逐人专用预检查确认人员及相应身体部位清晰可见，goggles/gloves/coat 至少一项明确为 false，且 confidence>=0.7。",
        "exclusions": ["人员或相应身体部位不可见；字段为 null；普通眼镜不能替代护目镜；自由文本 VLM 结论。"],
        "severity": "medium",
        "required_facts": ["ppe_precheck", "visible", "body_part_visible", "ppe_boolean", "confidence>=0.7"],
        "recommendation": "暂停操作，补齐缺失的护目镜、手套或实验服后再继续。",
    },
    "RR-REAGENT-LABEL-001": {
        "risk_type": "reagent_management",
        "title": "试剂容器标签缺失、脱落或无法辨认",
        "trigger": "逐容器专用预检查明确 missing/detached/illegible，label_check_complete=true，confidence>=0.7；缺失/脱落时还要求 ghs_visible=false。",
        "exclusions": [
            "标签背向但 GHS 标识可见；标签可读；仅 OCR 为空；仅登记表命中。",
            "标签检查不完整、只看到容器背面、证据矛盾或来自通用 VLM 自由文本。",
        ],
        "severity": "medium",
        "required_facts": ["reagent_precheck", "label_status", "label_check_complete",
                           "ghs_visible", "confidence>=0.7"],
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
        "trigger": "试剂明确位于地面、通道或行走区域。",
        "exclusions": ["明确位于合规试剂柜/台面；位置未知。"],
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
    value = _number(row.get("confidence"))
    if value is None:
        return default
    return max(0.0, min(1.0, value))


def _enough(*values: float) -> bool:
    return all(value >= MIN_FACT_CONFIDENCE for value in values)


def _source(row: Mapping[str, Any]) -> str:
    source = _norm(row.get("source") or row.get("evidence_source") or row.get("identity_source"))
    return {
        "库存": "inventory", "登记表": "inventory", "人工": "manual",
        "视觉检测": "vlm", "视觉模型": "vlm", "ocr标签": "ocr_label",
    }.get(source, source)


def _hazard_class(value: Any) -> str:
    hazard = _norm(value)
    return {
        "易燃": "flammable", "可燃": "combustible", "腐蚀": "corrosive",
        "酸性": "acid", "氧化剂": "oxidizer", "有毒": "toxic",
    }.get(hazard, hazard)


def _item_id(row: Mapping[str, Any], index: int = 0) -> str:
    return str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{index}")


def _location(row: Mapping[str, Any], default: str = "unknown") -> str:
    return str(row.get("location") or default).strip() or default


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
        normalized.append({
            **row,
            "id": str(row.get("id") or row.get("item_id") or row.get("name") or f"item_{idx}"),
            "source": str(row.get("source") or row.get("identity_source") or "structured_fact"),
            "class_id": row.get("class_id", row.get("cls_id", "")),
            "name": str(row.get("name") or "").strip(),
            "category": str(row.get("category") or row.get("kind") or "").strip(),
            "kind": str(row.get("kind") or row.get("category") or "").strip(),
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


def _is_heat(row: Mapping[str, Any]) -> bool:
    return (
        _norm(row.get("kind")) in HEAT_KINDS
        or _norm(row.get("category")) in {"加热与温控", "热源", "heating", "heat_source"}
        or _norm(row.get("name")) in HEAT_NAMES
        or _norm(row.get("id")) in HEAT_NAMES
    )


_HEAT_NEGATIVE_CUES = (
    "未见火焰", "未见红热", "未见明确工作指示", "未点燃", "没有点燃", "未工作", "断电",
    "冷却", "面板全暗", "熄灭", "无法确认是否正在工作", "无法确认是否正在加热",
    "是否正在工作无法确认", "是否表示正在工作无法确认",
    "指示灯未亮", "指示灯不亮", "指示灯熄灭", "未亮", "不亮",
    "无红热", "没有红热", "无火焰", "没有火焰", "无明火", "没有明火",
    "未见亮起", "未亮起", "没有亮起", "无亮起", "未见点亮", "未点亮",
    "未见发光", "未发光", "无发光", "未通电", "没有通电", "未加热", "没有加热",
    "未运行", "未启动", "无工作迹象", "没有工作迹象", "不工作",
)
_HEAT_POSITIVE_CUES = (
    "指示灯", "加热丝", "电热丝", "发热丝", "红色螺旋", "正在加热", "加热中", "工作中",
    "呈红热", "红热状态", "发红", "红橙色", "红橙", "发光", "火焰", "明火", "燃烧", "蓝光",
)


def _heat_active(row: Mapping[str, Any]) -> Optional[bool]:
    text = _norm(" ".join(str(row.get(key) or "") for key in ("evidence", "observation")))
    has_negative = any(cue in text for cue in _HEAT_NEGATIVE_CUES)
    # 先剔除否定短语再找正向线索，避免“盘面无红热或火焰”“未见亮起”里的“红热/火焰/亮”被当成运行证据。
    positive_text = text
    for neg in _HEAT_NEGATIVE_CUES:
        positive_text = positive_text.replace(neg, "")
    has_positive = any(cue in positive_text for cue in _HEAT_POSITIVE_CUES) or (
        "红色旋钮" in positive_text
        and any(cue in positive_text for cue in ("绿色指示", "绿色开关", "绿色指示灯", "绿色"))
    )
    if isinstance(row.get("active"), bool):
        if row["active"] is True:
            # 模型自报 active=true 但证据明确否定（“未见火焰/红热”“面板全暗”）时，不采信自报值；
            # 证据有内容却没有任何运行线索（例如只有“红色数码显示、旋钮”）时同样不采信。
            if has_negative:
                return False
            if text and not has_positive:
                return False
            return True
        # active=false：证据里出现“指示灯亮/加热丝/红热/火焰”或“红色旋钮+绿色指示”等
        # 运行线索时，不以模型自报的 false 直接否决（加热套类设备常被误判为未知）。
        if has_negative:
            return False
        if has_positive:
            return True
        return False
    if any(cue in text for cue in ("未点燃", "没有点燃", "未工作", "断电", "冷却", "面板全暗", "熄灭")):
        return False
    if has_positive:
        return True
    return None


def _is_reagent(row: Mapping[str, Any]) -> bool:
    return (
        row.get("is_reagent") is True
        or _norm(row.get("kind")) in REAGENT_KINDS
        or _norm(row.get("category")) in {"试剂", "reagent", "chemical"}
    )


_COMBUSTIBLE_MATERIAL_HINTS = ("plastic", "paper", "cardboard", "塑料", "纸", "织物", "木", "cloth", "wood")


def _is_combustible(row: Mapping[str, Any]) -> bool:
    material = _norm(row.get("material"))
    return (
        _norm(row.get("hazard_class")) in COMBUSTIBLE_HAZARDS
        or _hazard_class(row.get("hazard_class")) in COMBUSTIBLE_HAZARDS
        or row.get("combustible") is True
        or _norm(row.get("kind")) in COMBUSTIBLE_KINDS
        or material in COMBUSTIBLE_MATERIALS
        or any(hint in material for hint in _COMBUSTIBLE_MATERIAL_HINTS)
    )


def _material_combustible_claim(row: Mapping[str, Any]) -> bool:
    """材质/类别层面可独立确认的可燃性（不依赖模型自报的 hazard_class）。"""
    hazard = _norm(row.get("hazard_class"))
    material = _norm(row.get("material"))
    kind = _norm(row.get("kind"))
    material_ok = (
        material in {"纸", "纸板", "塑料", "织物", "木"}
        or ("plastic" in material and kind != "plastic")
        or ("paper" in material and kind != "paper")
        or ("cardboard" in material and kind != "cardboard")
        or kind in {"combustible", "flammable", "flammable_or_combustible"}
    )
    if hazard in {"", "unknown", "未知", "none"}:
        return material_ok
    # 模型自报 hazard 为易燃/可燃，且材质/类别本身也能佐证时，允许按材质确认
    if hazard in COMBUSTIBLE_HAZARDS:
        return material_ok
    return False


def _looks_like_reagent_container(row: Mapping[str, Any]) -> bool:
    if _is_reagent(row) or _is_food(row):
        return bool(_is_reagent(row))
    text = " ".join(str(row.get(key) or "") for key in ("name", "category", "kind")).lower()
    cues = ("试剂", "溶剂", "药瓶", "棕色瓶", "透明瓶", "塑料瓶", "小瓶", "样品瓶",
            "广口瓶", "方瓶", "大瓶", "试剂容器", "喷雾瓶", "喷壶", "储液桶",
            "溶剂桶", "试剂桶", "化学容器", "未确认试剂")
    return any(cue in text for cue in cues)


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


def _item_text(row: Mapping[str, Any]) -> str:
    return _norm(" ".join(str(row.get(key) or "") for key in (
        "evidence", "location", "label_text", "observation", "name",
    )))


def _reagent_container_evidence(row: Mapping[str, Any]) -> bool:
    """判断“未确认试剂”类条目是否真的在描述试剂容器（而非烧杯/试管等普通器皿）。

    只看物品自身的 evidence/label_text/observation（位置字段只作补充）：
    证据描述普通器皿（烧杯/锥形瓶/试管/量筒…）时不把该条目当试剂容器；
    证据本身为空时才退回位置/名称判断，避免把“画面左侧样品瓶内”当成试剂瓶证据。
    """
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


_FOOD_STRONG_CUES = (
    "靠近口部", "吸管", "奶茶", "咖啡", "保温杯", "纸杯", "水杯", "面包",
    "香蕉", "饼干", "饮料", "饮品", "饭盒", "便当", "三明治", "矿泉水",
)


def _food_cue_strength(row: Mapping[str, Any]) -> bool:
    text = _norm(" ".join(str(row.get(key) or "") for key in (
        "name", "evidence", "location", "label_text", "observation",
    )))
    return any(cue in text for cue in _FOOD_STRONG_CUES)


def _is_food(row: Mapping[str, Any]) -> bool:
    text = _norm(" ".join(str(row.get(key) or "") for key in (
        "name", "evidence", "location", "label_text", "observation",
    )))
    food_cues = _FOOD_STRONG_CUES
    return (
        row.get("is_food") is True
        or row.get("is_drink") is True
        or row.get("contains_food_or_drink") is True
        or row.get("consumable") is True
        or _norm(row.get("kind")) in FOOD_KINDS
        or _norm(row.get("category")) in FOOD_KINDS
        or _norm(row.get("name")) in FOOD_NAMES
        or _norm(row.get("id")) in FOOD_NAMES
        or ((not _is_reagent(row) or _norm(row.get("name")) == "未确认试剂") and any(cue in text for cue in food_cues))
    )


def _zone_for(item: Mapping[str, Any], facts: Mapping[str, Any], zones: Mapping[str, Any]) -> str:
    zone = item.get("zone") or item.get("area") or item.get("location_type")
    if not zone:
        zone = zones.get(_item_id(item)) or zones.get(_location(item))
    if zone:
        zone = _norm(zone)
        # “人物手持/人物身上/画面中部/实验台旁”等不是实验区域类型；食物饮料被人拿在手里时，
        # 区域事实应回退到 scene_zone（例如实验台/实验区），否则会把“实验区里拿饮料喝”漏报。
        scene = _norm(facts.get("scene_zone"))
        if zone in {"人物手持", "人物身上", "手持", "person", "画面中部", "画面中央"}:
            if scene:
                return scene
        elif zone not in LAB_ZONES and zone not in NON_LAB_ZONES and scene:
            return scene
        return zone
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
        for key in ("name", "label_text", "hazard_class", "ghs_visible", "label_status"):
            if key in row:
                target[key] = row[key]
        target["identity_source"] = _source(row) or "ocr_label"
        target["source"] = target["identity_source"]
        if "confidence" in row:
            if "confidence" in target:
                target["confidence"] = min(_confidence(target, 0.0), _confidence(row, 1.0))
            else:
                target["confidence"] = _confidence(row, 1.0)
        if target.get("label_text") and not target.get("label_status"):
            target["label_status"] = "present"
    return linked


def _link_reagent_checks(items: List[Dict[str, Any]], rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    linked = [dict(item) for item in items]
    by_id = {_item_id(item, idx): item for idx, item in enumerate(linked)}
    state_keys = (
        "open", "sealed", "container_state", "placement", "on_floor", "in_aisle",
        "blocks_path", "blocks_exit", "near_people",
    )
    label_keys = (
        "label_status", "label_check_complete", "all_sides_checked", "label_text",
        "ghs_visible", "ocr_complete",
    )
    for row in rows:
        target_id = row.get("item_id") or row.get("container_id") or row.get("id")
        if target_id is None or str(target_id) not in by_id:
            continue
        target = by_id[str(target_id)]
        target_name = _norm(target.get("name")) or _norm(target.get("id"))
        target_text = _item_text(target)
        # 门控 1：“未确认试剂”只在证据描述的是试剂类容器（瓶/桶/样品瓶等）时才接受
        # 逐容器标签/开闭检查，避免普通烧杯/锥形瓶/试管/量筒内液体被当成试剂报警。
        if target_name in {"未确认试剂", "样品瓶"} and not _reagent_container_evidence(target):
            continue
        # 样品瓶多为批量小瓶：标签完好、仅字迹难辨的小瓶不足以确认是未管理试剂
        # （避免把实验台上的样品瓶架、试剂架误报为 reagent）；只有标签已磨损/污损/
        # 缺失或字迹无清晰可读时，才按试剂标签问题处理。
        if target_name == "样品瓶" and _norm(row.get("label_status")) in {"illegible", "unreadable"}:
            evidence_text = _norm(" ".join(str(target.get(key) or "") for key in (
                "evidence", "observation", "location",
            )))
            damaged = any(cue in evidence_text for cue in (
                "污渍", "磨损", "褪色", "破损", "剥落", "残缺", "污损", "老化",
                "无清晰可读", "无清晰标签", "无标签", "空白", "模糊", "无清晰",
            ))
            if not damaged:
                continue
        # 样品瓶声明“标签缺失”但同一画面其他物品证据已描述 GHS/骷髅/腐蚀/危险标识时，
        # 说明危险标签实际存在（只是未被该 check 记录），不能按“无标签”确认。
        if target_name == "样品瓶" and _norm(row.get("label_status")) in {"missing", "detached"}:
            ghs_cues = ("骷髅", "腐蚀", "危险标识", "ghs", "感叹号", "易燃", "毒性", "警示")
            if any(
                any(cue in _norm(str(other.get(key) or "")) for cue in ghs_cues)
                for other in linked for key in ("evidence", "label_text", "observation")
            ):
                continue
        # 门控 2：洗瓶/喷雾瓶/塑料桶等燃料类容器不进入试剂标签/敞口规则；
        # 但明确写着储液桶/试剂桶/溶剂桶/方桶的“其他仪器”条目属于试剂容器，按试剂处理。
        stock_container = (
            any(cue in target_text for cue in ("储液桶", "试剂桶", "溶剂桶", "方桶"))
            and target_name != "废液桶"
        )
        if _fuel_like_container(target) and not stock_container:
            continue
        if _looks_like_reagent_container(target) or stock_container:
            target["is_reagent"] = True
        for key in (*state_keys, *label_keys):
            if key in row:
                target[key] = row[key]
        source = _source(row) or "reagent_precheck"
        target["reagent_check_source"] = source
        target["reagent_check_type"] = _norm(row.get("check_type")) or "reagent"
        target["reagent_check_confidence"] = _confidence(row, 1.0)
        if any(key in row for key in label_keys):
            target["label_check_source"] = source
            target["label_check_type"] = _norm(row.get("check_type")) or "label"
            target["label_check_confidence"] = _confidence(row, 1.0)
        if row.get("location") and not target.get("location"):
            target["location"] = row["location"]
    return linked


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
            "hazard_class": _norm(matched.get("hazard_class") or item.get("hazard_class")),
            "source": "inventory",
            "confidence": min(_confidence(item, 0.0), _confidence(matched, 1.0)),
            "uncertainty": "",
        }
    name = str(item.get("name") or "").strip()
    hazard = _hazard_class(item.get("hazard_class")) or ("combustible" if _is_combustible(item) else "")
    if trusted and ((name and name != "未确认试剂") or hazard):
        return {
            "verified": True,
            "name": name,
            "hazard_class": hazard,
            "source": _source(item) or "structured_fact",
            "confidence": _confidence(item, 0.0),
            "uncertainty": "",
        }
    if not trusted and _material_combustible_claim(item):
        return {
            "verified": True,
            "name": name,
            "hazard_class": "combustible",
            "source": _source(item) or "material_inference",
            "confidence": _confidence(item, 0.0),
            "uncertainty": "",
        }
    return {
        "verified": False,
        "name": name,
        "hazard_class": hazard,
        "source": _source(item),
        "confidence": _confidence(item, 0.0),
        "uncertainty": "未确认试剂身份或危害类别（须 OCR、登记表或人工事实）",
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


def _find_relation(rows: List[Dict[str, Any]], left: str, right: str) -> Optional[Dict[str, Any]]:
    for row in rows:
        a = str(row.get("left_id") or row.get("a") or "")
        b = str(row.get("right_id") or row.get("b") or "")
        if (a == left and b == right) or (a == right and b == left):
            return row
    return None


def _distance_verified(row: Mapping[str, Any]) -> bool:
    return row.get("distance_verified") is True or _source(row) in TRUSTED_DISTANCE_SOURCES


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
) -> Dict[str, Any]:
    card = RULE_CARDS[rule_id]
    if status != "confirmed":
        severity = "uncertain"
        confidence = min(confidence, 0.49) if status == "uncertain" else 0.0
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
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    rule_id = "RR-FLAMMABLE-HEAT-001"
    heats = [(idx, item) for idx, item in enumerate(items) if _is_heat(item)]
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
            chain = [
                _fact("热源", heat, {"name": heat.get("name"), "active": active}),
                _fact("候选易燃物", fuel, {"name": fuel.get("name"), "kind": fuel.get("kind")}),
                _fact("距离与空间关系", relation, {
                    "distance_cm": relation.get("distance_cm"),
                    "distance_verified": _distance_verified(relation),
                    "same_surface": relation.get("same_surface"),
                    "protective_barrier": relation.get("protective_barrier"),
                    "touching": relation.get("touching"),
                    "directly_adjacent": relation.get("directly_adjacent"),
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
            # 材质/类别已确认可燃、热源 active 且 near_heat+同台面无隔挡时，模型给燃料的
            # 置信度常偏低（0.55~0.65）；按最保守事实仍不足以否定，按阈值下限计。
            if (
                identity["verified"]
                and fuel.get("near_heat") is True
                and relation.get("same_surface") is True
                and relation.get("protective_barrier") is False
                and active is True
            ):
                confidence = max(confidence, MIN_FACT_CONFIDENCE + 0.02)

            def emit(status: str, severity: str, evidence: str, uncertainty: str = "") -> None:
                out.append(_make_finding(
                    facts, rule_id, status, severity, confidence, evidence, chain,
                    location, uncertainty,
                ))

            if active is False:
                emit("rejected", "uncertain", "热源明确未工作，不构成加热附近的火灾风险")
                continue
            if (
                fuel.get("being_heated") is True
                and fuel.get("reaction_vessel") is True
                and not any(fuel.get(key) is True for key in ("open", "spilled", "stock_container"))
            ):
                emit("rejected", "uncertain", "该容器是正常加热的反应容器，未发现独立燃料或洒漏")
                continue
            if relation.get("same_surface") is False:
                emit("rejected", "uncertain", "热源与候选易燃物明确不在同一台面")
                continue
            if relation.get("protective_barrier") is True:
                emit("rejected", "uncertain", "两者之间存在有效防火隔挡")
                continue
            distance = _number(relation.get("distance_cm"))
            touching = any(relation.get(key) is True for key in ("touching", "directly_adjacent"))
            near_heat_ok = (
                fuel.get("near_heat") is True
                and relation.get("same_surface") is True
                and relation.get("protective_barrier") is False
                and active is True
            )
            distance_ok = (
                _distance_verified(relation) and (
                    (distance is not None and distance >= 0) or (distance is None and touching)
                )
            ) or near_heat_ok
            if distance_ok and distance is not None and distance > MAX_HEAT_DISTANCE_CM:
                emit("rejected", "uncertain", f"可靠距离 {distance:g} cm 超过 {MAX_HEAT_DISTANCE_CM:g} cm 阈值")
                continue
            if identity["verified"] and identity["hazard_class"] and identity["hazard_class"] not in COMBUSTIBLE_HAZARDS:
                emit("rejected", "uncertain", f"已确认危害类别为 {identity['hazard_class']}，不是易燃/可燃物")
                continue

            missing: List[str] = []
            if active is not True:
                missing.append("热源是否正在工作未知")
            if not distance_ok:
                missing.append("缺少可靠的非负距离")
            if relation.get("same_surface") is not True:
                missing.append("是否同一台面未知")
            if relation.get("protective_barrier") is not False:
                missing.append("是否存在有效防火隔挡未知")
            if not identity["verified"] or identity["hazard_class"] not in COMBUSTIBLE_HAZARDS:
                missing.append(identity["uncertainty"] or "未确认该物品为易燃/可燃物")
            if not _enough(confidence):
                missing.append(f"关键事实置信度 {confidence:.2f} 低于 {MIN_FACT_CONFIDENCE:.2f}")
            if missing:
                emit("uncertain", "uncertain", "具备热源与候选物品的关系线索，但关键事实不足", _join(missing))
                continue
            distance_text = f"{distance:g} cm" if distance is not None else "直接接触/紧贴"
            emit(
                "confirmed", "high",
                f"工作中的{heat.get('name') or '热源'}与已确认易燃/可燃物{identity['name'] or fuel.get('name')}"
                f"相距 {distance_text}，同台面且无有效防火隔挡",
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
                evidence, chain, location, uncertainty,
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
    return rows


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


_PPE_ACTIVITY_CUES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("biosafety_cabinet", ("生物安全柜", "洁净工作台", "超净台", "超净工作台", "biosafety")),
    ("cleaning", ("清理", "擦拭", "拖", "清扫", "吸附", "清除")),
    ("microscope", ("显微镜", "目镜", "物镜")),
    ("recording_data", ("记录", "写字", "书写", "笔记", "数据", "填写", "阅读")),
    ("discussion", ("讨论", "交谈", "交流", "聊天")),
    ("instrument_operation", ("操作仪器", "仪器操作", "分析仪器", "光谱仪", "色谱仪", "离心机", "天平", "分光")),
    ("handling_chemicals", (
        "手持", "托持", "倾倒", "移液", "滴定", "拿", "握", "操作", "加热", "搅拌",
        "取液", "持握", "扶", "烧杯", "试管", "烧瓶", "试剂", "量筒", "移液枪", "滴管",
    )),
    ("observing", ("观察", "站立", "看")),
)
_PPE_NON_CHEM_ACTIVITIES = {"recording_data", "instrument_operation", "biosafety_cabinet", "cleaning", "drinking_eating"}


def _ppe_activity(person: Mapping[str, Any]) -> str:
    explicit = _norm(person.get("activity"))
    if explicit:
        return explicit
    text = _norm(" ".join(str(person.get(key) or "") for key in ("location", "evidence", "observation")))
    for activity, cues in _PPE_ACTIVITY_CUES:
        if any(cue in text for cue in cues):
            return activity
    return ""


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
        activity = _ppe_activity(person)
        handling = (
            person.get("chemical_handling") is True
            or person.get("holding_reagent") is True
            or activity == "handling_chemicals"
        )
        chain = [_fact("逐人 PPE 预检查", person, {
            "source": source, "check_type": check_type,
            "visible": person.get("visible"), "face_visible": person.get("face_visible"),
            "hands_visible": person.get("hands_visible"), "body_visible": person.get("body_visible"),
            **states,
        })]
        if activity:
            chain.append(_fact("人员活动场景", person, {"activity": activity, "chemical_handling": handling}))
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
        elif missing and not handling and activity in _PPE_NON_CHEM_ACTIVITIES:
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人未戴" + "、".join(labels[key] for key in missing) + \
                f"，但场景为{activity}，未接触化学品/玻璃器皿"
            uncertainty = "非化学品操作场景下的 PPE 缺失不足以确认违规"
        elif (
            missing
            and set(missing) <= {"goggles"}
            and states.get("gloves") is None
            and activity == "observing"
            and not handling
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人仅未戴护目镜，处于观察姿态且手套情况不可见"
            uncertainty = "观察姿态下仅缺护目镜且手部 PPE 未知，不足以确认违规"
        elif (
            missing
            and set(missing) <= {"coat"}
            and person.get("face_visible") is False
            and not handling
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人仅未穿实验服，但面部/上身不可见"
            uncertainty = "人物上身不可见时仅缺实验服不足以确认违规"
        elif (
            missing
            and set(missing) <= {"goggles"}
            and states.get("gloves") is None
            and activity == "observing"
            and not handling
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人仅未戴护目镜，处于观察姿态且手套情况不可见"
            uncertainty = "观察姿态下仅缺护目镜且手部 PPE 未知，不足以确认违规"
        elif (
            missing
            and set(missing) <= {"coat"}
            and person.get("face_visible") is False
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人仅未穿实验服，但面部/上身不可见"
            uncertainty = "人物上身不可见时仅缺实验服不足以确认违规"
        elif (
            missing
            and set(missing) <= {"goggles"}
            and states.get("gloves") is True
            and states.get("coat") is not False
            and "显微镜" in _norm(" ".join(str(person.get(key) or "") for key in ("location", "evidence", "observation")))
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人未戴护目镜，但场景为显微镜观察且已戴手套"
            uncertainty = "显微镜观察场景下仅缺护目镜不足以确认违规"
        elif (
            missing
            and set(missing) <= {"gloves"}
            and states.get("goggles") is True
            and (
                person.get("holding_reagent") is not True
                or activity in {"microscope", "observing", "instrument_operation"}
            )
            and person.get("bare_arms") is not True
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人未戴手套，但已佩戴护目镜且未手持试剂/无裸露手臂"
            uncertainty = "仅缺手套且未确认接触化学品"
        elif (
            missing
            and set(missing) <= {"goggles"}
            and states.get("gloves") is True
            and states.get("coat") is not False
            and any(
                "biosafety" in _norm(str(item.get("name") or item.get("id") or ""))
                or "生物安全柜" in _norm(str(item.get("name") or item.get("evidence") or ""))
                for item in _rows(facts, "items")
            )
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人未戴护目镜，但位于生物安全柜内且已戴手套/穿实验服"
            uncertainty = "生物安全柜内操作仅缺护目镜不足以确认违规"
        elif (
            missing
            and not handling
            and activity == "microscope"
            and len(missing) == 1
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人未戴{labels[missing[0]]}，但场景为显微镜观察且仅缺单项"
            uncertainty = "显微镜观察场景下单项 PPE 缺失不足以确认违规"
        elif (
            missing
            and not handling
            and set(missing) <= {"gloves"}
            and states.get("goggles") is not False
            and person.get("face_visible") is False
        ):
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人仅未戴手套，面部不可见，且未观察到化学品操作/裸露手臂"
            uncertainty = "仅缺手套且未确认接触化学品"
        elif missing:
            status = "confirmed"
            severity = "high" if person.get("chemical_handling") is True and any(
                key in missing for key in ("goggles", "gloves")
            ) else "medium"
            evidence = f"第 {idx} 人清晰可见，未戴" + "、".join(labels[key] for key in missing)
            uncertainty = ""
            if unknown:
                uncertainty = "其余 PPE 项看不清：" + "、".join(labels[key] for key in unknown)
        else:
            status, severity = "uncertain", "uncertain"
            evidence = f"第 {idx} 人可见，但部分 PPE 无法辨认"
            uncertainty = "未知项：" + "、".join(labels[key] for key in unknown)
        out.append(_make_finding(
            facts, "RR-PPE-MISSING-001", status, severity, confidence,
            evidence, chain, location, uncertainty,
        ))
    return out


def _readable_label_conflict(item: Mapping[str, Any], items: List[Dict[str, Any]]) -> bool:
    """同画面存在可读标签、且其文本出现在本容器证据中时，视为“标签不可辨认”声明冲突。

    典型场景：同一排试剂瓶被模型拆成“样品瓶（readable, BIO BASIC）”与
    “未确认试剂（illegible）”，后者证据里又写着“贴有 BIO BASIC 标签，文字较小且模糊”。
    此时不能确认该容器标签缺失。
    """
    text = _norm(" ".join(str(item.get(key) or "") for key in ("evidence", "label_text", "observation")))
    if not text:
        return False
    for other in items:
        if other is item:
            continue
        label_text = str(other.get("label_text") or "").strip()
        status = _norm(other.get("label_status"))
        if len(label_text) < 3:
            continue
        if status in {"present", "readable", "clear"} or label_text:
            if label_text.lower() in text.lower():
                return True
    return False


def _reagent_rule(
    facts: Mapping[str, Any],
    items: List[Dict[str, Any]],
    identities: Dict[str, Dict[str, Any]],
    relations: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    foods = [(idx, item) for idx, item in enumerate(items) if _is_food(item)]
    for idx, item in enumerate(items):
        if not _is_reagent(item):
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
        ) -> None:
            candidates.append({
                "rule_id": rule_id, "status": status, "severity": severity,
                "confidence": conf, "evidence": evidence, "chain": chain,
                "uncertainty": uncertainty,
            })

        label_keys = (
            "label_status", "label_check_complete", "all_sides_checked", "label_text",
            "ghs_visible", "ocr_complete",
        )
        if any(key in item for key in label_keys):
            label_status = _norm(item.get("label_status"))
            label_text = str(item.get("label_text") or "").strip()
            checked = item.get("label_check_complete") is True or item.get("all_sides_checked") is True
            ghs_visible = item.get("ghs_visible")
            label_confidence = _confidence({"confidence": item.get("label_check_confidence")}, confidence)
            label_source = str(item.get("label_check_source") or _source(item))
            label_type = _norm(item.get("label_check_type"))
            label_trusted = _precheck_trusted(label_source, label_type, TRUSTED_LABEL_SOURCES)
            label_row = {"source": label_source, "check_type": label_type}
            chain = [_fact("容器", item, {"name": item.get("name"), "location": item.get("location")}),
                     _fact("逐容器标签预检查", label_row, {
                         "label_status": label_status, "label_check_complete": checked,
                         "label_text": label_text, "ghs_visible": ghs_visible,
                         "ocr_complete": item.get("ocr_complete"), "confidence": label_confidence,
                     })]

            def add_label(status: str, severity: str, evidence: str, uncertainty: str = "") -> None:
                add("RR-REAGENT-LABEL-001", status, severity, evidence, chain,
                    uncertainty, label_confidence)

            if label_status in {"present", "readable", "clear"} or (not label_status and label_text):
                pass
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
                elif checked and ghs_visible is False:
                    add_label("confirmed", "medium",
                              "逐容器预检查确认试剂容器标签缺失/脱落，且检查完整、无 GHS 反证")
                else:
                    add_label("uncertain", "uncertain",
                              "有标签缺失线索，但标签检查或 GHS 可见性事实不完整",
                              "缺少完整标签检查或 GHS 可见性事实")
            elif label_status in {"illegible", "unreadable"}:
                if label_text:
                    add_label("uncertain", "uncertain", "标签状态为无法辨认，但同时存在可读标签文本",
                              "标签事实冲突")
                elif ghs_visible is True:
                    add_label("uncertain", "uncertain",
                              "标签文字无法辨认，但容器上可见 GHS 危险标识",
                              "标签不可辨认但 GHS 标识可见，不能确认无标签")
                elif _readable_label_conflict(item, items):
                    add_label("uncertain", "uncertain",
                              "同画面存在可读标签的同类容器，本容器的标签不可辨认声明与可读标签事实冲突",
                              "同画面已有可读标签文本，不能确认标签缺失")
                elif any(cue in _item_text(item) for cue in (
                        "标签不可见", "看不到标签", "标签被手遮挡",
                        "无法看到标签", "未露出标签", "标签被手部遮挡", "标签被手指遮挡")):
                    add_label("uncertain", "uncertain",
                              "容器标签被遮挡/不可见，无法判断标签是否真实缺失",
                              "标签被遮挡，缺少正面完整可见的标签事实")
                elif checked:
                    add_label("confirmed", "medium",
                              "逐容器预检查确认试剂容器标签无法辨认，且检查完整")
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
        if open_state is True or (open_state is None and item.get("sealed") is False):
            hazard = identity["hazard_class"]
            severity = "high" if hazard in ACUTE_HAZARDS and item.get("near_people") is True else "medium"
            state_row = {"source": state_source, "check_type": state_type}
            chain = [_fact("试剂容器状态预检查", state_row, {
                "name": item.get("name"), "open": open_state, "sealed": item.get("sealed"),
                "confidence": state_confidence,
            }), _fact("危害类别", item, {"hazard_class": hazard, "verified": identity["verified"]})]
            open_label_status = _norm(item.get("label_status"))
            open_label_checked = (
                item.get("label_check_complete") is True
                or item.get("all_sides_checked") is True
            )
            open_ghs = item.get("ghs_visible")
            open_has_label_facts = any(key in item for key in label_keys)
            label_text_lower = str(item.get("label_text") or "").lower()
            if open_has_label_facts and (
                (open_label_status in {"illegible", "unreadable", "back_facing", "back"} and open_ghs is True)
                or (open_label_status in {"unknown", "unclear", ""} and not open_label_checked)
            ):
                add("RR-REAGENT-OPEN-001", "uncertain", "uncertain",
                    "容器开闭状态缺少可靠的标签/检查事实（标签不可辨或检查不完整）", chain,
                    "开闭状态与标签检查事实不匹配，不能确认敞口", state_confidence)
            elif any(cue in label_text_lower for cue in (
                "蒸馏水", "去离子水", "纯水", "超纯水", "纯化水",
                "distilled water", "deionized water", "di water",
            )):
                add("RR-REAGENT-OPEN-001", "rejected", "uncertain",
                    "标签显示为蒸馏水/去离子水等非危险物，不按试剂敞口报警", chain,
                    "标签显示为非危险水溶液", state_confidence)
            elif not state_trusted:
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

        if not candidates:
            continue
        confirmed = [candidate for candidate in candidates if candidate["status"] == "confirmed"]
        uncertain = [candidate for candidate in candidates if candidate["status"] == "uncertain"]
        rejected = [candidate for candidate in candidates if candidate["status"] == "rejected"]
        selected_group = confirmed or uncertain or rejected
        primary = max(selected_group, key=lambda candidate: SEVERITY_RANK[candidate["severity"]])
        status = primary["status"]
        severity = primary["severity"] if status == "confirmed" else "uncertain"
        conf = min(candidate["confidence"] for candidate in selected_group)
        evidence = _join(candidate["evidence"] for candidate in selected_group)
        uncertainty = _join(candidate["uncertainty"] for candidate in candidates if candidate["status"] != "confirmed")
        chain = [entry for candidate in selected_group for entry in candidate["chain"]]
        matched = [candidate["rule_id"] for candidate in candidates]
        out.append(_make_finding(
            facts, primary["rule_id"], status, severity, conf, evidence, chain,
            _location(item), uncertainty, matched,
        ))
    return out


def _spill_rule(facts: Mapping[str, Any], items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    observations: List[Dict[str, Any]] = []
    for key in ("spills", "obstructions"):
        observations.extend(_rows(facts, key))
    observations.extend(
        row for row in items
        if _norm(row.get("kind")) in (SPILL_KINDS - {"liquid"}) | OBSTRUCTION_KINDS
        or any(key in row for key in ("liquid_visible", "bounded", "reflection_only"))
    )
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
                location, uncertainty,
            ))

        if rule_id == "RR-SPILL-OBSTRUCTION-001":
            if row.get("obstructs") is False:
                emit("rejected", "uncertain", "该物品明确不构成通道阻塞")
                continue
            obst_text = _norm(" ".join(str(row.get(key) or "") for key in (
                "kind", "name", "evidence", "location", "observation",
            )))
            if any(cue in obst_text for cue in ("帘", "curtain", "门帘", "隔断", "屏风", "挡布")):
                emit("uncertain", "uncertain", "门帘/隔断类悬挂物不属于通道障碍，不足以确认阻塞",
                     "悬挂帘布/隔断不按通道障碍报警")
                continue
            path_impact = any(row.get(key) is True for key in ("in_walkway", "blocks_path", "blocks_exit"))
            if not _enough(confidence):
                emit("uncertain", "uncertain", "障碍物观测置信度不足", "置信度不足")
            elif row.get("obstructs") is True and path_impact:
                severity = "high" if row.get("blocks_exit") is True or row.get("blocks_path") is True else "medium"
                emit("confirmed", severity, "物品明确阻塞通道、行走路径或出口")
            else:
                emit("uncertain", "uncertain", "障碍物是否阻塞通道或缺少路径影响事实", "缺少可靠路径影响事实")
            continue

        if row.get("reflection_only") is True or _norm(row.get("appearance")) in {
            "reflection", "shadow", "texture", "floor_texture", "ground_texture",
        }:
            emit("rejected", "uncertain", "观测明确属于反光、阴影或地面纹理，不是液体滩")
            continue
        spill_text = _norm(" ".join(str(row.get(key) or "") for key in ("evidence", "location", "observation")))
        if any(cue in spill_text for cue in ("反光", "窗光", "亮带", "砖缝", "倒影", "阴影", "地面纹理", "瓷砖纹理")):
            emit("rejected", "uncertain", "证据描述为反光、窗光、阴影或地面纹理，不是液体滩")
            continue
        if kind in {"droplet", "drip", "dripping", "residue"} or any(
            cue in spill_text for cue in ("滴落", "液滴", "滴液", "挂滴", "冷凝水")
        ):
            emit("rejected", "uncertain", "局部液滴/挂滴/残留属于正常装置或器皿现象，不构成地面洒漏")
            continue
        if row.get("liquid_visible") is False:
            emit("rejected", "uncertain", "观测明确看不到液体")
            continue
        if row.get("contained") is True and row.get("leaking") is False:
            emit("rejected", "uncertain", "液体在接液容器内且未泄漏，不构成洒漏")
            continue
        if row.get("contained") is True and row.get("leaking") is not True:
            emit("uncertain", "uncertain", "液体位于接液容器内，但是否泄漏未知", "缺少 leaking 关键事实")
            continue
        if row.get("maintenance") is True:
            if row.get("warning_sign") is True:
                emit("rejected", "uncertain", "有警示标识的正常维护清理，不按洒漏报警")
            elif row.get("isolated") is True:
                emit("uncertain", "uncertain", "现场似为维护清理且已隔离，但缺少警示标识", "维护场景证据不足")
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


def evaluate_risk(facts: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """对结构化事实运行全部规则，返回可审计的候选 finding 列表。

    返回状态语义：
    - confirmed：所有关键事实齐全且通过排除条件；
    - uncertain：关键事实缺失、矛盾或置信度不足，置信度封顶 0.49；
    - rejected：命中明确排除条件，等级固定为 uncertain，避免污染风险统计。
    """
    if not isinstance(facts, Mapping):
        raise TypeError("facts 必须是对象")
    items = _link_ocr(normalize_item_rows(_rows(facts, "items")), _rows(facts, "ocr"))
    reagent_checks = _rows(facts, "reagent_checks") + _rows(facts, "reagent_prechecks")
    if "reagent_precheck" in facts:
        raw = facts.get("reagent_precheck")
        if isinstance(raw, Mapping):
            raw = raw.get("containers", [])
        reagent_checks.extend(_rows({"reagent_precheck": raw}, "reagent_precheck"))
    items = _link_reagent_checks(items, reagent_checks)
    inventory = _rows(facts, "inventory")
    identities = _identity_map(items, inventory, _rows(facts, "chemical_equalities"))
    relations = _relations(facts)

    findings: List[Dict[str, Any]] = []
    findings.extend(_flammable_rule(facts, items, identities, relations))
    findings.extend(_food_rule(facts, items))
    findings.extend(_ppe_rule(facts))
    findings.extend(_reagent_rule(facts, items, identities, relations))
    findings.extend(_spill_rule(facts, items))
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

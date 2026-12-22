"""实验室物品识别：仪器开放词汇 + 试剂标签 OCR 确认。

设计边界：
- 仪器尽量覆盖常见实验室物品，不在词表内的允许输出 other_instrument。
- 试剂绝不靠颜色/形状猜；只有 OCR 标签或独立人工确认才能确认名称。
  VLM 自报名（即使库存里也有同名）不是独立证据，不能据此确认。
- 识别失败不影响主风险分析流程，但会在报告里明确记录。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass
class LabItem:
    name: str
    category: str
    confidence: float = 0.0
    location: str = ""
    evidence: str = ""
    source: str = "vlm"
    label_text: str = ""
    inventory_id: str = ""
    uncertainty: str = ""
    source_images: List[str] = field(default_factory=list)
    frames_seen: int = 1
    bbox_xyxy: List[float] = field(default_factory=list)
    bbox_norm_xyxy: List[float] = field(default_factory=list)
    instance_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["id"] = self.instance_id
        return data


def _clamp_conf(value: Any, default: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(0.99, v))


def _norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip()).lower()


def _taxonomy_norm(text: Any) -> str:
    """Model labels use underscores/hyphens; taxonomy aliases use spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", str(text or "").strip())).lower()


def _reagent_observation_visible(row: Dict[str, Any]) -> bool:
    """登记表命中还必须有容器/可读标签证据，不能把火焰等对象确认为试剂。"""
    text = _norm(" ".join(str(row.get(key) or "") for key in ("evidence", "observation", "location")))
    non_container = any(cue in text for cue in ("火焰", "燃烧", "明火", "热源", "酒精灯", "本生灯"))
    container = any(cue in text for cue in ("瓶", "容器", "桶", "烧瓶", "试剂", "溶剂"))
    label_text = str(row.get("label_text") or "").strip()
    return not non_container and (container or bool(label_text))


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
OCR_MIN_CONFIDENCE = 0.7  # 与 crop_ocr_reentry 的默认最低置信度一致
# OCR 标签常在名称前后带形态/等级描述。这些词可以被安全剥离；
# 其余未知汉字一律不剥，避免把「硫酸铜」误认成「硫酸」。
_CN_ALIAS_PREFIX_QUALIFIERS = tuple(sorted({
    "无水", "工业", "医用", "药用", "分析纯", "化学纯", "优级纯", "色谱纯",
    "高纯", "实验试剂", "试剂级", "实验室用", "浓", "稀", "纯", "冰", "发烟",
    "的", "级",
}, key=len, reverse=True))
_CN_ALIAS_SUFFIX_QUALIFIERS = tuple(sorted({
    "水溶液", "标准溶液", "标准品", "标准物质", "溶液", "试剂", "固体",
    "晶体", "粉末", "液体", "试剂级", "分析纯", "化学纯", "优级纯",
    "色谱纯", "消毒液", "消毒剂", "原液", "母液", "储存液",
}, key=len, reverse=True))


def _strip_cn_alias_qualifiers(run: str) -> str:
    """Only strip whitelisted label qualifiers; never strip an unknown chemical suffix."""
    changed = True
    while changed:
        changed = False
        for prefix in _CN_ALIAS_PREFIX_QUALIFIERS:
            if len(run) > len(prefix) and run.startswith(prefix):
                run = run[len(prefix):]
                changed = True
                break
        for suffix in _CN_ALIAS_SUFFIX_QUALIFIERS:
            if len(run) > len(suffix) and run.endswith(suffix):
                run = run[:-len(suffix)]
                changed = True
                break
    return run


def _chinese_alias_hit(text: str, alias: str) -> bool:
    """A Chinese alias must be the whole name, allowing only known label qualifiers.

    `硫酸` must not match `无水硫酸铜` (a different substance), while
    `无水乙醇` / `稀盐酸` / `乙醇溶液` should still match their reagent.
    """
    for match in re.finditer(re.escape(alias), text):
        start, end = match.span()
        run_start = start
        while run_start > 0 and _CJK_RE.match(text[run_start - 1]):
            run_start -= 1
        run_end = end
        while run_end < len(text) and _CJK_RE.match(text[run_end]):
            run_end += 1
        run = text[run_start:run_end]
        # R2-SRC-LAB-03：alias 自带限定词（无水乙醇/乙醇溶液）时先做精确相等，否则剥完永远不等。
        if run == alias or _strip_cn_alias_qualifiers(run) == alias:
            return True
    return False


def _alias_hit(text: str, alias: str) -> bool:
    """中文整名（仅剥白名单限定词）；英文/化学式用边界，避免 NaCl 命中无关长词。"""
    alias = _norm(alias)
    text = _norm(text)
    if not alias:
        return False
    if _CJK_RE.search(alias):
        return _chinese_alias_hit(text, alias)
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


def _valid_bbox(values: Any) -> List[float]:
    if not isinstance(values, (list, tuple)) or len(values) != 4:
        return []
    try:
        box = [float(value) for value in values]
    except (TypeError, ValueError):
        return []
    if not all(math.isfinite(value) for value in box):
        return []
    if box[2] <= box[0] or box[3] <= box[1]:
        return []
    return box


def _normalize_bbox(values: Any, width: int = 1, height: int = 1) -> Tuple[List[float], List[float]]:
    """保留合法原始框，同时返回 0~1 归一化框；支持像素和归一化两种输入。

    Fail-closed for out-of-frame pixel boxes: a VLM box with any coordinate outside
    the real image bounds is rejected (both raw and normalized), instead of clamping
    it into a plausible-looking tiny 0..1 box or letting the invalid raw box flow on.
    """
    box = _valid_bbox(values)
    if not box:
        return [], []
    if all(0.0 <= value <= 1.0 for value in box):
        norm = [max(0.0, min(1.0, value)) for value in box]
    elif width > 1 and height > 1:
        if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
            return [], []
        norm = [
            max(0.0, min(1.0, box[0] / width)),
            max(0.0, min(1.0, box[1] / height)),
            max(0.0, min(1.0, box[2] / width)),
            max(0.0, min(1.0, box[3] / height)),
        ]
    else:
        return box, []
    return box, norm


def _polygon_bbox(points: Any) -> List[float]:
    if not isinstance(points, (list, tuple)) or not points:
        return []
    try:
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
    except (TypeError, ValueError, IndexError):
        return []
    return _valid_bbox([min(xs), min(ys), max(xs), max(ys)])


def _image_size(image_path: Path) -> Tuple[int, int]:
    try:
        from PIL import Image  # type: ignore

        with Image.open(image_path) as image:
            return int(image.width), int(image.height)
    except Exception:  # noqa: BLE001
        return 1, 1


def _bbox_area(box: List[float]) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def _intersection_area(a: List[float], b: List[float]) -> float:
    width = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return width * height


def _bbox_iou(a: List[float], b: List[float]) -> float:
    union = _bbox_area(a) + _bbox_area(b) - _intersection_area(a, b)
    return _intersection_area(a, b) / union if union > 0 else 0.0


def _bbox_center(box: List[float]) -> Tuple[float, float]:
    return (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0


def _center_distance(a: List[float], b: List[float]) -> float:
    ax, ay = _bbox_center(a)
    bx, by = _bbox_center(b)
    extent = max(1.0, *(abs(value) for value in (*a, *b)))
    return math.hypot(ax - bx, ay - by) / extent


def _center_inside(inner: List[float], outer: List[float]) -> bool:
    x, y = _bbox_center(inner)
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def _item_bbox(item: Any) -> List[float]:
    if isinstance(item, dict):
        return _valid_bbox(item.get("bbox_norm_xyxy")) or _valid_bbox(item.get("bbox_xyxy") or item.get("bbox"))
    return _valid_bbox(item.bbox_norm_xyxy) or _valid_bbox(item.bbox_xyxy)


def _item_name(item: Any) -> str:
    return str(item.get("name") or "") if isinstance(item, dict) else str(item.name or "")


def _item_category(item: Any) -> str:
    return str(item.get("category") or "") if isinstance(item, dict) else str(item.category or "")


def _compatible_items(a: Any, b: Any) -> bool:
    if _item_category(a) != _item_category(b):
        return False
    if _item_category(a) == "试剂":
        # 同名，或一方尚未确认，才可能指向同一瓶；两个已确认的不同试剂
        # 即使框重叠（跨帧误识别/不同标签）也不能合并。
        names = {_item_name(a), _item_name(b)}
        return len(names) == 1 or "未确认试剂" in names
    return _item_name(a) == _item_name(b)


def _fallback_key(item: Any) -> Tuple[str, ...]:
    category = _item_category(item)
    return (category,) if category == "试剂" else (_item_name(item), category)


def _geometry_score(a: List[float], b: List[float]) -> Optional[Tuple[float, float, float, float]]:
    """返回可按大小排序的几何匹配分；低相关返回 None。"""
    iou = _bbox_iou(a, b)
    distance = _center_distance(a, b)
    intersection = _intersection_area(a, b)
    coverage = max(
        intersection / _bbox_area(a) if _bbox_area(a) else 0.0,
        intersection / _bbox_area(b) if _bbox_area(b) else 0.0,
    )
    inside = float(_center_inside(a, b) or _center_inside(b, a))
    if iou >= 0.45 or (inside and distance <= 0.15) or (coverage >= 0.8 and distance <= 0.2):
        return iou, inside, -distance, coverage
    return None


def _ocr_match_score(label: List[float], container: List[float]) -> Optional[Tuple[float, float, float, float]]:
    """OCR 标签通常远小于容器，优先包含关系，再比较覆盖率和距离。"""
    intersection = _intersection_area(label, container)
    coverage = intersection / _bbox_area(label) if _bbox_area(label) else 0.0
    iou = _bbox_iou(label, container)
    distance = _center_distance(label, container)
    inside = float(_center_inside(label, container))
    if inside or coverage >= 0.5 or iou >= 0.15:
        return inside, coverage, -distance, iou
    return None


def _combine_sources(*sources: str) -> str:
    parts: List[str] = []
    for source in sources:
        for part in str(source or "").split("+"):
            if part and part not in parts:
                parts.append(part)
    return "+".join(parts)


def _join_text(old: Any, new: Any) -> str:
    old_text = str(old or "").strip()
    new_text = str(new or "").strip()
    if not old_text:
        return new_text
    if not new_text or new_text in old_text:
        return old_text
    return (old_text + "；" + new_text).strip("；")


def _make_instance_id(name: str, category: str, bbox: List[float], occurrence: int = 0) -> str:
    geometry = ",".join(f"{value:.3f}" for value in bbox) if bbox else f"none:{occurrence}"
    raw = f"{category}\0{name}\0{geometry}".encode("utf-8")
    return "inst_" + hashlib.sha1(raw).hexdigest()[:16]


def _assign_instance_ids(items: List[LabItem]) -> None:
    occurrences: Counter = Counter()
    for item in items:
        key = (item.name, item.category)
        occurrence = occurrences[key]
        occurrences[key] += 1
        if not item.instance_id:
            item.instance_id = _make_instance_id(item.name, item.category, _item_bbox(item), occurrence)


def _merge_observation(
    old: LabItem, new: LabItem, confirm_reagent: bool = False, confirmed_source: str = "ocr_label",
) -> None:
    old.confidence = max(old.confidence, new.confidence)
    old.source = _combine_sources(old.source, new.source)
    old.evidence = _join_text(old.evidence, new.evidence)
    if confirm_reagent:
        old.name = new.name
        old.category = "试剂"
        old.source = confirmed_source
        old.label_text = new.label_text or old.label_text
        old.inventory_id = new.inventory_id or old.inventory_id
        old.uncertainty = ""
    else:
        old.label_text = _join_text(old.label_text, new.label_text)
        old.inventory_id = _join_text(old.inventory_id, new.inventory_id)
        old.uncertainty = _join_text(old.uncertainty, new.uncertainty)
        if old.name == "未确认试剂" and new.name != "未确认试剂" and new.source == "inventory":
            old.name = new.name
            old.source = "inventory"
            old.uncertainty = ""
    if not old.location and new.location:
        old.location = new.location
    if not _item_bbox(old) and _item_bbox(new):
        old.bbox_xyxy = list(new.bbox_xyxy)
        old.bbox_norm_xyxy = list(new.bbox_norm_xyxy)


def _dedupe_items(items: List[LabItem]) -> List[LabItem]:
    """只删除几何上几乎重合的重复框；遮挡或相邻实例必须保留。"""
    kept: List[LabItem] = []
    for item in sorted(items, key=lambda row: row.confidence, reverse=True):
        duplicate = None
        item_box = _item_bbox(item)
        for old in kept:
            old_box = _item_bbox(old)
            if item_box and old_box and _compatible_items(old, item) and _bbox_iou(old_box, item_box) >= 0.6:
                duplicate = old
                break
        if duplicate is None:
            kept.append(item)
        else:
            _merge_observation(duplicate, item)
    return kept


def fuse_lab_items(
    yolo_items: Iterable[LabItem],
    vlm_items: Iterable[LabItem],
    ocr_items: Iterable[LabItem],
) -> List[LabItem]:
    """按几何关系融合 YOLO/VLM/OCR，保留每个物理实例。"""
    yolo_items = _dedupe_items(list(yolo_items))
    vlm_items = _dedupe_items(list(vlm_items))
    ocr_items = _dedupe_items(list(ocr_items))
    _assign_instance_ids(yolo_items)
    merged = list(yolo_items)
    merged_key_counts = Counter(_fallback_key(item) for item in merged)
    vlm_no_bbox_counts = Counter(_fallback_key(item) for item in vlm_items if not _item_bbox(item))
    matched_vlm = set()

    for item in vlm_items:
        candidates = []
        item_box = _item_bbox(item)
        for index, old in enumerate(merged):
            if index in matched_vlm or not _compatible_items(old, item):
                continue
            old_box = _item_bbox(old)
            if item_box and old_box:
                score = _geometry_score(item_box, old_box)
                if score is not None:
                    candidates.append((score, index))
        if candidates:
            _, index = max(candidates, key=lambda pair: pair[0])
            _merge_observation(
                merged[index], item,
                confirm_reagent=item.source == "inventory" and item.name != "未确认试剂",
                confirmed_source="inventory",
            )
            matched_vlm.add(index)
            continue

        key = _fallback_key(item)
        if not item_box and vlm_no_bbox_counts[key] == 1 and merged_key_counts[key] == 1:
            index = next(
                idx for idx, old in enumerate(merged)
                if idx not in matched_vlm and _fallback_key(old) == key
            )
            _merge_observation(
                merged[index], item,
                confirm_reagent=item.source == "inventory" and item.name != "未确认试剂",
                confirmed_source="inventory",
            )
            matched_vlm.add(index)
            continue

        merged.append(item)
        merged_key_counts[key] += 1

    # 标签框通常小于容器框，用“包含/覆盖率/中心距离”而不是单纯 IoU。
    # 全局贪心一对一匹配，避免两个相邻标签抢同一个容器。
    ocr_pairs = []
    for ocr_index, ocr in enumerate(ocr_items):
        label_box = _item_bbox(ocr)
        if not label_box:
            continue
        for item_index, old in enumerate(merged):
            if old.category != "试剂":
                continue
            container_box = _item_bbox(old)
            if not container_box:
                continue
            score = _ocr_match_score(label_box, container_box)
            if score is not None:
                ocr_pairs.append((score, ocr_index, item_index))
    ocr_pairs.sort(key=lambda row: (row[0], -row[1], -row[2]), reverse=True)
    used_ocr = set()
    used_containers = set()
    for _score, ocr_index, item_index in ocr_pairs:
        if ocr_index in used_ocr or item_index in used_containers:
            continue
        _merge_observation(merged[item_index], ocr_items[ocr_index], confirm_reagent=True)
        used_ocr.add(ocr_index)
        used_containers.add(item_index)
    for index, item in enumerate(ocr_items):
        if index in used_ocr:
            continue
        item.uncertainty = _join_text(item.uncertainty, "OCR 标签区域未关联到试剂容器，保留为独立标签")
        merged.append(item)

    _assign_instance_ids(merged)
    return merged


class LabItemRecognizer:
    def __init__(
        self,
        llm,
        taxonomy_path: Path,
        inventory_path: Optional[Path] = None,
        use_ocr: bool = True,
        yolo_detector=None,
    ):
        self.llm = llm
        self.use_ocr = use_ocr
        self.yolo_detector = yolo_detector
        self.taxonomy = json.loads(Path(taxonomy_path).read_text(encoding="utf-8"))
        self.instruments: List[Dict[str, Any]] = list(self.taxonomy.get("instruments") or [])
        self.reagents: List[Dict[str, Any]] = list(self.taxonomy.get("reagents") or [])
        self.categories = list(self.taxonomy.get("categories") or [])
        self.safety_rules = list(self.taxonomy.get("safety_rules") or [])
        self.inventory: List[Dict[str, Any]] = []
        if inventory_path and Path(inventory_path).exists():
            try:
                self.inventory = json.loads(Path(inventory_path).read_text(encoding="utf-8")).get("items", [])
            except Exception:
                self.inventory = []

        self._instrument_map: Dict[str, Dict[str, Any]] = {}
        for item in self.instruments:
            for key in [item.get("name"), *(item.get("aliases") or [])]:
                if key:
                    self._instrument_map[_taxonomy_norm(key)] = item

        # 登记表可扩展内置试剂词表：用户新登记的试剂名/不冲突别名也参与
        # OCR 匹配与归一；只补 taxonomy 中没有的键，避免覆盖内置别名。
        known_reagent_keys = {
            _norm(key)
            for item in self.reagents
            for key in [item.get("name"), *(item.get("aliases") or [])]
            if key
        }
        for inv in self.inventory:
            if not isinstance(inv, dict):
                continue
            name = str(inv.get("name") or "").strip()
            if not name or _norm(name) in known_reagent_keys:
                continue
            own_keys = {_norm(name)}
            aliases: List[str] = []
            for alias in inv.get("aliases") or []:
                alias = str(alias).strip()
                norm_alias = _norm(alias)
                if alias and norm_alias not in known_reagent_keys and norm_alias not in own_keys:
                    aliases.append(alias)
                    own_keys.add(norm_alias)
            self.reagents.append({
                "name": name,
                "aliases": aliases,
                "hazard_class": inv.get("hazard_class") or "",
                "source": "inventory",
            })
            known_reagent_keys.update(own_keys)

        self._reagent_map: Dict[str, Dict[str, Any]] = {}
        for item in self.reagents:
            for key in [item.get("name"), *(item.get("aliases") or [])]:
                if key:
                    self._reagent_map[_norm(key)] = item

    # ------------------------------------------------------------ prompt
    def _taxonomy_prompt(self) -> str:
        lines = []
        for category in self.categories:
            names = [x["name"] for x in self.instruments if x.get("category") == category]
            if names:
                lines.append(f"- {category}：" + "、".join(names))
        reagent_lines = []
        for item in self.reagents:
            reagent_lines.append(f"{item['name']}（{' / '.join(item.get('aliases', [])[:3])}）")
        lines.append("- 少量可确认试剂：" + "；".join(reagent_lines))
        lines.append("- 安全约束：" + "；".join(self.safety_rules))
        return "\n".join(lines)

    def _build_prompt(self) -> str:
        return (
            "你是高校实验室物品识别助手。请只输出 JSON，不要输出解释。\n"
            "任务：列出画面中能确认的实验室仪器、玻璃器皿、安全设施和试剂。\n"
            "要求：\n"
            "1. 仪器尽量全面；不在词表内的仪器输出 category=其他仪器，并在 evidence 中描述外观与位置。\n"
            "2. 试剂只能凭清晰标签或人工登记表确认；标签不清、遮挡或只看到部分字符时，"
            "输出 name=未确认试剂、category=试剂、uncertainty 说明原因。\n"
            "3. 禁止根据容器颜色、形状或位置猜测试剂名称。\n"
            "4. 每项包含 name、category、confidence(0~1)、location、evidence、label_text、uncertainty、"
            "bbox_xyxy=[x1,y1,x2,y2]（图像像素坐标；无法定位时省略）。\n"
            "5. 同一画面中的多个同类物体必须逐项输出，禁止按名称合并；最多输出 40 项；看不清的不要硬报。\n\n"
            "参考词表：\n" + self._taxonomy_prompt() + "\n\n"
            "输出格式：{\"items\": [{\"name\": \"...\", \"category\": \"...\", \"confidence\": 0.0, "
            "\"location\": \"...\", \"evidence\": \"...\", \"label_text\": \"...\", \"uncertainty\": \"...\", "
            "\"bbox_xyxy\": [0, 0, 100, 100]}]}"
        )

    # ------------------------------------------------------------ inventory
    def _inventory_match(self, name: str, aliases: Iterable[str] = ()) -> Optional[Dict[str, Any]]:
        keys = [name, *aliases]
        for inv in self.inventory:
            inv_keys = [inv.get("name"), *(inv.get("aliases") or [])]
            for a in keys:
                for b in inv_keys:
                    if a and b and _alias_hit(str(a), str(b)):
                        return inv
        return None

    def _canonical_instrument(self, name: str) -> Optional[Dict[str, Any]]:
        return self._instrument_map.get(_taxonomy_norm(name))

    def _canonical_reagent(self, name: str) -> Optional[Dict[str, Any]]:
        direct = self._reagent_map.get(_norm(name))
        if direct:
            return direct
        for item in self.reagents:
            if any(_alias_hit(name, alias) for alias in item.get("aliases", [])):
                return item
        return None

    # ------------------------------------------------------------ OCR
    def _ocr_reagents(self, image_path: Path) -> Tuple[List[LabItem], str]:
        if not self.use_ocr:
            return [], "OCR 已关闭"
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore
            from PIL import Image  # type: ignore
        except Exception as exc:  # noqa: BLE001
            return [], f"OCR 不可用：{exc}"

        try:
            engine = RapidOCR()
            result, _elapsed = engine(str(image_path))
            with Image.open(image_path) as im:
                width, height = im.size
        except Exception as exc:  # noqa: BLE001
            return [], f"OCR 执行失败：{exc}"

        blocks = []
        for row in result or []:
            try:
                box, text, score = row[0], str(row[1]).strip(), float(row[2])
            except Exception:  # noqa: BLE001
                continue
            if text and score >= OCR_MIN_CONFIDENCE:
                blocks.append((box, text, score))

        items: List[LabItem] = []
        for box, text, score in blocks:
            matches = [
                reagent for reagent in self.reagents
                if any(_alias_hit(text, alias) for alias in [reagent.get("name"), *(reagent.get("aliases") or [])])
            ]
            if not matches:
                continue
            reagent = max(matches, key=lambda row: max(
                (len(str(alias)) for alias in [row.get("name"), *(row.get("aliases") or [])] if alias),
                default=0,
            ))
            label_box = _polygon_bbox(box)
            raw_box, norm_box = _normalize_bbox(label_box, width, height)
            try:
                cx = sum(float(point[0]) for point in box) / len(box) / max(1, width)
                cy = sum(float(point[1]) for point in box) / len(box) / max(1, height)
                location = f"标签区域({cx:.0%},{cy:.0%})"
            except Exception:  # noqa: BLE001
                location = "标签区域"
            inv = self._inventory_match(reagent["name"], reagent.get("aliases", []))
            items.append(LabItem(
                name=reagent["name"],
                category="试剂",
                confidence=_clamp_conf(score, 0.8),
                location=location,
                evidence=f"OCR 读到标签「{text}」，命中试剂词表",
                source="ocr_label",
                label_text=text,
                inventory_id=str(inv.get("item_id") or "") if inv else "",
                uncertainty="",
                bbox_xyxy=raw_box,
                bbox_norm_xyxy=norm_box,
            ))
        items = _dedupe_items(items)
        return items, f"OCR 完成，读取 {len(blocks)} 个文本块，确认 {len(items)} 个试剂标签"

    # ------------------------------------------------------------ VLM
    def _vlm_items(self, image_path: Path) -> Tuple[List[LabItem], str]:
        prompt = self._build_prompt()
        try:
            data = self.llm.analyze_images(prompt, [image_path], task="lab_inventory")
            if not isinstance(data, dict):
                raise TypeError("返回不是 JSON 对象")
        except Exception as exc:  # noqa: BLE001
            retry_prompt = prompt + (
                "\n上一次返回的 JSON 被截断或无法解析。请只重新输出完整、可解析的 JSON，"
                "items 最多 20 项，不要解释，不要省略 confidence。"
            )
            try:
                data = self.llm.analyze_images(
                    retry_prompt, [image_path], task="lab_inventory_retry",
                )
                if not isinstance(data, dict):
                    raise TypeError("重试返回不是 JSON 对象")
            except Exception as retry_exc:  # noqa: BLE001
                return [], f"视觉模型物品识别失败：{exc}；JSON 定点重试失败：{retry_exc}"
        raw = data.get("items") or data.get("lab_items") or []
        if not isinstance(raw, list):
            return [], "视觉模型返回的 items 不是列表"

        width, height = _image_size(image_path)
        items: List[LabItem] = []
        for idx, row in enumerate(raw[:40]):
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            category = str(row.get("category") or "").strip()
            label_text = str(row.get("label_text") or "").strip()
            uncertainty = str(row.get("uncertainty") or "").strip()
            evidence = str(row.get("evidence") or "").strip()
            location = str(row.get("location") or "").strip()
            confidence = _clamp_conf(row.get("confidence"), 0.5)
            bbox = row.get("bbox_xyxy") or row.get("bbox") or row.get("xyxy") or []
            raw_box, norm_box = _normalize_bbox(bbox, width, height)

            reagent = self._canonical_reagent(name)
            if reagent or category in ("试剂", "实验试剂", "reagent"):
                # VLM 自报名（乃至自报 label_text）不是独立证据：库存命中只是用
                # 同一个自报名反查，不能据此确认。名称确认只由本地 OCR 标签或
                # 独立人工确认完成（OCR 标签在 recognize() 的 fuse 中合并）。
                # 保留 VLM 自报的 label_text 供人工复核，但绝不用库存名回填。
                name = "未确认试剂"
                category = "试剂"
                source = "vlm_unconfirmed"
                inventory_id = ""
                uncertainty = (uncertainty + "；" if uncertainty else "") + "试剂名称未经 OCR 标签或人工确认"
                items.append(LabItem(
                    name=name, category=category, confidence=confidence,
                    location=location, evidence=evidence, source=source,
                    label_text=label_text, inventory_id=inventory_id, uncertainty=uncertainty,
                    bbox_xyxy=raw_box, bbox_norm_xyxy=norm_box,
                ))
                continue

            instrument = self._canonical_instrument(name)
            if instrument:
                name = instrument["name"]
                category = instrument.get("category") or category or "其他仪器"
            else:
                category = "其他仪器"
                uncertainty = (uncertainty + "；" if uncertainty else "") + "不在内置词表，按开放词汇保留"
            items.append(LabItem(
                name=name, category=category or "其他仪器", confidence=confidence,
                location=location, evidence=evidence, source="vlm",
                label_text=label_text, uncertainty=uncertainty,
                bbox_xyxy=raw_box, bbox_norm_xyxy=norm_box,
            ))
        return items, f"视觉模型返回 {len(items)} 项物品"

    # ------------------------------------------------------------ YOLO
    def _yolo_items(self, image_path: Path) -> Tuple[List[LabItem], str]:
        if self.yolo_detector is None or not getattr(self.yolo_detector, "available", False):
            return [], "本地实验室 YOLO 不可用"
        try:
            detections = self.yolo_detector.detect(image_path)
        except Exception as exc:  # noqa: BLE001
            return [], f"本地实验室 YOLO 执行失败：{exc}"
        width, height = _image_size(image_path)

        reagent_container_labels = {
            "reagent_bottle", "reagent bottle", "reagent container", "bottle", "试剂瓶", "未确认试剂容器",
        }
        items: List[LabItem] = []
        for det in detections:
            label = str(det.get("label") or "").strip()
            if not label:
                continue
            bbox = det.get("bbox_xyxy") or det.get("bbox") or []
            raw_box, norm_box = _normalize_bbox(bbox, width, height)
            location = ""
            if norm_box:
                cx = (norm_box[0] + norm_box[2]) / 2
                cy = (norm_box[1] + norm_box[3]) / 2
                location = f"画面({cx:.0%},{cy:.0%})"
            confidence = _clamp_conf(det.get("confidence"), 0.5)
            if _norm(label) in reagent_container_labels:
                items.append(LabItem(
                    name="未确认试剂", category="试剂", confidence=confidence,
                    location=location, evidence=f"YOLO 检测到试剂容器（{label}）",
                    source="yolo", uncertainty="容器已定位，试剂名称必须由 OCR 标签或登记表确认",
                    bbox_xyxy=raw_box,
                    bbox_norm_xyxy=norm_box,
                ))
                continue
            instrument = self._canonical_instrument(label)
            if instrument:
                name = instrument["name"]
                category = instrument.get("category") or "其他仪器"
            else:
                name, category = label, "其他仪器"
            items.append(LabItem(
                name=name, category=category, confidence=confidence,
                location=location, evidence=f"YOLO 检测到 {label}",
                source="yolo", bbox_xyxy=raw_box,
                bbox_norm_xyxy=norm_box,
            ))
        return items, f"本地 YOLO 检测到 {len(items)} 个目标"

    # ------------------------------------------------------------ public
    def recognize(self, image_path: Path) -> Tuple[List[LabItem], str]:
        image_path = Path(image_path)
        if getattr(self.llm, "is_simulated", False):
            return [], "模拟模式：未进行真实实验室物品识别"

        yolo_items, yolo_note = self._yolo_items(image_path)
        ocr_items, ocr_note = self._ocr_reagents(image_path)
        vlm_items, vlm_note = self._vlm_items(image_path)

        items = fuse_lab_items(yolo_items, vlm_items, ocr_items)
        note = "；".join(x for x in (yolo_note, vlm_note, ocr_note) if x)
        return items, note


def _merge_dict_rows(old: Dict[str, Any], new: Dict[str, Any]) -> None:
    old["confidence"] = max(float(old.get("confidence") or 0), float(new.get("confidence") or 0))
    old_source = str(old.get("source") or "")
    new_source = str(new.get("source") or "")
    trusted_sources = {"ocr", "ocr_label", "inventory", "registry", "manual", "manual_registry"}
    if new_source in trusted_sources:
        old["source"] = new_source
    elif old_source not in trusted_sources:
        old["source"] = _combine_sources(old_source, new_source)
    old["evidence"] = _join_text(old.get("evidence"), new.get("evidence"))
    if (old.get("name") == "未确认试剂"
            and new.get("name") not in (None, "", "未确认试剂")
            and new.get("category") == "试剂"
            and _reagent_observation_visible(new)):
        old["name"] = new["name"]
        old["uncertainty"] = ""
    for key in ("location", "label_text", "inventory_id", "uncertainty"):
        old[key] = _join_text(old.get(key), new.get(key))
    if not _item_bbox(old) and _item_bbox(new):
        for key in ("bbox_xyxy", "bbox_norm_xyxy", "bbox"):
            if new.get(key):
                old[key] = list(new[key])
    if not old.get("instance_id") and new.get("instance_id"):
        old["instance_id"] = new["instance_id"]
    if not old.get("id") and new.get("id"):
        old["id"] = new["id"]
    if old.get("instance_id"):
        old["id"] = old["instance_id"]
    images = list(old.get("source_images") or [])
    for image in new.get("source_images") or []:
        if image not in images:
            images.append(image)
    if images:
        old["source_images"] = images
        old["frames_seen"] = len(images)


def _dedupe_frame_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    kept: List[Dict[str, Any]] = []
    for row in sorted(rows, key=lambda item: float(item.get("confidence") or 0), reverse=True):
        duplicate = None
        row_box = _item_bbox(row)
        for old in kept:
            old_box = _item_bbox(old)
            if row_box and old_box and _compatible_items(old, row) and _bbox_iou(old_box, row_box) >= 0.6:
                duplicate = old
                break
        if duplicate is None:
            kept.append(row)
        else:
            _merge_dict_rows(duplicate, row)
    return kept


def _ensure_row_instance_id(row: Dict[str, Any], occurrences: Counter) -> None:
    if row.get("instance_id"):
        return
    key = (str(row.get("name") or ""), str(row.get("category") or ""))
    occurrence = occurrences[key]
    occurrences[key] += 1
    row["instance_id"] = _make_instance_id(key[0], key[1], _item_bbox(row), occurrence)
    row["id"] = row["instance_id"]


def merge_frame_items(frame_results: Iterable[Tuple[str, List[LabItem]]]) -> List[Dict[str, Any]]:
    """按实例 ID 与几何关系合并多帧结果；无几何时仅做唯一名称回退。"""
    merged: List[Dict[str, Any]] = []
    occurrences: Counter = Counter()
    for frame_name, items in frame_results:
        rows = [item.to_dict() if hasattr(item, "to_dict") else dict(item) for item in items]
        for row in rows:
            row["source_images"] = []
            row["frames_seen"] = 0
        rows = _dedupe_frame_rows(rows)
        frame_key_counts = Counter(_fallback_key(row) for row in rows)
        merged_key_counts = Counter(_fallback_key(row) for row in merged)
        pairs = []
        for row_index, row in enumerate(rows):
            instance_id = str(row.get("instance_id") or "")
            for old_index, old in enumerate(merged):
                if (instance_id and old.get("instance_id") == instance_id
                        and _compatible_items(old, row)):
                    pairs.append(((4, 0.0, 0.0, 0.0, 0.0), row_index, old_index))
                    continue
                if not _compatible_items(old, row):
                    continue
                row_box, old_box = _item_bbox(row), _item_bbox(old)
                if row_box and old_box:
                    score = _geometry_score(row_box, old_box)
                    if score is not None:
                        pairs.append(((3, *score), row_index, old_index))
                else:
                    key = _fallback_key(row)
                    if frame_key_counts[key] == 1 and merged_key_counts[key] == 1:
                        pairs.append(((2, 0.0, 0.0, 0.0, 0.0), row_index, old_index))
        pairs.sort(key=lambda row: (row[0], -row[1], -row[2]), reverse=True)
        used_rows = set()
        used_old = set()
        for _score, row_index, old_index in pairs:
            if row_index in used_rows or old_index in used_old:
                continue
            row = rows[row_index]
            old = merged[old_index]
            _merge_dict_rows(old, row)
            if frame_name not in old["source_images"]:
                old["source_images"].append(frame_name)
            old["frames_seen"] = len(old["source_images"])
            used_rows.add(row_index)
            used_old.add(old_index)
        for index, row in enumerate(rows):
            if index in used_rows:
                continue
            row["source_images"] = [frame_name]
            row["frames_seen"] = 1
            _ensure_row_instance_id(row, occurrences)
            merged.append(row)
    return sorted(
        merged,
        key=lambda row: (
            row.get("category", ""), -float(row.get("confidence") or 0),
            row.get("name", ""), row.get("instance_id", ""),
        ),
    )


def render_prompt_block(items: List[LabItem]) -> str:
    if not items:
        return "【实验室物品识别】本轮未识别出明确物品。"
    instruments = [x for x in items if x.category != "试剂"]
    reagents = [x for x in items if x.category == "试剂" and x.name != "未确认试剂"]
    unknown = [x for x in items if x.name == "未确认试剂"]
    parts = []
    if instruments:
        parts.append("仪器/设施：" + "、".join(f"{x.name}({x.confidence:.2f})" for x in instruments[:30]))
    if reagents:
        parts.append("试剂（标签/登记表确认）：" + "、".join(x.name for x in reagents))
    if unknown:
        parts.append(
            f"另有 {len(unknown)} 个未确认试剂容器（名称不可信，不要猜测）。"
            "请逐容器核对标签：若标签确实缺失、脱落或无法辨认，"
            "应按 reagent_management 上报并写明可见依据；"
            "若标签清晰只是名称未识别，不要误报。"
        )
    return "【实验室物品识别】" + "；".join(parts) + "。"

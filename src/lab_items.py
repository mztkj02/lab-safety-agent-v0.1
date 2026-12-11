"""实验室物品识别：仪器开放词汇 + 试剂标签 OCR/登记表确认。

设计边界：
- 仪器尽量覆盖常见实验室物品，不在词表内的允许输出 other_instrument。
- 试剂绝不靠颜色/形状猜；只有 OCR 标签或人工登记表命中才能确认名称。
- 识别失败不影响主风险分析流程，但会在报告里明确记录。
"""
from __future__ import annotations

import json
import re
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

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _clamp_conf(value: Any, default: float = 0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(0.99, v))


def _norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip()).lower()


def _alias_hit(text: str, alias: str) -> bool:
    """中文用子串；英文/化学式用边界，避免 NaCl 命中无关长词。"""
    alias = _norm(alias)
    text = _norm(text)
    if not alias:
        return False
    if re.search(r"[\u4e00-\u9fff]", alias):
        return alias in text
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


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
                    self._instrument_map[_norm(key)] = item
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
            "4. 每项包含 name、category、confidence(0~1)、location、evidence、label_text、uncertainty。\n"
            "5. 最多输出 40 项；看不清的不要硬报。\n\n"
            "参考词表：\n" + self._taxonomy_prompt() + "\n\n"
            "输出格式：{\"items\": [{\"name\": \"...\", \"category\": \"...\", \"confidence\": 0.0, "
            "\"location\": \"...\", \"evidence\": \"...\", \"label_text\": \"...\", \"uncertainty\": \"...\"}]}"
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
        return self._instrument_map.get(_norm(name))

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
            if text:
                blocks.append((box, text, score))

        items: List[LabItem] = []
        for reagent in self.reagents:
            best = None
            for box, text, score in blocks:
                if any(_alias_hit(text, alias) for alias in reagent.get("aliases", [])):
                    if best is None or score > best[2]:
                        best = (box, text, score)
            if best is None:
                continue
            box, text, score = best
            try:
                cx = sum(float(p[0]) for p in box) / len(box) / max(1, width)
                cy = sum(float(p[1]) for p in box) / len(box) / max(1, height)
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
            ))
        return items, f"OCR 完成，读取 {len(blocks)} 个文本块，确认 {len(items)} 种试剂"

    # ------------------------------------------------------------ VLM
    def _vlm_items(self, image_path: Path) -> Tuple[List[LabItem], str]:
        try:
            data = self.llm.analyze_images(self._build_prompt(), [image_path], task="lab_inventory")
        except Exception as exc:  # noqa: BLE001
            return [], f"视觉模型物品识别失败：{exc}"
        raw = data.get("items") or data.get("lab_items") or []
        if not isinstance(raw, list):
            return [], "视觉模型返回的 items 不是列表"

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

            reagent = self._canonical_reagent(name)
            if reagent or category in ("试剂", "实验试剂", "reagent"):
                inv = self._inventory_match(reagent["name"], reagent.get("aliases", [])) if reagent else None
                # 严格门控：VLM 自报试剂名不算确认，必须人工登记表命中；
                # 本地 OCR 标签会在 recognize() 里另行合并确认。
                if reagent and inv:
                    name = reagent["name"]
                    category = "试剂"
                    source = "inventory"
                    inventory_id = str(inv.get("item_id") or "")
                    if not label_text:
                        label_text = str(inv.get("name") or "")
                else:
                    name = "未确认试剂"
                    category = "试剂"
                    source = "vlm_unconfirmed"
                    inventory_id = ""
                    uncertainty = (uncertainty + "；" if uncertainty else "") + "试剂名称未经 OCR 标签或登记表确认"
                items.append(LabItem(
                    name=name, category=category, confidence=confidence,
                    location=location, evidence=evidence, source=source,
                    label_text=label_text, inventory_id=inventory_id, uncertainty=uncertainty,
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
        try:
            from PIL import Image  # type: ignore
            with Image.open(image_path) as im:
                width, height = im.size
        except Exception:  # noqa: BLE001
            width, height = 1, 1

        reagent_container_labels = {
            "reagent_bottle", "reagent container", "bottle", "试剂瓶", "未确认试剂容器",
        }
        items: List[LabItem] = []
        for det in detections:
            label = str(det.get("label") or "").strip()
            if not label:
                continue
            bbox = det.get("bbox_xyxy") or []
            location = ""
            if len(bbox) == 4 and width > 1 and height > 1:
                cx = (float(bbox[0]) + float(bbox[2])) / 2 / width
                cy = (float(bbox[1]) + float(bbox[3])) / 2 / height
                location = f"画面({cx:.0%},{cy:.0%})"
            confidence = _clamp_conf(det.get("confidence"), 0.5)
            if _norm(label) in reagent_container_labels:
                items.append(LabItem(
                    name="未确认试剂", category="试剂", confidence=confidence,
                    location=location, evidence=f"YOLO 检测到试剂容器（{label}）",
                    source="yolo", uncertainty="容器已定位，试剂名称必须由 OCR 标签或登记表确认",
                    bbox_xyxy=[float(v) for v in bbox],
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
                source="yolo", bbox_xyxy=[float(v) for v in bbox],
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

        # 合并顺序：YOLO 定位 -> VLM 开放词汇补充 -> OCR 确认试剂名称。
        merged: Dict[Tuple[str, str], LabItem] = {}
        for item in yolo_items:
            merged[(item.name, item.category)] = item
        for item in vlm_items:
            key = (item.name, item.category)
            if key in merged:
                old = merged[key]
                old.confidence = max(old.confidence, item.confidence)
                old.source = "yolo+vlm" if old.source == "yolo" else old.source
                old.location = item.location or old.location
                old.evidence = (old.evidence + "；" + item.evidence).strip("；")
                old.uncertainty = item.uncertainty or old.uncertainty
            else:
                merged[key] = item
        for item in ocr_items:
            key = (item.name, item.category)
            if key in merged:
                old = merged[key]
                old.confidence = max(old.confidence, item.confidence)
                old.source = "ocr_label"
                old.label_text = item.label_text or old.label_text
                old.inventory_id = item.inventory_id or old.inventory_id
                old.evidence = item.evidence or old.evidence
                old.location = item.location or old.location
                old.uncertainty = ""
            else:
                merged[key] = item
        items = list(merged.values())
        note = "；".join(x for x in (yolo_note, vlm_note, ocr_note) if x)
        return items, note


def merge_frame_items(frame_results: Iterable[Tuple[str, List[LabItem]]]) -> List[Dict[str, Any]]:
    """合并多帧识别结果，供报告与库存匹配使用。"""
    merged: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for frame_name, items in frame_results:
        for item in items:
            key = (item.name, item.category)
            if key not in merged:
                merged[key] = item.to_dict()
                merged[key]["source_images"] = [frame_name]
                merged[key]["frames_seen"] = 1
                continue
            row = merged[key]
            row["confidence"] = max(float(row.get("confidence") or 0), item.confidence)
            row["frames_seen"] = int(row.get("frames_seen") or 0) + 1
            if frame_name not in row["source_images"]:
                row["source_images"].append(frame_name)
            if item.location and item.location not in row.get("location", ""):
                row["location"] = (row.get("location", "") + "；" + item.location).strip("；")
            if item.label_text and item.label_text not in row.get("label_text", ""):
                row["label_text"] = (row.get("label_text", "") + "；" + item.label_text).strip("；")
            if item.inventory_id and item.inventory_id not in row.get("inventory_id", ""):
                row["inventory_id"] = (row.get("inventory_id", "") + "；" + item.inventory_id).strip("；")
            if item.uncertainty and item.uncertainty not in row.get("uncertainty", ""):
                row["uncertainty"] = (row.get("uncertainty", "") + "；" + item.uncertainty).strip("；")
    return sorted(merged.values(), key=lambda x: (x.get("category", ""), -float(x.get("confidence") or 0), x.get("name", "")))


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

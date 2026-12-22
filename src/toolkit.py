"""工具注册表：Agent 可自主选择的工具集合。

与旧版的区别：
- 旧版是流水线写死调用顺序（先抽帧、再检索规则、再检索案例），Agent 没有选择权。
- 新版把工具暴露成清单交给 Agent，由 Agent 在分析过程中主动提出 tool_requests，
  系统执行后把观察结果回灌给 Agent，形成“观察 -> 决策 -> 调工具 -> 再观察”的闭环。
  所有调用都会写入 reports/tool_calls.jsonl 并计入报告的调用成本。

可用工具：
    crop_region    局部裁剪放大，用于细看可疑区域
    detect_objects 目标检测（需要 ultralytics，可选）
    search_rules   安全规则检索
    search_cases   历史纠错案例检索
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from tools import CaseMemory, ImageCropper, SafetyRuleRetriever, ToolLogger
from risk_rules import normalize_item_rows

#: 给模型看的工具清单
TOOL_MANIFEST = """可用工具（需要时通过 tool_requests 主动申请调用，一次可申请多个）：
1. crop_region(left, top, right, bottom, tag)
   裁剪并放大图像中的某个区域后再仔细看。坐标是 0~1 的相对值，(0,0) 在左上角。
   适用场景：某个区域太小、太远、或细节看不清，需要放大确认。
   例：{"tool": "crop_region", "args": {"left": 0.1, "top": 0.3, "right": 0.5, "bottom": 0.9, "tag": "hands"}}
2. detect_objects()
   对当前图像做目标检测，返回检测到的物体类别、置信度与位置框。
   优先使用本项目的实验室 YOLO（仪器、玻璃器皿、安全设施、试剂容器）；
   权重缺失时回退到通用 COCO YOLO。试剂具体名称仍须由 OCR 标签或登记表确认。
   适用场景：需要确认画面里到底有没有某个具体物体。
3. search_rules(query)
   检索实验室安全规则库。适用场景：不确定某行为是否违规、需要找判定依据。
4. search_cases(risk_type)
   检索历史人工纠错案例。适用场景：想知道同类风险过去是怎么被纠正的。
5. read_text()
   识别图像中的中文/英文标牌、警示语、标签和设备型号，返回文字与位置。
   适用场景：需要确认画面里写了什么，例如「高压危险」「必须戴护目镜」。
6. search_kb()
   查知识库：返回这张图在轻量视觉先验下的类别概率，以及历史标注里最相似的 3 个样本。
   适用场景：拿不准画面像哪类风险、或想看看类似的图当时是怎么标的。

如果当前信息已经足够，就不要申请工具，直接把 tool_requests 置为空数组。
每次申请都要带上 reason 字段，用一句话说明「为什么需要这个工具、想确认什么」；
没有 reason 的申请会被视为无效。
最多允许 {max_rounds} 轮工具调用；单轮最多执行 4 个申请，多出的会收到拒绝说明。"""


@dataclass
class ToolResult:
    tool: str
    args: Dict[str, Any]
    ok: bool
    observation: str
    summary: str
    new_images: List[Path] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)


class ToolRegistry:
    def __init__(
        self,
        project_root: Path,
        logger: ToolLogger,
        rules: SafetyRuleRetriever,
        memory: CaseMemory,
        work_dir: Path,
        max_rounds: int = 1,
        enabled: Optional[Dict[str, bool]] = None,
    ):
        self.project_root = project_root
        self.logger = logger
        self.rules = rules
        self.memory = memory
        self.work_dir = work_dir
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.max_rounds = max_rounds
        self._object_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._rule_cache: Dict[str, List[Dict[str, Any]]] = {}
        self._case_cache: Dict[str, List[Dict[str, Any]]] = {}
        self.cropper = ImageCropper(work_dir / "crops")
        #: 允许用配置关闭个别工具（用于消融实验）
        self.enabled = {
            "crop_region": True,
            "detect_objects": True,
            "read_text": True,
            "search_rules": True,
            "search_cases": True,
            "search_kb": True,
            **(enabled or {}),
        }

    # ------------------------------------------------------------ 对外

    def manifest(self) -> str:
        # 清单里带 JSON 示例，用定向替换而不是 str.format，避免花括号被当成占位符
        lines = [TOOL_MANIFEST.replace("{max_rounds}", str(self.max_rounds))]
        disabled = [name for name, on in self.enabled.items() if not on]
        if disabled:
            lines.append(f"\n注意：以下工具不可用：{'、'.join(disabled)}。")
        # 依赖缺失的工具（Pillow / ultralytics）也提前说明：模型实测会挑
        # detect_objects，然后拿到一句「未安装」，白花一次调用。
        missing = []
        if not self.cropper.available():
            missing.append("crop_region（缺 Pillow）")
        try:
            import ultralytics  # noqa: F401
        except Exception:  # noqa: BLE001
            missing.append("detect_objects（缺 ultralytics）")
        if missing:
            lines.append(f"\n注意：本机缺少依赖、暂时用不了的：{'；'.join(missing)}。请优先用 search_rules / search_cases。")
        return "\n".join(lines)

    def set_object_results(self, current_image: Path, items: List[Dict[str, Any]]) -> None:
        """缓存本轮已完成的 YOLO/OCR/VLM 物品结果，避免工具重复跑检测。"""
        key = str(Path(current_image).resolve())
        self._object_cache[key] = normalize_item_rows(items)

    def execute(self, request: Dict[str, Any], current_image: Path) -> ToolResult:
        name = str(request.get("tool") or request.get("name") or "").strip()
        args = request.get("args") or {}

        if not self.enabled.get(name, False):
            return self._finish(ToolResult(
                tool=name or "unknown", args=args, ok=False,
                observation=f"工具 {name} 当前不可用，请改用其他方式判断。",
                summary="工具被禁用",
            ))

        handler = {
            "crop_region": self._crop_region,
            "detect_objects": self._detect_objects,
            "read_text": self._read_text,
            "search_rules": self._search_rules,
            "search_cases": self._search_cases,
            "search_kb": self._search_kb,
        }.get(name)

        if handler is None:
            return self._finish(ToolResult(
                tool=name or "unknown", args=args, ok=False,
                observation=f"不存在名为 {name} 的工具。可用工具见工具清单。",
                summary="未知工具",
            ))

        try:
            return self._finish(handler(args, current_image))
        except Exception as err:  # noqa: BLE001
            return self._finish(ToolResult(
                tool=name, args=args, ok=False,
                observation=f"工具 {name} 执行失败：{err}",
                summary=f"执行失败：{err}",
            ))

    def execute_all(
        self, requests: List[Dict[str, Any]], current_image: Path
    ) -> Tuple[str, List[Path], List[Dict[str, Any]]]:
        """执行一批工具申请，返回（回灌给模型的观察文本, 新增图片, 调用记录）。"""
        observations: List[str] = []
        new_images: List[Path] = []
        calls: List[Dict[str, Any]] = []
        for idx, req in enumerate(requests):
            reason = str(req.get("reason") or "").strip()
            tool_name = str(req.get("tool") or req.get("name") or "unknown").strip() or "unknown"
            if idx >= 4:
                # 单轮最多 4 个，防止模型刷调用；超出部分必须明确拒绝并回灌，
                # 不能静默切片（否则模型以为申请已执行）。
                result = self._finish(ToolResult(
                    tool=tool_name, args=req.get("args") or {}, ok=False,
                    observation="单轮最多执行 4 个工具申请；本申请未执行，请下一轮再申请。",
                    summary="超出单轮 4 个工具申请上限",
                ))
            elif not reason:
                # TOOL_MANIFEST 承诺“没有 reason 的申请会被视为无效”：这里真正拦下，
                # 不再照常执行后只写一个 reason_missing 软标记。
                result = self._finish(ToolResult(
                    tool=tool_name, args=req.get("args") or {}, ok=False,
                    observation="工具申请缺少 reason，本次未执行。请说明为什么需要这个工具后再申请。",
                    summary="缺少 reason",
                ))
            else:
                result = self.execute(req, current_image)
            observations.append(f"[{result.tool}] {result.observation}")
            new_images.extend(result.new_images)
            calls.append({
                "tool": result.tool,
                "args": result.args,
                "ok": result.ok,
                "summary": result.summary,
                # 申请里的 reason 原样留档：答辩最常问「为什么选这个工具」。
                "reason": reason,
                "reason_missing": not reason,
            })
        return "\n".join(observations), new_images, calls

    # ------------------------------------------------------------ 具体工具

    def _crop_region(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        if not self.cropper.available():
            return ToolResult(
                tool="crop_region", args=args, ok=False,
                observation="局部裁剪工具不可用（缺少 Pillow），请直接基于原图判断。",
                summary="Pillow 未安装",
            )

        box = (
            _clamp(args.get("left", 0.0)),
            _clamp(args.get("top", 0.0)),
            _clamp(args.get("right", 1.0)),
            _clamp(args.get("bottom", 1.0)),
        )
        if box[2] - box[0] < 0.02 or box[3] - box[1] < 0.02:
            return ToolResult(
                tool="crop_region", args=args, ok=False,
                observation="裁剪区域过小，请给出至少占画面 2% 的区域。",
                summary="裁剪区域过小",
            )

        tag = re.sub(r"[^A-Za-z0-9_-]", "_", str(args.get("tag") or "region"))[:24]
        try:
            out = self.cropper.crop(current_image, box, tag=tag)
        except OSError:
            # tools.ImageCropper 直接把 RGBA region 存 JPEG 会报
            # "cannot write mode RGBA as JPEG"；这里在 toolkit 侧提供 RGB 兜底，
            # 不修改其它 owner 的 tools.py。
            out = self._crop_rgb_jpeg_fallback(current_image, box, tag)
        if out is None:
            return ToolResult(
                tool="crop_region", args=args, ok=False,
                observation="裁剪失败，请基于原图判断。",
                summary="裁剪失败",
            )
        return ToolResult(
            tool="crop_region", args=args, ok=True,
            observation=(
                f"已裁剪区域 left={box[0]:.2f} top={box[1]:.2f} right={box[2]:.2f} bottom={box[3]:.2f}，"
                f"放大后的局部图已附在本次请求中，请基于它重新判断该区域。"
            ),
            summary=f"裁剪 {tag} 区域并放大",
            new_images=[out],
            raw={"box": box, "path": str(out)},
        )

    def _crop_rgb_jpeg_fallback(
        self, current_image: Path, box: Tuple[float, float, float, float], tag: str,
    ) -> Optional[Path]:
        """RGBA/调色板图裁后转 RGB 存 JPEG（失败返回 None，让上层给干净 ToolResult）。"""
        try:
            from PIL import Image

            with Image.open(current_image) as im:
                width, height = im.size
                left, top, right, bottom = box
                region = im.crop((int(left * width), int(top * height), int(right * width), int(bottom * height)))
                if "A" in region.getbands():
                    rgba = region.convert("RGBA")
                    background = Image.new("RGB", rgba.size, (255, 255, 255))
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    region = background
                elif region.mode != "RGB":
                    region = region.convert("RGB")
                out = Path(getattr(self.cropper, "output_dir", self.work_dir / "crops"))
                out.mkdir(parents=True, exist_ok=True)
                target = out / f"{Path(current_image).stem}_{tag}.jpg"
                region.save(target, "JPEG", quality=90)
                return target
        except Exception:  # noqa: BLE001
            return None

    # ------------------------------------------------------------ 视觉后端

    def _vision_ready(self) -> bool:
        cached = getattr(self, "_vision_state", None)
        if cached is not None:
            return cached
        import sys as _sys
        vision_dir = Path(self.project_root) / "vision"
        if not vision_dir.is_dir():
            self._vision_state = False
            return False
        if str(vision_dir) not in _sys.path:
            _sys.path.insert(0, str(vision_dir))
        try:
            import yolo_onnx  # type: ignore  # noqa: F401
            import ocr_cn  # type: ignore  # noqa: F401
        except Exception:  # noqa: BLE001
            self._vision_state = False
            return False
        self._vision_state = True
        return True

    def _load_rgb(self, path: Path):
        import numpy as np
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            return np.array(im.convert("RGB"))

    def _read_text(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        if not self._vision_ready():
            return ToolResult(
                tool="read_text", args=args, ok=False,
                observation="文字识别工具当前不可用（缺少 vision/ocr_cn.py 或 rapidocr-onnxruntime）。",
                summary="OCR 不可用",
            )
        try:
            import ocr_cn  # type: ignore
        except Exception as err:  # noqa: BLE001
            return ToolResult(tool="read_text", args=args, ok=False,
                              observation=f"文字识别工具加载失败：{err}", summary="OCR 加载失败")
        try:
            min_score = float(args.get("min_score", 0.5))
        except (TypeError, ValueError):
            return ToolResult(tool="read_text", args=args, ok=False,
                              observation="min_score 必须是 0~1 的数字。", summary="OCR 参数无效")
        if not (0.0 <= min_score <= 1.0):
            return ToolResult(tool="read_text", args=args, ok=False,
                              observation="min_score 必须在 0~1 之间。", summary="OCR 参数无效")
        if getattr(self, "_ocr_engine", None) is None:
            self._ocr_engine = ocr_cn.CnOcr(min_score=min_score)
        if not self._ocr_engine.available:
            return ToolResult(tool="read_text", args=args, ok=False,
                              observation=f"OCR 引擎未就绪：{self._ocr_engine.load_error}",
                              summary="OCR 引擎未就绪")
        try:
            # min_score 是逐次请求参数；不能只用第一次建引擎时的值。
            blocks = self._ocr_engine.read(self._load_rgb(current_image), min_score=min_score)
        except Exception as err:  # noqa: BLE001
            return ToolResult(tool="read_text", args=args, ok=False,
                              observation=f"文字识别执行失败：{err}", summary="OCR 失败")
        blocks = [b for b in blocks if b.get("text")]
        if not blocks:
            return ToolResult(tool="read_text", args=args, ok=True,
                              observation="画面中未识别出文字。", summary="未检出文字",
                              raw={"blocks": []})
        lines = [f"识别到 {len(blocks)} 处文字："]
        for b in blocks[:20]:
            box = b.get("box") or [0, 0, 0, 0]
            lines.append(f"- 「{b['text']}」置信度 {b.get('score', 0):.2f} 位置 ({box[0]},{box[1]},{box[2]},{box[3]})")
        return ToolResult(tool="read_text", args=args, ok=True,
                          observation="\n".join(lines), summary=f"识别 {len(blocks)} 处文字",
                          raw={"blocks": blocks})

    def _detect_objects(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        cache_key = str(Path(current_image).resolve())
        if cache_key in self._object_cache:
            detections = self._object_cache[cache_key]
            text = ("复用本轮物品结果：" + json.dumps(detections[:15], ensure_ascii=False)
                    if detections else "复用本轮物品结果：未发现已标注类别物体。")
            return ToolResult(
                tool="detect_objects", args=args, ok=True, observation=text,
                summary=f"复用物品结果 {len(detections)} 个目标",
                raw={"detections": detections, "cached": True, "model": "pipeline_items"},
            )
        # main 分支合入的 ONNX 后端：无需 torch，优先作为通用 COCO 回退。
        if self._vision_ready():
            try:
                import yolo_onnx  # type: ignore
                onnx_path = os.getenv(
                    "SAFETY_YOLO_ONNX",
                    str(Path(self.project_root) / "vision" / "models" / "yolov8n.onnx"),
                )
                if Path(onnx_path).exists():
                    if getattr(self, "_yolo_onnx", None) is None:
                        self._yolo_onnx = yolo_onnx.YoloOnnx(onnx_path)
                    dets = self._yolo_onnx.detect(self._load_rgb(current_image), conf=float(args.get("conf", 0.25)))
                    detections = [
                        {"label": d["name"], "label_cn": d["name_cn"],
                         "confidence": d["score"], "bbox_xyxy": d["bbox_xyxy"]}
                        for d in dets
                    ]
                    text = ("ONNX YOLOv8n 检测结果：" + json.dumps(detections[:15], ensure_ascii=False)
                            if detections else "ONNX YOLOv8n 未发现已标注类别物体。")
                    return ToolResult(
                        tool="detect_objects", args=args, ok=True, observation=text,
                        summary=f"ONNX 检出 {len(detections)} 个目标",
                        raw={"detections": detections, "weights": onnx_path, "backend": "onnxruntime"},
                    )
            except Exception:  # noqa: BLE001
                pass

        # 优先使用并入本项目的实验室 YOLO；权重不存在时回退到原 COCO YOLO。
        try:
            from lab_yolo import LabYoloDetector, default_weights as default_lab_yolo_weights
            lab_weights = default_lab_yolo_weights(self.project_root)
            if Path(lab_weights).exists():
                detector = LabYoloDetector(lab_weights)
                detections = detector.detect(current_image)
                detector_error = str(getattr(detector, "error", "") or "").strip()
                if not detections and detector_error:
                    # detect() 在加载/推理失败时吞异常并返回 []；这里必须把失败与
                    # “真的没检出物体”分开，否则模型会把工具故障当成阴性证据。
                    return ToolResult(
                        tool="detect_objects", args=args, ok=False,
                        observation=f"实验室 YOLO 执行失败：{detector_error}",
                        summary="实验室 YOLO 执行失败",
                        raw={
                            "error": detector_error,
                            "weights": str(lab_weights),
                            "model": "lab_items_yolo",
                        },
                    )
                if not detections:
                    text = "实验室 YOLO 未发现任何已标注类别的物体。"
                else:
                    text = "实验室 YOLO 检测结果：" + json.dumps(detections[:15], ensure_ascii=False)
                return ToolResult(
                    tool="detect_objects", args=args, ok=True,
                    observation=text,
                    summary=f"实验室 YOLO 检出 {len(detections)} 个目标",
                    raw={"detections": detections, "weights": str(lab_weights), "model": "lab_items_yolo"},
                )
        except Exception as err:  # noqa: BLE001
            return ToolResult(
                tool="detect_objects", args=args, ok=False,
                observation=f"实验室 YOLO 执行失败：{err}",
                summary=f"实验室 YOLO 失败：{err}",
            )

        try:
            from ultralytics import YOLO  # type: ignore
        except Exception:
            return ToolResult(
                tool="detect_objects", args=args, ok=False,
                observation="目标检测工具当前不可用（未安装 ultralytics），请改用视觉理解或局部裁剪。",
                summary="ultralytics 未安装",
            )

        # 权重优先用本地文件：ultralytics 找不到会去 GitHub 下载，本机直连被墙，
        # 每次工具调用白等 35 秒（3 次重试）——本地没有就快速失败。
        weights = os.getenv("SAFETY_YOLO_WEIGHTS") or str(_default_yolo_weights(self.project_root))
        if not Path(weights).exists():
            return ToolResult(
                tool="detect_objects", args=args, ok=False,
                observation="目标检测权重不在本地，跳过（避免联网下载卡住）。",
                summary="缺少本地 YOLO 权重",
            )
        try:
            model = _load_yolo(weights)
            results = model.predict(str(current_image), verbose=False)
        except Exception as err:  # noqa: BLE001
            return ToolResult(
                tool="detect_objects", args=args, ok=False,
                observation=f"目标检测执行失败：{err}",
                summary=f"检测失败：{err}",
            )

        detections = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            for box in getattr(result, "boxes", []) or []:
                cls_id = int(box.cls[0]) if box.cls is not None else -1
                detections.append({
                    "label": names.get(cls_id, str(cls_id)),
                    "confidence": round(float(box.conf[0]), 3) if box.conf is not None else None,
                })

        if not detections:
            text = "目标检测未发现任何已标注类别的物体。"
        else:
            text = "目标检测结果：" + json.dumps(detections[:15], ensure_ascii=False)
        return ToolResult(
            tool="detect_objects", args=args, ok=True,
            observation=text,
            summary=f"检出 {len(detections)} 个目标",
            raw={"detections": detections, "weights": weights},
        )

    def _search_rules(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        query = str(args.get("query") or "")
        if not query:
            # 模型规划工具时经常只写工具名、不写参数。直接报错等于白花一次调用，
            # 这里退化成「返回规则库概览」，让它自己从清单里挑依据。
            overview = self.rules.all_rules() if hasattr(self.rules, "all_rules") else []
            if not overview:
                return ToolResult(
                    tool="search_rules", args=args, ok=False,
                    observation="缺少 query 参数，且规则库无法整表读取。",
                    summary="缺少 query",
                )
            text = "；".join(
                f"{r.get('rule_id')} {r.get('title')}（默认 {r.get('default_severity')}）"
                for r in overview[:6]
            )
            return ToolResult(
                tool="search_rules", args=args, ok=True,
                observation=f"未给 query，返回规则库概览：{text}",
                summary=f"概览 {min(len(overview), 6)} 条规则",
            )
        cache_key = " ".join(query.split()).casefold()
        if cache_key in self._rule_cache:
            hits = self._rule_cache[cache_key]
        else:
            hits = self.rules.retrieve(query, top_k=3)
            self._rule_cache[cache_key] = hits
        if not hits:
            return ToolResult(
                tool="search_rules", args=args, ok=True,
                observation=f"未检索到与「{query}」相关的规则，该情形缺少明确依据。",
                summary="未命中规则",
            )
        text = "；".join(
            f"{r.get('rule_id')} {r.get('title')}（默认等级 {r.get('default_severity')}）" for r in hits
        )
        return ToolResult(
            tool="search_rules", args=args, ok=True,
            observation=f"检索到规则：{text}",
            summary=f"命中 {len(hits)} 条规则",
            raw={"rule_ids": [r.get("rule_id") for r in hits]},
        )

    def _search_kb(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        """知识库检索：视觉先验 + 历史相似标注。任何 Agent 都能调，不依赖具体模型。"""
        try:
            from knowledge_base import KnowledgeBase

            kb = KnowledgeBase(self.project_root)
            kb.ensure_built()
            result = kb.nearest(current_image, k=3)
        except Exception as err:  # noqa: BLE001
            return ToolResult(
                tool="search_kb", args=args, ok=False,
                observation=f"知识库查询失败：{err}",
                summary="知识库不可用",
            )
        if not result:
            return ToolResult(
                tool="search_kb", args=args, ok=True,
                observation="知识库里还没有视觉先验模型，先跑 scripts/train_vision_kb.py 生成。",
                summary="缺少视觉先验",
            )
        data = result[0]
        metrics = (kb.data.get("vision_model") or {}) if hasattr(kb, "data") else {}
        acc = metrics.get("test_accuracy")
        base = metrics.get("majority_baseline_accuracy")
        caveat = ""
        if isinstance(acc, (int, float)) and isinstance(base, (int, float)):
            caveat = f"（测试集准确率 {acc:.2f}，全猜多数类能到 {base:.2f}，先验不能单独判定）"
        prior = "；".join(f"{p['risk_type']} {p['prob']:.2f}" for p in data["prior"][:3])
        neighbours = "；".join(
            f"{n['sample_id']}（标注 {n['risk_type']}，距离 {n['distance']}）" for n in data["neighbours"]
        )
        return ToolResult(
            tool="search_kb", args=args, ok=True,
            observation=(
                f"视觉先验（轻量模型，仅供参考）：{prior}。"
                f"历史最相似标注：{neighbours or '无'}。"
                f"注意：先验来自 84 张标注图的特征+逻辑回归{caveat}，"
                "不能替代你看到的画面证据；历史相似样本的标注才是更可靠的参考。"
            ),
            summary=f"先验 {data['prior'][0]['risk_type']}（{data['prior'][0]['prob']:.2f}）+ {len(data['neighbours'])} 个相似样本",
            raw=data,
        )

    def _search_cases(self, args: Dict[str, Any], current_image: Path) -> ToolResult:
        risk_type = str(args.get("risk_type") or "")
        if not risk_type:
            recent = self.memory.load()[-5:]
            if not recent:
                return ToolResult(
                    tool="search_cases", args=args, ok=False,
                    observation="缺少 risk_type 参数，案例库当前也是空的。",
                    summary="缺少 risk_type",
                )
            text = "；".join(
                f"{c.get('original_risk_type')}→{c.get('correct_risk_type') or '未改'}"
                for c in recent
            )
            return ToolResult(
                tool="search_cases", args=args, ok=True,
                observation=f"未给 risk_type，返回最近 {len(recent)} 条纠错案例：{text}",
                summary=f"最近 {len(recent)} 条案例",
            )
        if risk_type in self._case_cache:
            cases = self._case_cache[risk_type]
        else:
            cases = self.memory.retrieve(risk_type, limit=3)
            self._case_cache[risk_type] = cases
        if not cases:
            return ToolResult(
                tool="search_cases", args=args, ok=True,
                observation=f"案例库中暂无 {risk_type} 的历史纠错记录。",
                summary="无历史案例",
            )
        text = "；".join(
            f"{c.get('original_risk_type')}→{c.get('correct_risk_type') or '未改'}（{(c.get('note') or '')[:40]}）"
            for c in cases
        )
        return ToolResult(
            tool="search_cases", args=args, ok=True,
            observation=f"历史纠错案例：{text}",
            summary=f"命中 {len(cases)} 条案例",
            raw={"case_ids": [c.get("case_id") for c in cases]},
        )

    # ------------------------------------------------------------ 日志

    def _finish(self, result: ToolResult) -> ToolResult:
        self.logger.record(
            f"agent_tool.{result.tool}",
            {"args": result.args, "ok": result.ok},
            result.summary,
        )
        return result


def _default_yolo_weights(project_root: Optional[Path] = None) -> Path:
    """项目相对的 COCO 回退权重路径（存在性由调用方检查；不写死本机沙箱目录）。"""
    root = Path(project_root) if project_root is not None else Path(__file__).resolve().parents[1]
    return root / "models" / "yolo26m.pt"


def _load_yolo(weights: str):
    """按权重路径缓存模型，避免每张图重新加载。"""
    from ultralytics import YOLO  # type: ignore

    cache = _load_yolo.cache
    if weights not in cache:
        cache[weights] = YOLO(weights)
    return cache[weights]


_load_yolo.cache = {}


def _clamp(value: Any, low: float = 0.0, high: float = 1.0) -> float:
    try:
        return max(low, min(high, float(value)))
    except (TypeError, ValueError):
        return low

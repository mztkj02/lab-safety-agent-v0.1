"""PPE 头部裁剪复核：把人物头部放大再问模型「戴没戴护目镜」。

为什么需要：整图 1280×854 里护目镜只占几十像素，多模态模型 5/5 全漏；
把头部裁出来放大 2 倍单独问，同样模型能判对 5/5（见 docs/实验记录_头部裁剪护目镜.md）。

依赖：ultralytics（YOLO 检人）+ Pillow。没装 ultralytics 时本模块返回 unavailable，
流水线跳过这一步，不影响其它功能——这是刻意的降级设计。

配置（策略 JSON）：
    agents.perception.ppe_zoom: true/false   # 默认 true
环境变量覆盖：SAFETY_PPE_ZOOM=0 关闭
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROMPT = (
    "这是一张实验室人物头部的放大裁剪图。只回答一个问题："
    "此人是否佩戴护目镜或防护眼镜（goggles / safety glasses）？普通近视眼镜不算。\n"
    '只输出 JSON：{"goggles": true/false, "reason": "依据"}'
)

DEFAULT_WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")


def enabled(strategy: Optional[dict] = None) -> bool:
    """是否启用头部复核。默认关闭，策略或环境变量显式打开。"""
    env = (os.getenv("SAFETY_PPE_ZOOM") or "").strip().lower()
    if env in ("0", "false", "off", "no"):
        return False
    if env in ("1", "true", "on", "yes"):
        return True
    if isinstance(strategy, dict):
        value = (strategy.get("agents") or {}).get("perception", {}).get("ppe_zoom")
        if value is True:
            return True
    # 默认关闭的原因（43 样本实测）：开启后漏报 0.186→0.116，
    # 但误报 0.116→0.233，与「先压误报」的主线冲突，因此做成显式开关。
    return False


def _default_weights() -> Path:
    # 专用变量优先：微调后的检测器只用于头部裁剪，避免它的噪声影响 detect_objects 工具
    configured = os.getenv("SAFETY_PPE_ZOOM_WEIGHTS") or os.getenv("SAFETY_YOLO_WEIGHTS")
    if configured:
        return Path(configured)
    return DEFAULT_WEIGHTS


def _person_boxes(image, weights: Path) -> List[Tuple[float, float, float, float]]:
    from ultralytics import YOLO  # 延迟导入：没装就抛给调用方降级

    cache = _person_boxes.cache
    key = str(weights)
    if key not in cache:
        cache[key] = YOLO(key)
    result = cache[key](image, conf=0.3, verbose=False, classes=[0])[0]  # 0 = person
    return [tuple(float(v) for v in box.xyxy[0]) for box in result.boxes]


_person_boxes.cache = {}


def _head_crop(image, box: Tuple[float, float, float, float]):
    x1, y1, x2, y2 = box
    height = y2 - y1
    left = int(max(0, x1 - 0.05 * (x2 - x1)))
    top = int(max(0, y1 - 0.05 * height))
    right = int(min(image.width, x2 + 0.05 * (x2 - x1)))
    bottom = int(min(image.height, y1 + 0.45 * height))
    crop = image.crop((left, top, right, bottom))
    if crop.width < 60:
        return None
    return crop.resize((crop.width * 2, crop.height * 2))


def scan_image(llm, image_path: Path, weights: Optional[Path] = None,
               work_dir: Optional[Path] = None) -> Dict[str, object]:
    """返回 {"status": ok|no_people|unavailable, "people": n, "any_without_goggles": bool}。"""
    from PIL import Image

    try:
        boxes = _person_boxes(Image.open(image_path).convert("RGB"),
                              Path(weights or _default_weights()))
    except Exception as err:  # noqa: BLE001
        return {"status": "unavailable", "reason": f"{type(err).__name__}: {str(err)[:80]}",
                "people": 0, "any_without_goggles": False}

    image = Image.open(image_path).convert("RGB")
    verdicts = []
    for index, box in enumerate(boxes):
        crop = _head_crop(image, box)
        if crop is None:
            continue
        crop_path = (work_dir or image_path.parent) / f"{image_path.stem}_head{index}.jpg"
        crop.save(crop_path, quality=92)
        try:
            answer = llm.analyze_images(PROMPT, [crop_path], task="ppe_zoom")
            verdicts.append(bool(answer.get("goggles")) if isinstance(answer, dict) else None)
        except Exception:  # noqa: BLE001
            verdicts.append(None)

    if not verdicts:
        return {"status": "no_people", "people": len(boxes), "any_without_goggles": False}
    return {"status": "ok", "people": len(verdicts),
            "any_without_goggles": any(v is False for v in verdicts),
            "verdicts": verdicts}

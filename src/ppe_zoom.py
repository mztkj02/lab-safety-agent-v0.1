"""PPE 头部裁剪复核：把人物头部放大再问模型「戴没戴护目镜」。

为什么需要：整图 1280×854 里护目镜只占几十像素，多模态模型 5/5 全漏；
把头部裁出来放大 2 倍单独问，同样模型能判对 5/5（见 docs/实验记录_头部裁剪护目镜.md）。

依赖：ultralytics（YOLO 检人）+ Pillow。没装 ultralytics 时本模块返回 unavailable，
流水线跳过这一步，不影响其它功能——这是刻意的降级设计。

配置（策略 JSON）：
    agents.perception.ppe_zoom: true/false   # 默认 false（需显式开启）
环境变量覆盖：SAFETY_PPE_ZOOM=1 开启 / =0 关闭
"""

import os
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROMPT = (
    "这是一张实验室人物头部的放大裁剪图。先判断能不能看清这个人的眼睛/面部，"
    "再看眼部有没有防护。护目镜、安全眼镜、防护面屏、连体防护服的透明面窗都算防护；"
    "护目镜必须实际覆盖眼睛，推到额头、挂在脖子上、拿在手里都不算佩戴；"
    "口罩、发帽、背影、被遮挡都算看不清面部。\n"
    '只输出 JSON：{"face_visible": true/false, "protected": true/false, '
    '"goggles_position": "on_eyes|on_forehead|around_neck|in_hand|absent|unknown", "reason": "依据"}'
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WEIGHTS = PROJECT_ROOT / "models" / "ppe_zoom_yolo26m.pt"  # r901：COCO yolo26m 内置（原为仓库外绝对路径）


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


def _goggles_overlap_head(
    goggles: Tuple[float, float, float, float],
    person: Tuple[float, float, float, float],
    width: int,
    height: int,
) -> bool:
    """goggles 框是否与 person 的头部裁剪区相交（与 `_head_crop` 同一几何）。"""
    x1, y1, x2, y2 = person
    box_w, box_h = x2 - x1, y2 - y1
    left = max(0.0, x1 - 0.05 * box_w)
    right = min(float(width), x2 + 0.05 * box_w)
    top = max(0.0, y1 - 0.05 * box_h)
    bottom = min(float(height), y1 + 0.6 * box_h)
    gx1, gy1, gx2, gy2 = goggles
    return min(right, gx2) > max(left, gx1) and min(bottom, gy2) > max(top, gy1)


def has_goggles(image_path: Path, weights: Optional[Path] = None) -> Optional[bool]:
    """检测器是否在某个已检出人物的头部区域看到护目镜（用于否决 PPE 结论）。

    只有 goggles 框与同一张图里的 person 框头部区域相交才算佩戴证据；全图
    任意位置（例如桌上的备用护目镜）不能再否决。返回 None 表示检测器不可用/
    输出异常（调用方保持原判）；没有 person 框或没有头部关联时返回 False。
    """
    try:
        from ultralytics import YOLO
        from PIL import Image
    except Exception:  # noqa: BLE001
        return None

    path = Path(weights or _default_weights())
    if not path.exists():
        return None
    cache = has_goggles.cache
    key = str(path)
    if key not in cache:
        try:
            cache[key] = YOLO(key)
        except Exception:  # noqa: BLE001
            return None
    model = cache[key]
    try:
        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
            width, height = image.size
        result = model(image, conf=0.25, verbose=False)[0]
    except Exception:  # noqa: BLE001
        return None
    names = getattr(result, "names", {}) or {}
    people: List[Tuple[float, float, float, float]] = []
    goggles: List[Tuple[float, float, float, float]] = []
    try:
        for box in result.boxes:
            label = names[int(box.cls)]
            if label not in ("person", "goggles"):
                continue
            xyxy = tuple(float(v) for v in box.xyxy[0])
            (people if label == "person" else goggles).append(xyxy)
    except Exception:  # noqa: BLE001
        return None
    return any(
        _goggles_overlap_head(g, p, width, height)
        for g in goggles
        for p in people
    )


has_goggles.cache = {}


def _head_crop(image, box: Tuple[float, float, float, float]):
    x1, y1, x2, y2 = box
    height = y2 - y1
    if height <= 0 or (x2 - x1) <= 0:  # R2-SRC-LAB-04：零/负高度裁剪会 ValueError，跳过该框
        return None
    left = int(max(0, x1 - 0.05 * (x2 - x1)))
    top = int(max(0, y1 - 0.05 * height))
    right = int(min(image.width, x2 + 0.05 * (x2 - x1)))
    bottom = int(min(image.height, y1 + 0.6 * height))
    crop = image.crop((left, top, right, bottom))
    if crop.width < 60 or crop.height < 1:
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
    positions = []
    for index, box in enumerate(boxes):
        crop = _head_crop(image, box)
        if crop is None:
            continue
        crop_path = (work_dir or image_path.parent) / (
            f"{image_path.stem}_{uuid.uuid4().hex}_head{index}.jpg"
        )
        try:
            crop.save(crop_path, quality=92)
            answer = llm.analyze_images(PROMPT, [crop_path], task="ppe_zoom")
            if isinstance(answer, dict):
                face_visible = bool(answer.get("face_visible"))
                protected = bool(answer.get("protected"))
                position = str(answer.get("goggles_position") or "unknown")
                positions.append(position)
                # 看不清脸就不算「没戴」；护目镜不在眼睛上也不算佩戴。
                misplaced = position in {"on_forehead", "around_neck", "in_hand", "absent"}
                verdicts.append(face_visible and (not protected or misplaced))
            else:
                verdicts.append(None)
                positions.append("unknown")
        except Exception:  # noqa: BLE001
            verdicts.append(None)
            positions.append("unknown")
        finally:
            try:
                crop_path.unlink(missing_ok=True)
            except OSError:
                pass

    if not verdicts:
        return {"status": "no_people", "people": len(boxes), "any_without_goggles": False}
    return {"status": "ok", "people": len(verdicts),
            "any_without_goggles": any(v is True for v in verdicts),
            "goggles_positions": positions,
            "verdicts": verdicts}

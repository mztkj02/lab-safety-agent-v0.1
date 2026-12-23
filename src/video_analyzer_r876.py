"""r876 · 视频上传 → 真分析 → 至少 1 帧/秒。

为什么新写一个采样器，而不是复用现成的两条视频路径：

- `tools.VideoFrameExtractor`（`pipeline.py` 的 video 分支在用）按 `max_frames`
  在全片**均匀取点**，默认只有 4 张，是课堂演示用的「示意帧」。4 帧撑不起
  「每秒 1 帧」的时间线，也看不出某类风险从第几秒开始、到第几秒结束。
- `streaming.StreamingAnalyzer` 是实时源的 newest-wins 队列：队列满了丢最旧帧，
  设计目标就是「跟上实时流」，因此**刻意不保证每一秒都被分析**，同样不能用。

本模块做的是离线批量语义：按时间戳每 1 秒抽 1 帧 → 线程池并发调用视觉模型
（复用 `src/llm.py` 的客户端与 `.env` 配置）→ 逐帧归一化 → 把同类型的连续帧
合并成时间线事件 → 记录实测吞吐 `measured_fps = 帧数 / 墙钟秒`。

两条必须守住的边界：

1. 单帧失败不能拖垮整片。模型超时/限流/返回坏 JSON 都只在该帧记 `error`，
   其余帧照常出结论；失败帧会被当作「未知」，**不允许**参与时间线延续，
   否则「没看清」会被拼成「风险持续存在」。
2. 没有 Key 时走 `MockLLM`，结果里 `simulated=true`，帧状态写 `simulated`，
   绝不把模拟输出当真实结论。
"""

from __future__ import annotations

import hashlib
import json
import math
import tempfile
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from risk_registry import VISUAL_RISK_TYPES, is_valid_risk_type

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROMPT_PATH = (
    PROJECT_ROOT / "reports" / "fusion" / "resident_optimizer" / "risk_recall" / "prompt_v31_blind_only_r816.md"
)
DEFAULT_FRAMES_ROOT = PROJECT_ROOT / "runs" / "video_r876"

#: prompt v3.1 里「经 Stage 2 仍成立就进 predicted_risk_types」的四个核心类型。
CORE_RISK_TYPES: Tuple[str, ...] = (
    "reagent_management",
    "packaging_damage",
    "spill_or_obstruction",
    "flammable_near_heat",
)
#: v3.1 的覆盖缺口类型：永不进 predicted_risk_types，这里也只能作为观测记录。
GAP_RISK_TYPES: Tuple[str, ...] = ("food_or_drink", "container_bulging", "ppe_missing")

DEFAULT_SAMPLE_FPS = 1.0
DEFAULT_MAX_FRAMES = 120
DEFAULT_WORKERS = 8
DEFAULT_MAX_SIDE = 896
DEFAULT_JPEG_QUALITY = 88
#: 长片走 seek 模式（每次跳转到目标时刻），短片顺序解码更准也更快。
SEEK_MODE_DURATION_S = 180.0
SEEK_MODE_FRAMES = 9000
#: 无 fps 元数据的容器里，顺序解码的硬上限，防止死循环。
MAX_DECODE_FRAMES = 300_000

STATUS_VALUES = ("yes", "partial", "no", "abstain")


class VideoAnalysisCancelled(RuntimeError):
    """离线视频分析被取消或达到总超时；调用方不应把已收集的中间帧当结果。"""

    def __init__(self, reason: str = "cancel_event"):
        self.reason = reason
        message = "离线视频分析已取消" if reason == "cancel_event" else "离线视频分析总超时"
        super().__init__(message)


def _check_analysis_stop(cancel_event: Any, deadline: Optional[float]) -> None:
    """在采样/分析循环的检查点调用；cancel_event 或 wall deadline 触发即抛异常。"""
    if cancel_event is not None and cancel_event.is_set():
        raise VideoAnalysisCancelled("cancel_event")
    if deadline is not None and time.monotonic() >= deadline:
        raise VideoAnalysisCancelled("timeout")

FRAME_PROMPT_HEADER = (
    "【本次任务：视频单帧】这是视频《{video}》第 {index}/{total} 个采样帧，"
    "对应视频时刻 t={t:.2f}s。sample_id 请用 \"{sample_id}\"。"
    "严格按下面的 reviewer 协议输出 JSON，不要输出 markdown 代码块，不要解释。"
)
FRAME_PROMPT_FOOTER = "只输出一个 JSON 对象；predicted_risk_types 只能是四个 core 类型。"


def _cv2():
    import cv2  # 延迟导入：本模块的纯函数（时间线合并/归一化）不需要 OpenCV

    return cv2


# ---------------------------------------------------------------- 视频探测 / 抽帧
def probe_video(video_path: str | Path) -> Dict[str, Any]:
    """读容器元数据（不解码画面）：时长、原生帧率、分辨率。"""
    cv2 = _cv2()
    path = Path(video_path)
    if not path.exists():
        raise FileNotFoundError(f"视频不存在：{path}")
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"cv2 打不开视频（格式不支持或缺解码器）：{path}")
    try:
        native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        native_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    finally:
        cap.release()
    duration = native_frames / native_fps if native_fps > 0 and native_frames > 0 else 0.0
    return {
        "video": str(path),
        "native_fps": round(native_fps, 3),
        "native_frames": native_frames,
        "width": width,
        "height": height,
        "duration_s": round(duration, 3),
    }


def sample_frames(
    video_path: str | Path,
    *,
    fps: float = DEFAULT_SAMPLE_FPS,
    max_frames: int = DEFAULT_MAX_FRAMES,
    out_dir: str | Path | None = None,
    max_side: int = DEFAULT_MAX_SIDE,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    start_t: float = 0.0,
    seek_mode: Optional[bool] = None,
    cleanup: bool = True,
    cancel_event: Any = None,
    deadline: Optional[float] = None,
) -> Dict[str, Any]:
    """按时间戳采样，保证视频每 1 秒至少 1 帧（fps=1.0 时严格每 1s 取 1 帧）。

    参数：
        fps: 每秒取几帧，默认 1.0（= 1 帧/秒）；允许小数（如 2.0 取两帧/秒）。
        max_frames: 最多分析多少帧，超出即截断并在 `truncated` 里注明。
        out_dir: 帧图片保存目录；默认 `runs/video_r876/<视频名>_<唯一>/`（每次运行独立，
            避免同名视频/并发任务互相清理帧）。
        max_side: 保存前把长边压到该像素（默认 896）。原图 1.5MB PNG 直传会
            显著拖慢视觉模型，压到 896 长边对 v3.1 要看的「口沿/碎片/湿滩边界」
            仍然够用。
        start_t: 从第几秒开始采样（默认 0）。
        seek_mode: None=自动（长片 seek、短片顺序解码）；True/False 强制。
        cleanup: 写帧前清掉同目录上一轮的抽查帧，避免帧数变少时残留旧图。
        cancel_event/deadline: 可选的 stop 标志与 time.monotonic() 绝对 deadline；
            触发时抛 :class:`VideoAnalysisCancelled`，不返回半成品。

    返回 dict：`frames` 里每项是 `{index, t, frame_path, width, height}`，
    `t` 是**实际解到的那一帧**在视频里的时间戳（不是目标时间，避免假装精确）。
    """
    cv2 = _cv2()
    path = Path(video_path)
    fps = float(fps)
    max_frames = int(max_frames)
    if fps <= 0:
        raise ValueError(f"fps 必须 > 0，收到 {fps}")
    if max_frames < 1:
        raise ValueError(f"max_frames 必须 >= 1，收到 {max_frames}")
    if float(start_t) < 0:
        raise ValueError(f"start_t 不能为负，收到 {start_t}")
    _check_analysis_stop(cancel_event, deadline)

    started = time.perf_counter()
    info = probe_video(path)
    _check_analysis_stop(cancel_event, deadline)
    duration = float(info["duration_s"])
    native_fps = float(info["native_fps"])
    step = 1.0 / fps
    start_t = float(start_t)

    if out_dir is None:
        DEFAULT_FRAMES_ROOT.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix=f"{path.stem}_", dir=str(DEFAULT_FRAMES_ROOT)))
    else:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
    if cleanup and out_dir is not None:
        for stale in out.glob("f?????_t*.jpg"):
            try:
                stale.unlink()
            except OSError:
                pass

    usable = max(0.0, duration - start_t) if duration > 0 else 0.0
    # 采样点是 0, 1/fps, 2/fps ...；严格落在 [start_t, 时长) 内的点数。
    # 用 ceil 而不是 floor+1：24.0s、fps=1 时目标点是 0..23 共 24 个，
    # floor+1 会算成 25，把「正好按 1 帧/秒取满」误标成截断。
    total_available = max(1, int(math.ceil(usable * fps - 1e-9))) if duration > 0 else 0
    expected = min(max_frames, total_available) if total_available else max_frames
    truncated = bool(total_available and total_available > max_frames)

    if seek_mode is None:
        seek_mode = bool(duration > SEEK_MODE_DURATION_S or info["native_frames"] > SEEK_MODE_FRAMES)

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"cv2 打不开视频：{path}")
    raw: List[Tuple[Any, float]] = []
    try:
        if seek_mode:
            for k in range(max_frames):
                _check_analysis_stop(cancel_event, deadline)
                target = start_t + k * step
                if duration > 0 and target > duration + 1e-6:
                    break
                cap.set(cv2.CAP_PROP_POS_MSEC, target * 1000.0)
                ok, frame = cap.read()
                if not ok:
                    break
                ts = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
                if not (ts > 0.0):
                    ts = target  # 部分容器 seek 后读不到 POS_MSEC，退回目标时刻
                raw.append((frame, ts))
        else:
            k = 0
            idx = 0
            next_target = start_t
            while k < max_frames:
                _check_analysis_stop(cancel_event, deadline)
                ok, frame = cap.read()
                if not ok:
                    break
                if native_fps > 0:
                    ts = idx / native_fps
                else:
                    try:
                        ts = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0) / 1000.0
                    except Exception:  # noqa: BLE001 - 后端不支持 POS_MSEC
                        ts = 0.0
                    if not (ts > 0.0):
                        if idx == 0 and start_t == 0:
                            ts = 0.0
                        else:
                            # r896 VID-10: 帧率未知时绝不能把帧序号当秒，否则
                            # 0.17s 的素材会被标成 0–119 秒、时间线全部错位。
                            raise ValueError(
                                "视频没有可用的帧率/PTS，无法可靠按 ≥1 FPS 标注时间；"
                                "请先用 ffmpeg 转封装/补帧率"
                            )
                if ts + 1e-6 >= next_target:
                    raw.append((frame, ts))
                    k += 1
                    next_target = start_t + k * step
                idx += 1
                if native_fps <= 0 and idx > MAX_DECODE_FRAMES:
                    break
    finally:
        cap.release()

    frames: List[Dict[str, Any]] = []
    for frame, ts in raw:
        _check_analysis_stop(cancel_event, deadline)
        h, w = frame.shape[:2]
        if max_side and max(h, w) > max_side:
            scale = float(max_side) / float(max(h, w))
            frame = cv2.resize(
                frame,
                (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                interpolation=cv2.INTER_AREA,
            )
        fh, fw = frame.shape[:2]
        index = len(frames)
        frame_path = out / f"f{index:05d}_t{ts:09.2f}.jpg"
        encoded, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)])
        if not encoded:
            continue
        try:
            frame_path.write_bytes(buffer.tobytes())
        except OSError:
            continue  # 单帧写盘失败只丢该帧，不中断
        frames.append({
            "index": index,
            "t": round(ts, 3),
            "frame_path": str(frame_path),
            "width": fw,
            "height": fh,
        })

    if not frames:
        raise ValueError(f"没有抽到任何帧：{path}（时长 {duration}s，可能损坏或不受支持）")

    return {
        "video": str(path),
        "probe": info,
        "sample_fps": round(fps, 4),
        "step_s": round(step, 4),
        "max_frames": max_frames,
        "expected_frames": expected,
        "truncated": truncated,
        "decode_mode": "seek" if seek_mode else "sequential",
        "out_dir": str(out),
        "frames": frames,
        "sampling_wall_s": round(time.perf_counter() - started, 3),
    }


# ---------------------------------------------------------------- prompt 组装
def load_prompt(prompt_path: str | Path | None = None) -> str:
    """读 v3.1 协议全文；缺文件时给出可操作的报错。"""
    path = Path(prompt_path) if prompt_path is not None else DEFAULT_PROMPT_PATH
    if not path.exists():
        raise FileNotFoundError(f"找不到风险判定 prompt：{path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"prompt 文件为空：{path}")
    return text


def prompt_meta(prompt_text: str, prompt_path: str | Path | None = None) -> Dict[str, Any]:
    """记录 prompt 来源与指纹，方便报告里区分「同一把尺子」。"""
    digest = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:16]
    return {
        "path": str(Path(prompt_path) if prompt_path is not None else DEFAULT_PROMPT_PATH),
        "sha256_16": digest,
        "chars": len(prompt_text),
    }


def build_frame_prompt(prompt_text: str, *, video_name: str, index: int, total: int, t: float) -> str:
    """把 v3.1 全文包成「某一帧」的任务书；协议正文一字不改。"""
    op = _escape_prompt_value
    header = FRAME_PROMPT_HEADER.format(
        video=op(video_name),
        index=index + 1,
        total=total,
        t=float(t),
        sample_id=op(f"{Path(video_name).stem}_t{t:.2f}"),
    )
    return f"{header}\n\n{prompt_text}\n\n{FRAME_PROMPT_FOOTER}"


def _escape_prompt_value(value: str) -> str:
    """文件名/视频名进 prompt 前去掉引号换行，避免把动态内容变成指令。"""
    text = str(value).replace("\r", " ").replace("\n", " ")
    for ch in ('"', "`"):
        text = text.replace(ch, "'")
    return text[:160]


# ---------------------------------------------------------------- 单帧结果归一化
def normalize_frame_payload(raw: Any) -> Dict[str, Any]:
    """把模型的返回（v3.1 JSON / findings 列表 / JSON 字符串）归一成帧结论。

    规则：
    - `risk_types` 只保留注册表里的四个 core 类型；gap 类型（food_or_drink、
      container_bulging、ppe_missing）按 v3.1 永不进结论，只记 `gap_types`；
    - 注册表里查不到的类型记进 `unknown_types`，不静默丢也不进时间线；
    - `status` 缺失时按「有 core 风险=partial，没有=no」推断，并在 `status_source`
      里写明是推断的。
    """
    if isinstance(raw, str):
        from llm import extract_json  # 复用现有 JSON 容错解析

        raw = extract_json(raw)
    if not isinstance(raw, dict):
        raise TypeError(f"模型返回不是 JSON 对象：{type(raw).__name__}")

    declared = raw.get("risk_types")
    if declared is None:
        declared = raw.get("predicted_risk_types")
    if declared is None and isinstance(raw.get("findings"), list):  # MockLLM 的形状
        declared = [f.get("risk_type") for f in raw["findings"] if isinstance(f, dict)]
    if isinstance(declared, str):
        declared = [declared]
    declared_list = [str(item).strip() for item in (declared or []) if str(item or "").strip()]

    core: List[str] = []
    gap: List[str] = []
    unknown: List[str] = []
    for risk_type in declared_list:
        if risk_type in CORE_RISK_TYPES:
            if risk_type not in core:
                core.append(risk_type)
        elif risk_type in GAP_RISK_TYPES or risk_type in VISUAL_RISK_TYPES:
            if risk_type not in gap:
                gap.append(risk_type)
        elif is_valid_risk_type(risk_type):
            if risk_type not in gap:
                gap.append(risk_type)
        else:
            if risk_type not in unknown:
                unknown.append(risk_type)

    status_raw = raw.get("status") or raw.get("prediction_status")
    status_source = "model"
    if status_raw is None:
        status_raw = "partial" if core else "no"
        status_source = "inferred"
    status = str(status_raw).strip().lower() or "unknown"

    confidence = _clamp_confidence(raw.get("confidence"))
    evidence = raw.get("evidence") or raw.get("scene_description") or raw.get("reason") or ""
    evidence = str(evidence).strip()[:600]
    review_needed = raw.get("review_needed") or []
    if isinstance(review_needed, str):
        review_needed = [review_needed]
    review_needed = [str(item) for item in review_needed if str(item or "").strip()][:12]

    auto = raw.get("auto_decision_allowed")
    return {
        "risk_types": core,
        "gap_types": gap,
        "unknown_types": unknown,
        "status": status,
        "status_source": status_source,
        "confidence": confidence,
        "evidence": evidence,
        "review_needed": review_needed,
        "auto_decision_allowed": True if auto is True else (False if auto is False else None),
    }


def _clamp_confidence(value: Any) -> float:
    try:
        conf = float(value)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(conf) or math.isinf(conf):
        return 0.0
    return round(min(1.0, max(0.0, conf)), 3)


# ---------------------------------------------------------------- LLM 解析
def _resolve_llm(llm: Any = None) -> Tuple[Any, Dict[str, Any]]:
    """llm=None 时按 `.env`/`configs/llm_config.json` 建真客户端；没 Key 退 Mock。"""
    if llm is not None:
        # 注入的若是 llm.BaseLLM 子类，用它自己的 mode（api/mock）才不误导报告；
        # 纯 callable 没有 mode，标 injected。
        mode = str(getattr(llm, "mode", "") or "injected")
        return llm, {
            "mode": mode,
            "model": str(getattr(llm, "model", "injected") or "injected"),
            "base_url": str(getattr(llm, "base_url", "") or ""),
            "simulated": bool(getattr(llm, "is_simulated", False)),
        }
    try:
        from llm import build_vision_llm

        client = build_vision_llm()
        return client, {
            "mode": "api",
            "provider": str(getattr(client, "provider", "") or ""),
            "model": str(getattr(client, "model", "") or ""),
            "base_url": str(getattr(client, "base_url", "") or ""),
            "simulated": bool(getattr(client, "is_simulated", False)),
        }
    except Exception as err:  # noqa: BLE001 - 无 Key/配置坏都退模拟，但要把原因写清楚
        from llm import MockLLM

        return MockLLM(), {
            "mode": "mock",
            "model": "mock",
            "base_url": "",
            "simulated": True,
            "fallback_reason": f"{type(err).__name__}: {err}"[:240],
        }


def _call_frame_llm(llm: Any, frame: Dict[str, Any], prompt_text: str) -> Any:
    """调用视觉模型：BaseLLM 子类走 analyze_image；测试可注入 callable(frame, prompt)。"""
    if hasattr(llm, "analyze_image"):
        return llm.analyze_image(prompt_text, Path(frame["frame_path"]), task="perception")
    if callable(llm):
        return llm(dict(frame), prompt_text)
    raise TypeError("llm 必须是 llm.BaseLLM 实例，或 callable(frame, prompt)")


def _analyze_one_frame(
    llm: Any,
    frame: Dict[str, Any],
    prompt_text: str,
    simulated: bool,
) -> Dict[str, Any]:
    """分析单帧；**绝不抛异常**，失败也返回一条带 error 的记录。"""
    started = time.perf_counter()
    record: Dict[str, Any] = {
        "index": int(frame["index"]),
        "t": float(frame["t"]),
        "frame_path": str(frame["frame_path"]),
        "risk_types": [],
        "gap_types": [],
        "unknown_types": [],
        "status": "error",
        "status_source": "none",
        "confidence": 0.0,
        "evidence": "",
        "review_needed": [],
        "auto_decision_allowed": None,
        "error": None,
        "latency_s": None,
        "simulated": bool(simulated),
    }
    try:
        raw = _call_frame_llm(llm, frame, prompt_text)
        record.update(normalize_frame_payload(raw))
    except Exception as err:  # noqa: BLE001 - 单帧失败不拖垮全片
        record["error"] = f"{type(err).__name__}: {err}"[:500]
        record["status"] = "error"
        record["status_source"] = "none"
    record["latency_s"] = round(time.perf_counter() - started, 3)
    if simulated and not record["error"]:
        # 模拟结果不是结论：保留模型给的 status 便于 debug，但对外状态标 simulated
        record["simulated_status"] = record["status"]
        record["status"] = "simulated"
    return record


# ---------------------------------------------------------------- 时间线合并
def _finalize_event(event: Dict[str, Any], step: float) -> Dict[str, Any]:
    return {
        "type": event["type"],
        "start_t": round(event["start_t"], 3),
        "end_t": round(event["last_t"], 3),
        "count": event["count"],
        "max_conf": round(event["max_conf"], 3),
        # 覆盖时长 = 末帧-首帧+采样间隔：单帧事件也至少覆盖一个采样间隔
        "covered_s": round(event["last_t"] - event["start_t"] + step, 3),
        "start_index": event["first_index"],
        "end_index": event["last_index"],
    }


def build_timeline(frames: List[Dict[str, Any]], step: float = 1.0) -> List[Dict[str, Any]]:
    """把同类型的**连续采样帧**合并成事件：start_t/end_t/count/max_conf。

    失败帧视为「未知」而不是「无风险」：它会强制断开所有进行中的事件，
    避免把「没看清楚的那一秒」拼成「风险持续 N 秒」。同一类型中间空一帧就拆成
    两个事件，这是刻意的——间隔本身就是信息。
    """
    events: List[Dict[str, Any]] = []
    open_events: Dict[str, Dict[str, Any]] = {}
    for record in frames:
        t = float(record.get("t") or 0.0)
        conf = float(record.get("confidence") or 0.0)
        types = list(record.get("risk_types") or [])
        failed = bool(record.get("error"))

        for risk_type in list(open_events):
            event = open_events[risk_type]
            expected_t = event["last_t"] + step
            tolerance = max(0.25 * step, 0.05)
            # r896: 时间跳变/丢帧也必须断开——t=1 与 t=3 不能合成一个「持续 3 秒」。
            if failed or risk_type not in types or abs(t - expected_t) > tolerance:
                events.append(_finalize_event(open_events.pop(risk_type), step))
        if failed:
            continue

        for risk_type in types:
            event = open_events.get(risk_type)
            if event is None:
                open_events[risk_type] = {
                    "type": risk_type,
                    "start_t": t,
                    "last_t": t,
                    "count": 1,
                    "max_conf": conf,
                    "first_index": int(record.get("index") or 0),
                    "last_index": int(record.get("index") or 0),
                }
            else:
                event["count"] += 1
                event["last_t"] = t
                event["last_index"] = int(record.get("index") or 0)
                event["max_conf"] = max(event["max_conf"], conf)

    for risk_type in list(open_events):
        events.append(_finalize_event(open_events.pop(risk_type), step))
    events.sort(key=lambda item: (item["start_t"], item["type"]))
    return events


def _summarize(frames: List[Dict[str, Any]], timeline: List[Dict[str, Any]], meta: Dict[str, Any]) -> Dict[str, Any]:
    type_frame_counts: Dict[str, int] = {}
    type_max_conf: Dict[str, float] = {}
    event_counts: Dict[str, int] = {}
    status_counts: Dict[str, int] = {}
    review_counts: Dict[str, int] = {}
    gap_counts: Dict[str, int] = {}
    for record in frames:
        status = str(record.get("status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        for risk_type in record.get("risk_types") or []:
            type_frame_counts[risk_type] = type_frame_counts.get(risk_type, 0) + 1
            type_max_conf[risk_type] = max(type_max_conf.get(risk_type, 0.0), float(record.get("confidence") or 0.0))
        for tag in record.get("review_needed") or []:
            review_counts[tag] = review_counts.get(tag, 0) + 1
        for tag in record.get("gap_types") or []:
            gap_counts[tag] = gap_counts.get(tag, 0) + 1
    for event in timeline:
        event_counts[event["type"]] = event_counts.get(event["type"], 0) + 1

    return {
        "frames_total": len(frames),
        "frames_ok": sum(1 for record in frames if not record.get("error")),
        "frames_failed": sum(1 for record in frames if record.get("error")),
        "frames_with_risk": sum(1 for record in frames if record.get("risk_types")),
        "risk_type_frame_counts": dict(sorted(type_frame_counts.items())),
        "risk_type_event_counts": dict(sorted(event_counts.items())),
        "risk_type_max_conf": {key: round(value, 3) for key, value in sorted(type_max_conf.items())},
        "status_counts": dict(sorted(status_counts.items())),
        "review_needed_counts": dict(sorted(review_counts.items())),
        "gap_type_frame_counts": dict(sorted(gap_counts.items())),
        "event_count": len(timeline),
        "simulated": bool(meta.get("simulated")),
        "meets_1fps": bool(meta.get("meets_1fps")),
    }


# ---------------------------------------------------------------- 主入口
def analyze_video(
    video_path: str | Path,
    *,
    fps: float = DEFAULT_SAMPLE_FPS,
    workers: int = DEFAULT_WORKERS,
    max_frames: int = DEFAULT_MAX_FRAMES,
    llm: Any = None,
    prompt: Optional[str] = None,
    prompt_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    max_side: int = DEFAULT_MAX_SIDE,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    start_t: float = 0.0,
    seek_mode: Optional[bool] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    cancel_event: Any = None,
    total_timeout_s: Optional[float] = None,
) -> Dict[str, Any]:
    """对整段视频做「每秒至少 1 帧」的真实风险分析。

    参数：
        fps/workers/max_frames: 采样频率、并发线程数、帧数上限（截断会注明）。
        llm: `llm.BaseLLM` 实例（如 `build_vision_llm()`）或 `callable(frame, prompt)`；
             默认 None 时按 `.env` 建客户端，没 Key 自动退 Mock 并标 simulated。
        prompt/prompt_path: 覆盖 v3.1 prompt 全文/路径（默认用 r816 的 v3.1）。
        progress: 可选回调 `(done, total)`，CLI 用来打进度。
        cancel_event: 可选 event-like（``.is_set()``）；置位后在采样/等待/提交检查点
            抛 :class:`VideoAnalysisCancelled`（reason="cancel_event"），并取消未开始
            future、立刻释放线程池等待；不返回部分结果。
        total_timeout_s: 可选总墙钟上限（秒，含采样）；超时抛
            :class:`VideoAnalysisCancelled`（reason="timeout"）。

    返回 dict：`meta`（时长/采样帧数/fps/wall_s/measured_fps…）、`frames`（逐帧结论）、
    `timeline`（同类型连续帧合并的事件）、`summary`（类型计数/状态计数）。
    """
    workers = max(1, int(workers))
    fps_value = float(fps)
    if not math.isfinite(fps_value) or fps_value <= 0:
        raise ValueError(f"fps 必须 > 0 且为有限数，收到 {fps!r}")
    step = 1.0 / fps_value
    deadline: Optional[float] = None
    if total_timeout_s is not None:
        total_timeout_s = float(total_timeout_s)
        if not math.isfinite(total_timeout_s) or total_timeout_s <= 0:
            raise ValueError(f"total_timeout_s 必须 > 0 且为有限数，收到 {total_timeout_s!r}")
        deadline = time.monotonic() + total_timeout_s
    _check_analysis_stop(cancel_event, deadline)
    started = time.perf_counter()

    sampled = sample_frames(
        video_path,
        fps=fps,
        max_frames=max_frames,
        out_dir=out_dir,
        max_side=max_side,
        jpeg_quality=jpeg_quality,
        start_t=start_t,
        seek_mode=seek_mode,
        cancel_event=cancel_event,
        deadline=deadline,
    )
    _check_analysis_stop(cancel_event, deadline)
    sampled_at = time.perf_counter()
    frames = sampled["frames"]

    llm_client, llm_meta = _resolve_llm(llm)
    prompt_text = prompt if prompt is not None else load_prompt(prompt_path)
    prompt_info = prompt_meta(prompt_text, prompt_path)
    calls_before = int(getattr(llm_client, "calls", 0) or 0)
    _check_analysis_stop(cancel_event, deadline)

    video_name = Path(video_path).name
    total = len(frames)
    records: Dict[int, Dict[str, Any]] = {}
    pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="video-r876")
    futures: Dict[Any, int] = {}
    try:
        for frame in frames:
            _check_analysis_stop(cancel_event, deadline)
            frame_prompt = build_frame_prompt(
                prompt_text,
                video_name=video_name,
                index=frame["index"],
                total=total,
                t=frame["t"],
            )
            future = pool.submit(_analyze_one_frame, llm_client, frame, frame_prompt, llm_meta["simulated"])
            futures[future] = frame["index"]
        done = 0
        pending = set(futures)
        while pending:
            _check_analysis_stop(cancel_event, deadline)
            wait_timeout = 0.1
            if deadline is not None:
                wait_timeout = max(0.0, min(wait_timeout, deadline - time.monotonic()))
            completed, pending = wait(
                pending, timeout=wait_timeout, return_when=FIRST_COMPLETED
            )
            for future in completed:
                record = future.result()
                records[int(record["index"])] = record
                done += 1
                if progress is not None:
                    try:
                        progress(done, total)
                    except Exception:  # noqa: BLE001 - 进度回调坏了不许影响分析
                        pass
        _check_analysis_stop(cancel_event, deadline)
    except BaseException:
        # 不等待 in-flight 模型调用；未开始的 future 立即取消。旧结果只留在
        # 局部 records，不会构造成 meta/timeline、也不会被写结果文件。
        for future in futures:
            future.cancel()
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)
    analyzed_at = time.perf_counter()

    ordered = [records[index] for index in sorted(records)]
    wall_s = analyzed_at - started
    analyze_wall_s = analyzed_at - sampled_at
    frame_count = len(ordered)
    ok_count = sum(1 for record in ordered if not record.get("error"))
    duration = float(sampled["probe"]["duration_s"] or 0.0)
    wall_s_out = round(wall_s, 4)
    analyze_wall_s_out = round(analyze_wall_s, 4)
    measured_fps = round(frame_count / wall_s_out, 3) if wall_s_out > 0 else 0.0
    meta: Dict[str, Any] = {
        "video": str(video_path),
        "duration_s": sampled["probe"]["duration_s"],
        "native_fps": sampled["probe"]["native_fps"],
        "native_frames": sampled["probe"]["native_frames"],
        "resolution": f"{sampled['probe']['width']}x{sampled['probe']['height']}",
        "sample_fps": round(float(fps), 4),
        "step_s": round(step, 4),
        "expected_frames": sampled["expected_frames"],
        "sampled_frames": frame_count,
        "frames_analyzed": frame_count,
        "frames_ok": ok_count,
        "frames_failed": frame_count - ok_count,
        "truncated": sampled["truncated"],
        "decode_mode": sampled["decode_mode"],
        "workers": workers,
        "max_side": max_side,
        "sampling_wall_s": round(sampled_at - started, 3),
        "analyze_wall_s": analyze_wall_s_out,
        "wall_s": wall_s_out,
        # 口径就是任务书要求的：帧数 / 墙钟秒（含抽帧与写盘）
        "measured_fps": measured_fps,
        "measured_fps_analyze": (
            round(frame_count / analyze_wall_s_out, 3) if analyze_wall_s_out > 0 else 0.0
        ),
        "sample_coverage_fps": round(frame_count / duration, 3) if duration > 0 else None,
        "meets_1fps": bool(wall_s_out > 0 and measured_fps >= 1.0),
        "frames_dir": sampled["out_dir"],
        "simulated": bool(llm_meta["simulated"]),
    }
    timeline = build_timeline(ordered, step=step)
    summary = _summarize(ordered, timeline, meta)
    llm_info = dict(llm_meta)
    llm_info["calls"] = int(getattr(llm_client, "calls", 0) or 0) - calls_before

    return {
        "engine": "video_analyzer_r876",
        "video": str(video_path),
        "meta": meta,
        "prompt": prompt_info,
        "llm": llm_info,
        "frames": ordered,
        "timeline": timeline,
        "summary": summary,
    }


def write_result(result: Dict[str, Any], output_path: str | Path) -> Path:
    """把结果写成 JSON（UTF-8、不转义中文）。"""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path

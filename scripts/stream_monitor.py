"""准实时视频分析（采样式监控）：定时取帧 → 画面去重 → 逐帧分析 → 跨帧融合成事件 → 告警。

边界（先放在最前面，免得被读成「流式推理」）：
- **不是流式推理**。模型仍是一帧一张图地调用，没有视频编码器、没有目标跟踪、没有逐 token 输出；
- 两帧之间发生的事不会进入模型，一条事件最早也要等下一次取样才可能成立（延迟下限 = 间隔）；
- 「事件」= 同一风险在 ≥2 个不同画面里出现，只是计数与状态标记，不是完整的告警状态机：
  没有冷却期、没有「处置后解除」、没有派单。要真做实时，得换常驻 VLM 服务或本地小模型。

用法（三条，均在仓库根目录执行）：
    # 1) 帧目录源 + 模拟模式：没有摄像头、没有 API Key 也能完整演示
    .venv/Scripts/python.exe scripts/stream_monitor.py \
        --source D:/XHHinfo/tmp/stream-demo/frames --interval 1.0 --duration 10 \
        --mock --out D:/XHHinfo/tmp/stream-demo/out

    # 2) 视频源：按时间戳跳帧（需要 opencv-python）
    .venv/Scripts/python.exe scripts/stream_monitor.py \
        --source data/web_video/video_ppe_persist.mp4 --interval 1.0 --duration 12 \
        --out D:/XHHinfo/tmp/stream-video

    # 3) 摄像头 0：按真实时间取帧（Ctrl+C 结束也会先落盘）
    .venv/Scripts/python.exe scripts/stream_monitor.py --source 0 --interval 2.0 --duration 60 --mock

输出（<out>/ 下）：
    events.jsonl          一行一个成立的事件（first_seen_s / last_seen_s / frames / risk_type /
                          severity / evidence / status 等）
    stream_summary.json   取帧数 / 分析数 / 跳过数 / 事件数 / 模型调用数 / mode 等统计
    frames/               采样帧；进程结束时只留最后 1 帧，避免目录膨胀
    analysis/<序号>/      每个已分析帧的 pipeline 报告；结束时只留最后 1 份

退出码：0 正常｜2 源不可用（不存在/类型不支持/摄像头或视频打不开）｜3 目录里没有可用图片帧｜
        4 缺少 opencv（视频/摄像头源）
"""

import argparse
import json
import os
import shutil
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# 复用 pipeline 里的私有工具函数是**故意**的：去重阈值、签名算法、跨帧融合口径
# 必须和批量分析完全一致，否则监控里算出来的「持续」和报告里的对不上。
from pipeline import (  # noqa: E402
    IMAGE_SUFFIXES,
    VIDEO_SUFFIXES,
    SafetyAnalysisPipeline,
    _frame_signature,
    _scene_diff,
)

#: 16×16 灰度平均绝对差 ≤ 该值视为同一画面（与 `_cluster_frames` 的默认阈值一致）
DEDUP_THRESHOLD = 2.5
#: 至少出现在这么多个「不同画面」里才算持续，才升级为事件
MIN_EVENT_SCENES = 2
#: 每个风险最多记住这么多个画面代表签名；超出后不再累加（≥2 已足够判持续，只影响展示的计数）
MAX_SCENE_REPS = 12

EXIT_OK = 0
EXIT_BAD_SOURCE = 2
EXIT_EMPTY_DIR = 3
EXIT_NO_OPENCV = 4

#: events.jsonl 每行必须带的字段（测试与前端都按这个取）
EVENT_FIELDS = (
    "event_id", "risk_type", "severity", "status", "first_seen_s", "last_seen_s",
    "frames", "distinct_scenes", "needs_human_review", "evidence",
)
#: stream_summary.json 必须带的字段
SUMMARY_FIELDS = (
    "source", "source_kind", "scenario", "mode", "interval_s", "window", "duration_limit_s",
    "elapsed_s", "frames_taken", "frames_analyzed", "skipped_identical", "event_count",
    "transient_observations", "model_calls",
)

_SEVERITY_RANK = {"uncertain": 0, "low": 1, "medium": 2, "high": 3}


def _severity_rank(severity: str) -> int:
    return _SEVERITY_RANK.get(str(severity), 0)


def _short(text: str, limit: int = 72) -> str:
    """终端里的证据摘要：压掉换行、太长就截断（完整内容在 events.jsonl 里）。"""
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 3] + "..."


def event_status(distinct_scenes: int, min_scenes: int = MIN_EVENT_SCENES) -> str:
    """只出现在 1 个画面 = 瞬时观察；出现在 ≥2 个不同画面才算事件。

    单独抽出来是为了能被单元测试直接钉住：这条规则是整个模块最容易被改错的地方
    （把「帧数」当成「画面数」就会把一段静止画面里的重复帧误判成持续风险）。
    """
    return "event" if distinct_scenes >= min_scenes else "transient"


def should_analyze(prev_sig, sig, threshold: float = DEDUP_THRESHOLD) -> bool:
    """这一帧要不要送进模型：与「上一次真正分析的画面」比平均绝对差。

    - `prev_sig` 为 None：第一帧，必须分析；
    - `sig` 为 None：缺少 Pillow / 图片读不出来，算不出签名 —— 宁可多跑一次，
      也不要静默丢帧（丢帧等于漏报，且没有任何记录）；
    - 差值 ≤ threshold：同一画面重复编码/压缩噪声，跳过并计入 skipped_identical。
    """
    if prev_sig is None or sig is None:
        return True
    if len(prev_sig) != len(sig):
        return True
    return _scene_diff(prev_sig, sig) > threshold


class SourceError(RuntimeError):
    """输入源不可用：带退出码，main 里统一打印，不抛栈。"""

    def __init__(self, message: str, exit_code: int):
        super().__init__(message)
        self.exit_code = exit_code


def classify_source(source: str) -> Tuple[str, Any]:
    """把 --source 归一成 (类型, 目标)：camera=摄像头序号 / video=视频文件 / dir=帧目录。"""
    text = str(source).strip()
    if text.isdigit():
        return "camera", int(text)
    path = Path(text)
    if not path.exists():
        raise SourceError(f"源不存在：{path}", EXIT_BAD_SOURCE)
    if path.is_dir():
        return "dir", path
    if path.suffix.lower() in VIDEO_SUFFIXES:
        return "video", path
    raise SourceError(
        f"不支持的源类型：{path}（可用：摄像头序号 / 视频 {'/'.join(sorted(VIDEO_SUFFIXES))}"
        f" / 帧目录 {'/'.join(sorted(IMAGE_SUFFIXES))}）",
        EXIT_BAD_SOURCE,
    )


def _require_cv2():
    """摄像头/视频源才需要 opencv；目录源不需要，所以这里按需导入。"""
    try:
        import cv2  # type: ignore
    except Exception as exc:  # noqa: BLE001
        raise SourceError(
            "摄像头/视频源需要 opencv-python：请先 `pip install opencv-python`；"
            "没有摄像头时建议改用帧目录源（--source path/to/frames_dir/）",
            EXIT_NO_OPENCV,
        ) from exc
    return cv2


@dataclass
class SampledFrame:
    """一次取样：真正被落成文件的那一帧，以及它在源时间轴上的秒数。"""

    path: Path
    timestamp: float
    index: int


class FrameSource:
    """按 --interval 采样，把目录/视频/摄像头三种源统一成 (帧文件, 秒数)。

    目录源没有真实时间轴，第 i 帧的秒数记作 i*interval —— 这样在没有摄像头、
    也不能依赖外部视频的机器上，同样能演示「定时取样 + 去重 + 事件合并」。

    所有采样帧都会复制/写出到 `<out>/frames/`：一是三种源走同一条清理逻辑，
    二是 mock 模式靠文件名判断风险，保留原名才能演示（见 src/llm.py 的 _MOCK_NAME_RULES）。
    """

    def __init__(self, source: str, interval: float, duration: float, frames_dir: Path):
        self.interval = max(float(interval), 1e-3)
        self.duration = max(float(duration), 0.0)
        self.frames_dir = Path(frames_dir)
        self.label = str(source).strip()
        self._cap = None
        self.kind, self.target = classify_source(source)

        if self.kind == "dir":
            self.dir_files = sorted(
                (p for p in Path(self.target).iterdir()
                 if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES),
                key=lambda p: p.name,
            )
            if not self.dir_files:
                raise SourceError(
                    f"帧目录里没有可用图片帧：{self.target}"
                    f"（支持 {'/'.join(sorted(IMAGE_SUFFIXES))}）",
                    EXIT_EMPTY_DIR,
                )
        else:
            # 早失败：不要等 pipeline 起来、目录建好之后才发现没装 opencv
            _require_cv2()

        self.frames_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ 对外
    @property
    def hint(self) -> str:
        if self.kind == "dir":
            return f"{len(self.dir_files)} 帧，按文件名升序"
        if self.kind == "video":
            return "按时间戳跳帧"
        return "按真实时间取帧"

    def frames(self) -> Iterator[SampledFrame]:
        if self.kind == "dir":
            yield from self._dir_frames()
        elif self.kind == "video":
            yield from self._video_frames(Path(self.target))
        else:
            yield from self._camera_frames(int(self.target))

    def close(self) -> None:
        """释放摄像头/视频句柄。生成器被提前关闭时也要能走到这里。"""
        cap, self._cap = self._cap, None
        if cap is not None:
            try:
                cap.release()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------ 三种源
    def _dir_frames(self) -> Iterator[SampledFrame]:
        for index, path in enumerate(self.dir_files, start=1):
            timestamp = round((index - 1) * self.interval, 3)
            if self.duration > 0 and timestamp >= self.duration:
                return
            dest = self.frames_dir / f"{index:04d}_{path.name}"
            shutil.copyfile(path, dest)
            yield SampledFrame(dest, timestamp, index)

    def _video_frames(self, path: Path) -> Iterator[SampledFrame]:
        cv2 = _require_cv2()
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            raise SourceError(f"无法打开视频：{path}", EXIT_BAD_SOURCE)
        self._cap = cap

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0:
            # 少数容器读不到帧率；按 25 fps 估位置并在日志里说清楚，不假装精确
            print("[监控] ! 读不到视频帧率，按 25 fps 估算采样位置")
            fps = 25.0
        step = max(1, int(round(fps * self.interval)))

        pos, index = 0, 0
        while True:
            timestamp = round(pos / fps, 3)
            if self.duration > 0 and timestamp >= self.duration:
                return
            cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
            ok, frame = cap.read()
            if not ok:
                return
            index += 1
            dest = self.frames_dir / f"{index:04d}_{path.stem}.jpg"
            if not cv2.imwrite(str(dest), frame):
                raise SourceError(f"采样帧写入失败：{dest}", EXIT_BAD_SOURCE)
            yield SampledFrame(dest, timestamp, index)
            pos += step

    def _camera_frames(self, index_device: int) -> Iterator[SampledFrame]:
        cv2 = _require_cv2()
        cap = cv2.VideoCapture(index_device)
        if not cap.isOpened():
            raise SourceError(f"无法打开摄像头 {index_device}（被占用或没有权限？）", EXIT_BAD_SOURCE)
        self._cap = cap
        try:
            # 尽量把驱动缓冲压到 1 帧，减少「分析完回来读到的是旧画面」
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:  # noqa: BLE001
            pass

        started = time.monotonic()
        next_at, index = 0.0, 0
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            now = time.monotonic() - started
            if self.duration > 0 and now > self.duration:
                return
            if now < next_at:
                continue  # 源比采样间隔快，丢掉这帧
            index += 1
            dest = self.frames_dir / f"{index:04d}_camera.jpg"
            if not cv2.imwrite(str(dest), frame):
                raise SourceError(f"采样帧写入失败：{dest}", EXIT_BAD_SOURCE)
            yield SampledFrame(dest, round(now, 3), index)
            next_at = now + self.interval


@dataclass
class AnalyzedFrame:
    """一帧的分析结果。签名留着给「不同画面」判据用，findings 已剔除复核驳回项。"""

    index: int
    path: Path
    timestamp: float
    signature: Optional[List[int]]
    findings: List[Any]

    @property
    def risk_types(self) -> List[str]:
        return [f.risk_type for f in self.findings]


@dataclass
class Observation:
    """一个风险类型从「第一次被看到」到「是否升级为事件」的全部记账。"""

    risk_type: str
    severity: str
    evidence: str
    first_seen_s: float
    last_seen_s: float
    frames: int = 1
    #: 该风险出现过的「不同画面」代表签名；长度即 distinct_scenes
    scene_reps: List[List[int]] = field(default_factory=list)
    needs_human_review: bool = False
    status: str = "transient"        # transient（瞬时观察） / event（事件）
    event_id: str = ""
    time_range: str = ""
    window_note: str = ""
    window_persistence: float = 0.0

    @property
    def distinct_scenes(self) -> int:
        return len(self.scene_reps)

    def register_scene(self, signature: Optional[List[int]]) -> bool:
        """记录该风险出现过的画面，返回是否是一个新画面。

        没有签名时不做判断：宁可不升级，也不要拿「帧数」冒充「持续」——
        仓库里那条置信度被重复帧加成到 1.0 的误报就是这么来的。
        """
        if signature is None:
            return False
        for rep in self.scene_reps:
            if _scene_diff(signature, rep) <= DEDUP_THRESHOLD:
                return False
        if len(self.scene_reps) < MAX_SCENE_REPS:
            self.scene_reps.append(signature)
            return True
        return False

    def brief(self) -> Dict[str, Any]:
        return {
            "risk_type": self.risk_type,
            "status": self.status,
            "severity": self.severity,
            "first_seen_s": self.first_seen_s,
            "last_seen_s": self.last_seen_s,
            "frames": self.frames,
            "distinct_scenes": self.distinct_scenes,
            "needs_human_review": self.needs_human_review,
            "evidence": self.evidence,
        }

    def to_event(self) -> Dict[str, Any]:
        """events.jsonl 的一行。字段顺序按「人先看什么」排，不按字母。"""
        return {
            "event_id": self.event_id,
            "risk_type": self.risk_type,
            "severity": self.severity,
            "status": self.status,
            "first_seen_s": self.first_seen_s,
            "last_seen_s": self.last_seen_s,
            "frames": self.frames,
            "distinct_scenes": self.distinct_scenes,
            "needs_human_review": self.needs_human_review,
            "evidence": self.evidence,
            "time_range": self.time_range,
            "window_note": self.window_note,
            "window_persistence": self.window_persistence,
        }


def prune_to_latest(path: Path, keep: int = 1) -> int:
    """只留最新的 keep 个条目（帧文件或报告目录），删掉更早的，返回删除数。

    按文件名排序即可：采样帧和报告目录都用零填充序号命名。
    """
    path = Path(path)
    if not path.is_dir():
        return 0
    entries = sorted(path.iterdir(), key=lambda p: p.name)
    removed = 0
    for entry in entries[:-keep] if keep > 0 else entries:
        try:
            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def _clear_previous_run(out_dir: Path) -> None:
    """同目录重跑时先清掉上一轮带序号前缀的帧/报告。

    否则「只留最后 1 个」会按名字留成上一轮的旧文件，产物看起来像没更新。
    """
    for path in (out_dir / "frames").glob("[0-9][0-9][0-9][0-9]_*"):
        try:
            path.unlink()
        except OSError:
            pass
    for path in (out_dir / "analysis").glob("[0-9][0-9][0-9][0-9]"):
        shutil.rmtree(path, ignore_errors=True)


class StreamMonitor:
    """采样循环 + 事件记账 + 产物落盘。

    pipeline 在整个进程里只建一次：`analyze()` 是按增量统计 model_calls 的，
    每帧新建实例会让「模型调用数」每帧归零，成本统计就废了。
    """

    def __init__(
        self,
        pipeline: SafetyAnalysisPipeline,
        source: FrameSource,
        out_dir: Path,
        *,
        interval: float,
        duration: float,
        window: int,
        scenario: str,
        degraded_reason: str = "",
    ):
        self.pipeline = pipeline
        self.source = source
        self.out_dir = Path(out_dir)
        self.interval = interval
        self.duration = duration
        self.window_size = max(int(window), 2)
        self.scenario = scenario
        self.degraded_reason = degraded_reason
        self.mode = str(getattr(pipeline.llm, "mode", "unknown"))

        self.events_path = self.out_dir / "events.jsonl"
        self.summary_path = self.out_dir / "stream_summary.json"
        self.analysis_root = self.out_dir / "analysis"

        self.window_frames: deque = deque(maxlen=self.window_size)
        self.observations: Dict[str, Observation] = {}
        self.transient_printed: set = set()
        self.prev_sig = None
        self.frames_taken = 0
        self.frames_analyzed = 0
        self.skipped_identical = 0
        self.event_seq = 0
        self.interrupted = False
        self._warned_no_signature = False

    # ------------------------------------------------------------ 主循环
    def run(self) -> Dict[str, Any]:
        print(
            f"[监控] 源：{self.source.kind} {self.source.label}（{self.source.hint}）；"
            f"间隔 {self.interval:g}s；窗口 {self.window_size}；"
            f"上限 {self.duration:g}s（0=直到源结束）；场景 {self.scenario}；模式 {self.mode}"
        )
        print("[监控] 边界：定时取帧、逐帧分析，不是流式推理；两帧之间发生的事不会进入模型，"
              "延迟下限 = 取样间隔。")
        self.events_path.write_text("", encoding="utf-8")  # 没有事件时也要有文件

        started = time.monotonic()
        frames = self.source.frames()
        error = ""
        error_code = 0
        try:
            for frame in frames:
                self._handle(frame)
        except KeyboardInterrupt:
            self.interrupted = True
            print("\n[监控] 收到 Ctrl+C：先把已有事件落盘再退出（已成立的事件不会丢）。")
        except SourceError as exc:
            error, error_code = str(exc), exc.exit_code
            print(f"[错误] 取帧中断：{exc}")
        finally:
            close = getattr(frames, "close", None)
            if close is not None:
                close()
            self.source.close()
            elapsed = time.monotonic() - started
            self._prune_artifacts()
            self._flush_events()
            summary = self._write_summary(elapsed, error, error_code)
        return summary

    def _handle(self, frame: SampledFrame) -> None:
        self.frames_taken += 1
        signature = _frame_signature(frame.path)

        if not should_analyze(self.prev_sig, signature):
            self.skipped_identical += 1
            diff = _scene_diff(self.prev_sig, signature)
            print(
                f"[跳过重复画面] 帧 {frame.index:03d} t={frame.timestamp:.1f}s｜"
                f"与上次分析的画面平均绝对差 {diff:.2f} ≤ {DEDUP_THRESHOLD}｜"
                f"累计跳过 {self.skipped_identical} 帧"
            )
            return

        if signature is None and not self._warned_no_signature:
            self._warned_no_signature = True
            print("[监控] ! 算不出画面签名（缺 Pillow 或图片损坏）：去重失效，"
                  "「不同画面」也判不出来——宁可只报瞬时观察，也不拿帧数冒充持续。")

        diff_note = "首个画面" if self.prev_sig is None else f"画面变化 {_scene_diff(self.prev_sig, signature):.2f}"
        self.prev_sig = signature

        # 每一帧的报告单独落一个目录，结束时只留最后一份（不然 60 秒就 120 个文件）
        report = self.pipeline.analyze(
            frame.path, self.scenario, self.analysis_root / f"{frame.index:04d}"
        )
        self.frames_analyzed += 1
        findings = [f for f in report.findings if f.status != "rejected"]
        analyzed = AnalyzedFrame(
            index=frame.index,
            path=frame.path,
            timestamp=frame.timestamp,
            signature=signature,
            findings=findings,
        )
        self.window_frames.append(analyzed)

        if findings:
            types = "、".join(dict.fromkeys(analyzed.risk_types))
            print(f"[取帧 {frame.index:03d}] t={frame.timestamp:.1f}s 分析｜{diff_note}｜"
                  f"风险 {len(findings)} 条：{types}")
        else:
            print(f"[取帧 {frame.index:03d}] t={frame.timestamp:.1f}s 分析｜{diff_note}｜未发现风险")

        self._update_observations(analyzed)
        self._evaluate(analyzed)

    # ------------------------------------------------------------ 事件记账
    def _update_observations(self, analyzed: AnalyzedFrame) -> None:
        for finding in analyzed.findings:
            obs = self.observations.get(finding.risk_type)
            if obs is None:
                obs = Observation(
                    risk_type=finding.risk_type,
                    severity=finding.severity,
                    evidence=finding.evidence,
                    first_seen_s=analyzed.timestamp,
                    last_seen_s=analyzed.timestamp,
                    needs_human_review=bool(finding.needs_human_review),
                )
                self.observations[finding.risk_type] = obs
            else:
                obs.frames += 1
                obs.last_seen_s = analyzed.timestamp
                # 同一风险在不同帧可能被判成不同等级：告警取见过的最高等级
                if _severity_rank(finding.severity) >= _severity_rank(obs.severity):
                    obs.severity = finding.severity
                    obs.evidence = finding.evidence or obs.evidence
                elif not obs.evidence:
                    obs.evidence = finding.evidence
                obs.needs_human_review = obs.needs_human_review or bool(finding.needs_human_review)
            obs.register_scene(analyzed.signature)
            obs.time_range = f"{obs.first_seen_s:.1f}~{obs.last_seen_s:.1f} 秒"

    def _evaluate(self, analyzed: AnalyzedFrame) -> None:
        """窗口融合 + 事件升级。

        融合用 pipeline 自己的 `_temporal_fuse`（口径与批量分析一致）；
        但「是否升级」看的是 Observation 里累计的**不同画面数**，不是窗口内的帧数——
        窗口滑走后早期证据会掉出窗口，按帧数算会把持续风险误判成瞬时。
        """
        if not self.window_frames:
            return
        frames = [(af.path, af.timestamp) for af in self.window_frames]
        frame_results = [(pos, af.path.name, af.findings)
                         for pos, af in enumerate(self.window_frames)]
        fused_map = {item.risk_type: item for item in
                     SafetyAnalysisPipeline._temporal_fuse(frame_results, frames)}

        for risk_type in dict.fromkeys(analyzed.risk_types):
            obs = self.observations.get(risk_type)
            if obs is None:
                continue
            fused = fused_map.get(risk_type)
            if fused is not None:
                # 加「窗口内」前缀：fused 里的帧号是窗口内序号，直接写会让人误读成监控帧号
                note = fused.temporal_note
                obs.window_note = note if note == "单帧图像输入" else f"窗口内{note}"
                obs.window_persistence = round(float(fused.persistence), 3)
                if _severity_rank(fused.severity) > _severity_rank(obs.severity):
                    obs.severity = fused.severity

            if obs.status == "event":
                self._flush_events()  # 事件还在持续：刷新 last_seen_s
                continue
            if event_status(obs.distinct_scenes) == "event":
                obs.status = "event"
                self.event_seq += 1
                obs.event_id = f"event_{self.event_seq:04d}"
                self._print_event(obs, fused)
                self._flush_events()
            elif risk_type not in self.transient_printed:
                # 每个风险只打印第一次瞬时观察，避免同一画面反复告警刷屏
                self.transient_printed.add(risk_type)
                self._print_transient(obs, fused)

    def _print_event(self, obs: Observation, fused) -> None:
        window = f"｜窗口 {fused.frames_seen}/{fused.frames_total} 帧" if fused is not None else ""
        print(
            f"[事件 {obs.event_id}] t={obs.last_seen_s:.1f}s｜{obs.risk_type}｜{obs.severity}｜"
            f"持续画面 {obs.distinct_scenes} 个｜"
            f"需人工复核：{'是' if obs.needs_human_review else '否'}{window}｜"
            f"证据：{_short(obs.evidence)}"
        )

    def _print_transient(self, obs: Observation, fused) -> None:
        note = ""
        if fused is not None and fused.severity != obs.severity:
            note = f"｜跨帧融合已降级为 {fused.severity}"
        print(
            f"[瞬时观察] t={obs.last_seen_s:.1f}s｜{obs.risk_type}｜{obs.severity}｜"
            f"画面 {obs.distinct_scenes} 个（升级需 ≥{MIN_EVENT_SCENES}）｜"
            f"需人工复核：{'是' if obs.needs_human_review else '否'}{note}｜"
            f"证据：{_short(obs.evidence)}"
        )

    def _flush_events(self) -> None:
        """重写 events.jsonl，一行一个事件。

        用「整体重写」而不是「追加」：事件会随持续帧更新 last_seen_s/frames，
        追加会留下同一风险的多个版本，读的人还得自己去重。行数 ≤ 风险类型数，重写很便宜。
        """
        events = sorted(
            (o for o in self.observations.values() if o.status == "event"),
            key=lambda o: (o.first_seen_s, o.risk_type),
        )
        lines = [json.dumps(o.to_event(), ensure_ascii=False) for o in events]
        self.events_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    # ------------------------------------------------------------ 收尾
    def _prune_artifacts(self) -> None:
        if self.frames_taken == 0:
            return
        kept_frame = ""
        frame_files = sorted(self.source.frames_dir.glob("*"))
        if frame_files:
            kept_frame = frame_files[-1].name
        removed_frames = prune_to_latest(self.source.frames_dir, keep=1)
        removed_reports = prune_to_latest(self.analysis_root, keep=1)
        print(
            f"[清理] frames/ 保留最后 1 帧{('：' + kept_frame) if kept_frame else ''}"
            f"（删除 {removed_frames} 个）；analysis/ 保留最后 1 份报告（删除 {removed_reports} 个）"
        )

    def _write_summary(self, elapsed: float, error: str = "", error_code: int = 0) -> Dict[str, Any]:
        events = sorted(
            (o for o in self.observations.values() if o.status == "event"),
            key=lambda o: (o.first_seen_s, o.risk_type),
        )
        transients = sorted(
            (o for o in self.observations.values() if o.status != "event"),
            key=lambda o: (o.first_seen_s, o.risk_type),
        )
        summary = {
            "source": self.source.label,
            "source_kind": self.source.kind,
            "scenario": self.scenario,
            "mode": self.mode,
            "degraded_reason": self.degraded_reason,
            "interval_s": self.interval,
            "window": self.window_size,
            "duration_limit_s": self.duration,
            "elapsed_s": round(elapsed, 2),
            "frames_taken": self.frames_taken,
            "frames_analyzed": self.frames_analyzed,
            "skipped_identical": self.skipped_identical,
            "event_count": len(events),
            "transient_observations": len(transients),
            "model_calls": int(getattr(self.pipeline.llm, "calls", 0)),
            "events": [o.brief() for o in events],
            "transients": [o.brief() for o in transients],
            "interrupted": self.interrupted,
            "error": error,
            "error_code": error_code,
            "not_streaming": "采样式监控：按间隔取帧、逐帧分析，不是流式推理",
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return summary


def _force_utf8_stdout() -> None:
    """Windows 控制台默认 cp936，中文和符号会炸；与仓库其他脚本一致强制 UTF-8。

    pytest 的 capsys 会接管 sys.stdout，重设编码会让捕获内容错乱，所以测试下跳过。
    """
    if "pytest" in getattr(type(sys.stdout), "__module__", ""):
        return
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def _print_footer(summary: Dict[str, Any], out_dir: Path) -> None:
    events = summary.get("events") or []
    print(
        f"[汇总] 取帧 {summary['frames_taken']}｜分析 {summary['frames_analyzed']}｜"
        f"跳过重复 {summary['skipped_identical']}｜事件 {summary['event_count']}｜"
        f"瞬时观察 {summary['transient_observations']}｜模型调用 {summary['model_calls']} 次｜"
        f"用时 {summary['elapsed_s']}s"
    )
    print(f"[产物] {out_dir / 'events.jsonl'}（{len(events)} 行）")
    print(f"[产物] {out_dir / 'stream_summary.json'}")
    if summary.get("mode") == "mock":
        print("[提示] 当前是模拟模式：事件只用于验证流程，不能当作识别结论。")
    if summary.get("error"):
        print(f"[提示] 运行中出过错：{summary['error']}")


def main(argv: Optional[List[str]] = None) -> int:
    _force_utf8_stdout()
    parser = argparse.ArgumentParser(
        description="准实时（采样式）视频安全监控：定时取帧 → 画面去重 → 跨帧融合成事件")
    parser.add_argument("--source", required=True,
                        help="摄像头序号（0）/ 视频文件 / 帧序列目录（按文件名排序）")
    parser.add_argument("--interval", type=float, default=1.0, help="取样间隔（秒），默认 1.0")
    parser.add_argument("--duration", type=float, default=60.0,
                        help="最长运行秒数，0 表示直到源结束，默认 60")
    parser.add_argument("--window", type=int, default=3,
                        help="跨帧融合窗口（已分析画面数，至少 2），默认 3")
    parser.add_argument("--out", default="", help="输出目录，默认 reports/stream/<时间戳>/")
    parser.add_argument("--mock", action="store_true", help="强制模拟模式（无需 API Key）")
    parser.add_argument("--scenario", default="chemistry_lab", help="场景名，默认 chemistry_lab")
    args = parser.parse_args(argv)

    if args.interval <= 0:
        parser.error("--interval 必须为正数（秒）")
    if args.duration < 0:
        parser.error("--duration 不能为负（0 表示直到源结束）")
    if args.window < 2:
        parser.error("--window 至少为 2，否则任何风险都不可能算「持续出现」")

    out_dir = (Path(args.out) if args.out
               else PROJECT_ROOT / "reports" / "stream" / time.strftime("%Y%m%d_%H%M%S"))

    try:
        source = FrameSource(args.source, args.interval, args.duration, out_dir / "frames")
    except SourceError as exc:
        print(f"[错误] 源不可用：{exc}")
        return exc.exit_code

    # 没有 Key 时明确提示并降级，不靠 get_llm() 的静默回退：
    # 静默回退会让使用者以为自己在看真实模型结果。
    degraded_reason = ""
    mock = bool(args.mock)
    if not mock and not os.getenv("SAFETY_LLM_API_KEY"):
        mock = True
        degraded_reason = "未检测到 SAFETY_LLM_API_KEY，已自动降级为模拟模式"
        print("[监控] ! 未检测到 SAFETY_LLM_API_KEY → 自动降级为模拟模式（等价于 --mock；"
              "结果只能验证流程，不能当作识别结论）")
        print("       要接真实模型：在仓库根目录 .env 里填 SAFETY_LLM_API_KEY=... 或设置同名环境变量。")

    strategy_path = PROJECT_ROOT / "configs" / "strategy_current.json"
    if not strategy_path.exists():
        print(f"[错误] 缺少策略文件：{strategy_path}")
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    _clear_previous_run(out_dir)

    # 整个进程只建一个 pipeline：模型调用计数按实例累计，每帧新建会让统计归零
    pipeline = SafetyAnalysisPipeline(PROJECT_ROOT, strategy_path, force_mock=mock)
    monitor = StreamMonitor(
        pipeline, source, out_dir,
        interval=args.interval, duration=args.duration, window=args.window,
        scenario=args.scenario, degraded_reason=degraded_reason,
    )
    summary = monitor.run()
    _print_footer(summary, out_dir)
    if summary.get("error"):
        # 运行中源坏了（摄像头被拔、视频读不下去）也算「源不可用」，不要伪装成正常退出
        return int(summary.get("error_code") or 1)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

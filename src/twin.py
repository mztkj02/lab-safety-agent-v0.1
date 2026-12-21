"""风险推演（示意性数字沙盘）：2D 俯视运动学沙盘。

为什么单独做成一个模块
----------------------
课程项目的分析报告只给出静态结论（哪条规则命中、风险等级多少），
但非专业观众真正想问的是「然后呢」。本模块把这些结论「演」成一段
8 秒左右的俯视动画：人在哪、危险源在哪、什么时候会进入危险距离、
如果提前干预会怎样。

本模块**不是**三维渲染，也**不是**物理仿真
------------------------------------------
- 场景是 2D 俯视示意图；危险源和人员的位置来自「格位」映射表（人工设定的
  6~8 个预设工位），**不是**从图片里反解出来的像素坐标；
- 运动是「匀速直线 + 固定反应延迟 + 匀减速制动」，不涉及碰撞体、流体、
  摩擦、化学反应、热传导；
- 没有使用 Blender / Seedance / 任何 3D 引擎或游戏引擎，也没有真实拍摄素材；
- 输出只用于「向非专业观众解释风险如何随时间发展」，不能当安全距离、
  暴露剂量、事故概率的定量依据。

所有场景参数（格位坐标、危险半径、步行速度、视距、反应时间、减速度）
都是人工设定的示意值，写死在下面的常量与映射表里，签入版本库，可审计、可复现。

主要接口
--------
- ``load_scene_from_report(path)``  读 ``reports/**/*_report.json`` → ``Scene``
- ``simulate(scene, duration_s, dt, intervention)`` → ``SimResult``
- ``counterfactual(scene)`` → 不干预 / 三种干预的对照表
- ``render_animation(frames, out_path)`` → GIF（或 MP4）+ ``contact_sheet.png``
- ``demo_scene()`` → 报告缺字段时的内置兜底场景
"""

import json
import math
import os
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ------------------------------------------------------------------ 诚实性声明

DISCLAIMER = (
    "示意性推演，非真实拍摄，非物理仿真。画面由 2D 俯视运动学沙盘生成："
    "人员按匀速直线行走，发现危险源后有固定反应延迟，再以恒定减速度制动；"
    "场景位置来自人工设定的格位映射，不是从图像反解出的像素坐标。"
    "本结果仅用于向非专业观众解释风险如何随时间发展，"
    "不能作为安全距离、暴露剂量或事故概率的定量依据。"
)

#: 供 twin.json / 报告引用的机器可读标记
SCHEMATIC = True
PHYSICS_MODEL = "kinematic_2d"
NOT_BLENDER = True

# ------------------------------------------------------------------ 场地与常量

#: 俯视场地尺寸（米）。这是一个「示意实验室」，10 m x 6 m 刚好够放下
#: 一排实验台、一条通道和两个角落设施。
FIELD_WIDTH = 10.0
FIELD_HEIGHT = 6.0

#: 人员视距（米）：只有危险源进入这个半径、且在前方，才会被发现。
#: 取 1.8 m ≈ 低头走路时余光能扫到的地面范围。
SIGHT_DISTANCE = 1.8

#: 反应延迟（秒）：发现危险到踩下刹车之间的时间。0.6 s 是「低头走路、
#: 注意力不在正前方」时的保守取值，不是任何人因工程标准。
REACTION_TIME = 0.6

#: 制动减速度（m/s²）：匀减速停住，2.5~3.0 是正常步速下的常见量级。
BRAKE_DECEL = 3.0

#: 人体半径（米）：判定「进入危险距离」时把人的身体厚度算进去。
PERSON_RADIUS = 0.25

#: 隔离栏半径（米）：干预 ``{"type": "barrier"}`` 的默认阻挡半径。
BARRIER_RADIUS = 0.45

#: 单人最多展示几个（多了画面糊成一团，且对解释没有帮助）
MAX_PERSONS = 6

# ------------------------------------------------------------------ 预设格位
#
# 6~8 个预设格位。所有位置都是「示意坐标」：单位米，原点在场地左下角，
# x 向右、y 向上（渲染时会翻成屏幕坐标）。报告里的 location 是自由文本，
# 一律通过下面的关键字表映射到这些格位，**不存在**像素坐标。
SLOTS: Dict[str, Dict[str, Any]] = {
    "bench_left": {"label": "左侧实验台", "xy": (1.9, 3.6)},
    "bench_center": {"label": "中央实验台", "xy": (5.0, 3.6)},
    "bench_right": {"label": "右侧实验台", "xy": (8.1, 3.6)},
    "bench_edge": {"label": "实验台边缘", "xy": (3.4, 2.55)},
    "aisle": {"label": "地面/通道", "xy": (5.0, 1.3)},
    "sink": {"label": "水槽/洗涤区", "xy": (1.1, 1.1)},
    "shelf": {"label": "试剂柜/储物架", "xy": (8.6, 1.2)},
    "corner": {"label": "角落/门口", "xy": (9.0, 5.0)},
}

#: 每个格位默认的「人员来向」：(dx, dy) 是「从危险源指向人员起点」的方向。
#: 例如实验台前的位置，人是沿通道从下方走过来的，所以取 (0, -1)。
SLOT_APPROACH: Dict[str, Tuple[float, float]] = {
    "bench_left": (0.0, -1.0),
    "bench_center": (0.0, -1.0),
    "bench_right": (0.0, -1.0),
    "bench_edge": (0.0, -1.0),
    "aisle": (-1.0, 0.0),
    "sink": (1.0, 0.0),
    "shelf": (1.0, 0.0),
    "corner": (0.15, -1.0),
}

#: 人员起点与危险源的距离（米）。3 m 在 1.2 m/s 的正常步速下约走 2.5 秒，
#: 8 秒的推演里正好能完整演完「走近 → 发现 → 制动 → 停住」。
APPROACH_DISTANCE = 3.0

#: 找不到任何关键字时回退的格位（并在 meta 里记录，绝不静默假装映射成功）
DEFAULT_SLOT = "bench_edge"

#: 位置自由文本 → 格位。**顺序有意义**：先匹配更具体的关键词，
#: 「实验台边缘」必须比「实验台」先命中，否则台边会被当成台面。
LOCATION_RULES: Tuple[Tuple[str, str], ...] = (
    ("边缘", "bench_edge"),
    ("台边", "bench_edge"),
    ("桌边", "bench_edge"),
    ("bench edge", "bench_edge"),
    ("水槽", "sink"),
    ("水池", "sink"),
    ("洗涤", "sink"),
    ("洗手", "sink"),
    ("sink", "sink"),
    ("试剂柜", "shelf"),
    ("储物", "shelf"),
    ("架子", "shelf"),
    ("柜", "shelf"),
    ("shelf", "shelf"),
    ("cabinet", "shelf"),
    ("角落", "corner"),
    ("门口", "corner"),
    ("门", "corner"),
    ("corner", "corner"),
    ("door", "corner"),
    ("通道", "aisle"),
    ("走道", "aisle"),
    ("过道", "aisle"),
    ("走廊", "aisle"),
    ("地面", "aisle"),
    ("地上", "aisle"),
    ("地板", "aisle"),
    ("floor", "aisle"),
    ("aisle", "aisle"),
    ("aisle way", "aisle"),
    ("左", "bench_left"),
    ("left", "bench_left"),
    ("右", "bench_right"),
    ("right", "bench_right"),
    ("中央", "bench_center"),
    ("中间", "bench_center"),
    ("台面", "bench_center"),
    ("实验台", "bench_center"),
    ("bench", "bench_center"),
)

# ------------------------------------------------------------------ 风险类型映射
#
# 【重要】这张表是**人工设定的示意映射，不是识别结果**。
# 它回答的是「如果报告说某处存在某类风险，那么在沙盘里把它画成什么、
# 放在哪个格位、默认危险半径多大、附近的人以多快的速度行走」。
# 表中的数值没有任何实验测量依据，全部是可读、可改的示意参数；
# 改表只影响动画观感，不影响上游识别结论。
#
# 危险源种类只取 5 种（热源 / 洒漏区 / 敞口试剂 / 地面障碍 / 饮食杯），
# 保证非专业观众一眼能认出「这团红圈是什么」。
#: (关键字, 示意参数)。匹配时先查精确等于关键字，再按顺序做子串匹配。
RISK_TYPE_RULES: Tuple[Tuple[str, Dict[str, Any]], ...] = (
    # ---- 热源：电炉、加热板、明火
    ("heat_source", {"kind": "热源", "slot": "bench_center", "danger": 0.85, "speed": 1.15}),
    ("hot_plate", {"kind": "热源", "slot": "bench_center", "danger": 0.85, "speed": 1.15}),
    ("heat", {"kind": "热源", "slot": "bench_center", "danger": 0.85, "speed": 1.15}),
    ("burn", {"kind": "热源", "slot": "bench_center", "danger": 0.85, "speed": 1.15}),
    ("fire", {"kind": "热源", "slot": "bench_center", "danger": 0.85, "speed": 1.15}),
    # ---- 洒漏区：液体/粉末洒在地上
    ("chemical_spill", {"kind": "洒漏区", "slot": "aisle", "danger": 1.15, "speed": 1.30}),
    ("liquid_spill", {"kind": "洒漏区", "slot": "aisle", "danger": 1.15, "speed": 1.30}),
    ("spill", {"kind": "洒漏区", "slot": "aisle", "danger": 1.15, "speed": 1.30}),
    ("leak", {"kind": "洒漏区", "slot": "aisle", "danger": 1.15, "speed": 1.30}),
    # ---- 敞口试剂：没盖盖子的瓶子、未贴标签的容器
    ("open_reagent", {"kind": "敞口试剂", "slot": "bench_left", "danger": 0.85, "speed": 1.20}),
    ("reagent", {"kind": "敞口试剂", "slot": "bench_left", "danger": 0.85, "speed": 1.20}),
    ("unlabeled", {"kind": "敞口试剂", "slot": "bench_left", "danger": 0.85, "speed": 1.20}),
    ("open_container", {"kind": "敞口试剂", "slot": "bench_left", "danger": 0.85, "speed": 1.20}),
    # ---- 地面障碍：气瓶、凳子、纸箱
    ("floor_obstacle", {"kind": "地面障碍", "slot": "aisle", "danger": 0.80, "speed": 1.35}),
    ("obstacle", {"kind": "地面障碍", "slot": "aisle", "danger": 0.80, "speed": 1.35}),
    ("trip", {"kind": "地面障碍", "slot": "aisle", "danger": 0.80, "speed": 1.35}),
    ("blocked", {"kind": "地面障碍", "slot": "aisle", "danger": 0.80, "speed": 1.35}),
    # ---- 饮食杯：实验室里不该出现的饮料杯
    ("food_drink", {"kind": "饮食杯", "slot": "bench_right", "danger": 0.70, "speed": 1.00}),
    ("drink", {"kind": "饮食杯", "slot": "bench_right", "danger": 0.70, "speed": 1.00}),
    ("food", {"kind": "饮食杯", "slot": "bench_right", "danger": 0.70, "speed": 1.00}),
    ("eating", {"kind": "饮食杯", "slot": "bench_right", "danger": 0.70, "speed": 1.00}),
    ("cup", {"kind": "饮食杯", "slot": "bench_right", "danger": 0.70, "speed": 1.00}),
    # ---- PPE 缺失：人不戴护目镜/手套在台边操作，最近的危险源按「敞口试剂」画
    ("ppe_missing", {"kind": "敞口试剂", "slot": "bench_edge", "danger": 0.80, "speed": 1.25}),
    ("ppe", {"kind": "敞口试剂", "slot": "bench_edge", "danger": 0.80, "speed": 1.25}),
    ("goggle", {"kind": "敞口试剂", "slot": "bench_edge", "danger": 0.80, "speed": 1.25}),
    ("glove", {"kind": "敞口试剂", "slot": "bench_edge", "danger": 0.80, "speed": 1.25}),
    ("mask", {"kind": "敞口试剂", "slot": "bench_edge", "danger": 0.80, "speed": 1.25}),
)

#: 完全不认识的风险类型：画一个「未分类危险源」在台边，速度用默认步速。
#: 这样即使上游新增了风险类型，沙盘也不会崩，但会在 meta 里标注出来。
DEFAULT_RISK_RULE: Dict[str, Any] = {
    "kind": "未分类危险源",
    "slot": DEFAULT_SLOT,
    "danger": 1.00,
    "speed": 1.20,
}

#: 危险源配色（RGBA），按种类区分，渲染用
HAZARD_COLORS: Dict[str, Tuple[int, int, int]] = {
    "热源": (214, 48, 49),
    "洒漏区": (142, 68, 173),
    "敞口试剂": (230, 126, 34),
    "地面障碍": (108, 122, 137),
    "饮食杯": (243, 156, 18),
    "未分类危险源": (192, 57, 43),
}

#: 危险源英文名（没有中文字体时用，避免缺字崩溃）
HAZARD_KIND_EN: Dict[str, str] = {
    "热源": "heat source",
    "洒漏区": "spill zone",
    "敞口试剂": "open reagent",
    "地面障碍": "floor obstacle",
    "饮食杯": "food/drink cup",
    "未分类危险源": "unclassified hazard",
}

#: 三种干预的默认参数。改这里就能改对照表的四行内容。
INTERVENTIONS: List[Dict[str, Any]] = [
    {"name": "减速（×0.5）", "type": "slow_down", "factor": 0.5},
    {"name": "绕行（偏移 1.3 m）", "type": "detour", "offset": 1.3},
    {"name": "隔离栏（阻挡路径）", "type": "barrier", "x": None, "y": None},
]


class TwinReportError(ValueError):
    """报告无法用来构造推演场景（文件缺失、不是 JSON、没有 findings 等）。

    CLI 捕获它之后回退到 ``demo_scene()``，并把原因写进 ``twin.json``。
    """


# ------------------------------------------------------------------ 数据结构


@dataclass
class Hazard:
    """场景里的一个危险源（俯视示意圆形区域）。"""

    hazard_id: str
    kind: str
    x: float
    y: float
    #: 危险半径（米）：人员中心进入这个半径即视为「暴露」，示意值
    danger_radius: float
    slot: str
    slot_label: str
    source_risk_type: str
    severity: str = ""
    confidence: float = 0.0

    @property
    def threshold(self) -> float:
        """判定阈值 = 危险半径 + 人体半径。"""
        return self.danger_radius + PERSON_RADIUS

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hazard_id": self.hazard_id,
            "kind": self.kind,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "danger_radius_m": round(self.danger_radius, 3),
            "threshold_m": round(self.threshold, 3),
            "slot": self.slot,
            "slot_label": self.slot_label,
            "source_risk_type": self.source_risk_type,
            "severity": self.severity,
            "confidence": self.confidence,
        }


@dataclass
class Person:
    """场景里的一个人：起点、目标、步速、朝向。"""

    person_id: str
    x: float
    y: float
    dest_x: float
    dest_y: float
    speed: float
    heading_deg: float
    slot: str
    slot_label: str
    source_risk_type: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "person_id": self.person_id,
            "start": [round(self.x, 3), round(self.y, 3)],
            "destination": [round(self.dest_x, 3), round(self.dest_y, 3)],
            "speed_mps": round(self.speed, 3),
            "heading_deg": round(self.heading_deg, 1),
            "target_slot": self.slot,
            "target_slot_label": self.slot_label,
            "source_risk_type": self.source_risk_type,
        }


@dataclass
class SafetyBoundary:
    """安全区边界：人员应当待在其中的可行走区域（示意矩形）。"""

    points: List[Tuple[float, float]]
    label: str = "安全区边界（示意）"

    def contains(self, x: float, y: float) -> bool:
        return min(p[0] for p in self.points) <= x <= max(p[0] for p in self.points) and \
            min(p[1] for p in self.points) <= y <= max(p[1] for p in self.points)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "points": [[round(p[0], 3), round(p[1], 3)] for p in self.points],
        }


@dataclass
class Scene:
    """一个可推演的俯视示意场景。"""

    sample_id: str
    hazards: List[Hazard]
    persons: List[Person]
    safety_boundary: SafetyBoundary
    input_path: str = ""
    source_report: str = ""
    field_width: float = FIELD_WIDTH
    field_height: float = FIELD_HEIGHT
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "input_path": self.input_path,
            "source_report": self.source_report,
            "field": {"width_m": self.field_width, "height_m": self.field_height},
            "hazards": [h.to_dict() for h in self.hazards],
            "persons": [p.to_dict() for p in self.persons],
            "safety_boundary": self.safety_boundary.to_dict(),
            "meta": self.meta,
        }


@dataclass
class SimStep:
    """一步仿真结果。"""

    t: float
    positions: Dict[str, Tuple[float, float]]
    distances: Dict[str, float]  # "P1|H1" -> 距离（米）
    min_distance: float
    in_danger: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "t": round(self.t, 3),
            "positions": {k: [round(v[0], 3), round(v[1], 3)] for k, v in self.positions.items()},
            "min_distance_m": round(self.min_distance, 3),
            "in_danger": self.in_danger,
        }


@dataclass
class SimResult:
    """一次推演（某个情景）的完整结果。"""

    duration_s: float
    dt: float
    steps: List[SimStep]
    triggered: bool
    triggered_at_s: Optional[float]
    min_distance: float
    min_distance_at_s: float
    hits: List[Dict[str, Any]]
    label: str = "不干预"
    label_en: str = "baseline"
    intervention: Optional[Dict[str, Any]] = None
    params: Dict[str, Any] = field(default_factory=dict)
    safety_exit_at_s: Optional[float] = None

    def to_dict(self, include_steps: bool = False) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "label": self.label,
            "label_en": self.label_en,
            "intervention": self.intervention,
            "duration_s": self.duration_s,
            "dt": self.dt,
            "triggered": self.triggered,
            "triggered_at_s": self.triggered_at_s,
            "min_distance_m": round(self.min_distance, 3),
            "min_distance_at_s": round(self.min_distance_at_s, 3),
            "safety_exit_at_s": self.safety_exit_at_s,
            "hits": self.hits,
            "params": self.params,
        }
        if include_steps:
            data["steps"] = [s.to_dict() for s in self.steps]
        return data


@dataclass
class FrameState:
    """动画里的一帧：位置、轨迹、状态、所属场景。"""

    t: float
    positions: Dict[str, Tuple[float, float]]
    trails: Dict[str, List[Tuple[float, float]]]
    min_distance: float
    in_danger: bool
    label: str
    duration_s: float
    scene: Optional[Scene] = None
    triggered_at_s: Optional[float] = None
    intervention: Optional[Dict[str, Any]] = None
    label_en: str = ""


# ------------------------------------------------------------------ 读报告


def _read_text(path: Path) -> Tuple[str, str]:
    """按 UTF-8 → GBK 顺序尝试解码，返回 (文本, 编码名)。

    仓库里 ``reports/ppe_example_report.json`` 的中文字段是「中文写成 GBK 字节
    又被当成 UTF-8 读」的典型损坏结果，字符已经不可逆地丢了。这里不猜、不修，
    只把编码名记进 meta，让位置文本走「回退默认格位」的正常路径。
    """
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    # 最后兜底：latin-1 永不失败，但中文会变成乱码 —— 会被识别为「未映射」
    return raw.decode("latin-1", errors="replace"), "latin-1(降级)"


def _looks_broken(text: str) -> bool:
    """判断文本是否明显是编码损坏的产物（U+FFFD 或 C1 控制字符）。"""
    if not text:
        return False
    if "\ufffd" in text:
        return True
    return any(0x80 <= ord(ch) <= 0x9F for ch in text)


def _resolve_location(raw: Any, rules: Sequence[Tuple[str, str]] = LOCATION_RULES) -> Tuple[str, str, str]:
    """把自由文本位置映射到预设格位。

    返回 ``(slot, via, note)``，``via`` 是 ``"keyword"`` 或 ``"default"``。
    认不出来的文本一律回退 ``DEFAULT_SLOT``，并且 note 说明原因 ——
    不假装有坐标，也不假装映射成功。
    """
    text = str(raw or "").strip()
    if not text:
        return DEFAULT_SLOT, "default", "location 为空"
    low = text.lower()
    for key, slot in rules:
        if key in low:
            return slot, "keyword", "命中关键字「%s」" % key
    if _looks_broken(text):
        return DEFAULT_SLOT, "default", "文本含编码替换字符（原报告编码损坏），关键字无法命中"
    return DEFAULT_SLOT, "default", "关键字未命中，回退默认格位"


def _resolve_risk_type(risk_type: str) -> Tuple[Dict[str, Any], bool]:
    """risk_type → 示意场景参数。返回 (参数, 是否命中已知类型)。"""
    key = (risk_type or "").strip().lower()
    for name, spec in RISK_TYPE_RULES:
        if key == name:
            return dict(spec), True
    for name, spec in RISK_TYPE_RULES:
        if name in key or (key and key in name):
            return dict(spec), True
    return dict(DEFAULT_RISK_RULE), False


def _clamp(v: float, low: float, high: float) -> float:
    return low if v < low else (high if v > high else v)


def _safe_float(value: Any, default: float) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(out) or math.isinf(out):
        return default
    return out


def _build_scene(data: Dict[str, Any], source: str, encoding: str = "utf-8") -> Scene:
    """从报告字典构造场景（load_scene_from_report 与 demo_scene 共用）。

    报告里缺哪些字段就补哪些，并把缺失项记进 ``meta["report_fields_missing"]``。
    """
    if not isinstance(data, dict):
        raise TwinReportError("报告根节点不是 JSON 对象")

    sample_id = str(data.get("sample_id") or Path(source).stem or "unknown")
    input_path = str(data.get("input_path") or "")
    findings = data.get("findings")
    if findings is None:
        for alt in ("risks", "results", "items"):
            if isinstance(data.get(alt), list):
                findings = data.get(alt)
                break
    missing: List[str] = []
    if not data.get("sample_id"):
        missing.append("sample_id")
    if not data.get("input_path"):
        missing.append("input_path")
    if "findings" not in data:
        missing.append("findings")

    if not isinstance(findings, list) or not findings:
        raise TwinReportError("报告里没有可用的 findings（%s），无法构造推演场景" % source)

    hazards: List[Hazard] = []
    persons: List[Person] = []
    applied: List[Dict[str, Any]] = []
    locations: List[Dict[str, Any]] = []
    fallbacks: List[Dict[str, Any]] = []
    skipped: List[str] = []
    risk_fallbacks: List[Dict[str, Any]] = []
    used_starts: List[Tuple[float, float]] = []

    for idx, item in enumerate(findings):
        if not isinstance(item, dict):
            skipped.append("第 %d 条 finding 不是对象" % (idx + 1))
            continue
        if len(hazards) >= MAX_PERSONS:
            skipped.append("超过 %d 个场景元素，第 %d 条起不展示" % (MAX_PERSONS, idx + 1))
            continue

        risk_type = str(item.get("risk_type") or "").strip()
        spec, known = _resolve_risk_type(risk_type)
        if not known:
            risk_fallbacks.append({"raw": risk_type, "kind": spec["kind"],
                                   "reason": "risk_type 不在映射表中，使用默认示意参数"})

        slot = spec["slot"]
        raw_loc = item.get("location")
        if raw_loc not in (None, ""):
            slot, via, note = _resolve_location(raw_loc)
            locations.append({"finding": idx + 1, "raw": str(raw_loc),
                              "slot": slot, "slot_label": SLOTS[slot]["label"],
                              "via": via, "note": note})
            if via == "default":
                fallbacks.append({"finding": idx + 1, "raw": str(raw_loc),
                                  "slot": slot, "slot_label": SLOTS[slot]["label"],
                                  "reason": note})
        else:
            locations.append({"finding": idx + 1, "raw": "", "slot": slot,
                              "slot_label": SLOTS[slot]["label"], "via": "risk_type",
                              "note": "报告未给 location，按 risk_type 的默认格位"})

        hx, hy = SLOTS[slot]["xy"]
        hid = "H%d" % (len(hazards) + 1)
        hazard = Hazard(
            hazard_id=hid,
            kind=spec["kind"],
            x=hx,
            y=hy,
            danger_radius=_safe_float(spec["danger"], 1.0),
            slot=slot,
            slot_label=SLOTS[slot]["label"],
            source_risk_type=risk_type or "(未命名)",
            severity=str(item.get("severity") or ""),
            confidence=round(_safe_float(item.get("confidence"), 0.0), 3),
        )

        # ---- 人员：从该格位的默认来向走 3 m 处出发，目标是危险源所在工位
        ax, ay = SLOT_APPROACH.get(slot, (0.0, -1.0))
        norm = math.hypot(ax, ay) or 1.0
        sx = hx + ax / norm * APPROACH_DISTANCE
        sy = hy + ay / norm * APPROACH_DISTANCE
        sx = _clamp(sx, 0.6, FIELD_WIDTH - 0.6)
        sy = _clamp(sy, 0.6, FIELD_HEIGHT - 0.6)
        # 多条 finding 落在同一处时，沿垂直方向错开，避免两个圆点完全重叠
        guard = 0
        while any(math.hypot(sx - ux, sy - uy) < 0.35 for ux, uy in used_starts) and guard < 8:
            sx = _clamp(sx - ay / norm * 0.35, 0.6, FIELD_WIDTH - 0.6)
            sy = _clamp(sy + ax / norm * 0.35, 0.6, FIELD_HEIGHT - 0.6)
            guard += 1
        used_starts.append((sx, sy))
        heading = math.degrees(math.atan2(hy - sy, hx - sx)) % 360.0
        person = Person(
            person_id="P%d" % (len(persons) + 1),
            x=sx,
            y=sy,
            dest_x=hx,
            dest_y=hy,
            speed=_safe_float(spec["speed"], 1.2),
            heading_deg=heading,
            slot=slot,
            slot_label=SLOTS[slot]["label"],
            source_risk_type=hazard.source_risk_type,
        )
        hazards.append(hazard)
        persons.append(person)
        applied.append({
            "finding": idx + 1,
            "risk_type": hazard.source_risk_type,
            "hazard_kind": hazard.kind,
            "hazard_slot": slot,
            "hazard_slot_label": hazard.slot_label,
            "danger_radius_m": hazard.danger_radius,
            "person_start": [round(sx, 3), round(sy, 3)],
            "person_speed_mps": person.speed,
            "time_range_reported": str(item.get("time_range") or ""),
            "status": str(item.get("status") or ""),
        })

    if not hazards:
        raise TwinReportError("findings 里没有可用的风险条目（%s）" % source)

    boundary = SafetyBoundary(points=[
        (0.35, 0.35),
        (FIELD_WIDTH - 0.35, 0.35),
        (FIELD_WIDTH - 0.35, FIELD_HEIGHT - 0.35),
        (0.35, FIELD_HEIGHT - 0.35),
    ])

    meta = {
        "note": (
            "risk_type / location → 场景元素 的映射是本模块里人工设定的【示意映射】，"
            "不是识别结果：它只决定动画里画什么、放在哪个格位，"
            "不改变上游报告的风险等级与置信度。"
        ),
        "mapping_scope": "hazard_kind / slot / danger_radius / person_speed 均为示意参数，无实验测量依据",
        "risk_type_applied": applied,
        "risk_type_fallbacks": risk_fallbacks,
        "location_resolution": locations,
        "location_fallbacks": fallbacks,
        "slots": {k: {"label": v["label"], "xy": list(v["xy"])} for k, v in SLOTS.items()},
        "location_keywords": [[k, v] for k, v in LOCATION_RULES],
        "default_slot": DEFAULT_SLOT,
        "default_slot_label": SLOTS[DEFAULT_SLOT]["label"],
        "person_placement_rule": (
            "人员起点 = 危险源格位 + 该格位的默认来向 × %.1f m（超出场地则夹到边界内）；"
            "目标是危险源所在工位（示意假设：人员正走向那个操作位）" % APPROACH_DISTANCE
        ),
        "time_range_note": "报告里的 time_range 只原样记录，不参与运动学；时间轴由 --duration 决定",
        "report_encoding": encoding,
        "report_fields_missing": missing,
        "skipped": skipped,
        "schematic": SCHEMATIC,
    }
    return Scene(
        sample_id=sample_id,
        hazards=hazards,
        persons=persons,
        safety_boundary=boundary,
        input_path=input_path,
        source_report=source,
        meta=meta,
    )


def load_scene_from_report(report_path: Any) -> Scene:
    """读一份 ``*_report.json`` 并构造推演场景。

    只依赖字段：
        sample_id / input_path / findings[{risk_type, severity, location,
        confidence, time_range, status}]

    缺失字段会被补默认值并记录在 ``Scene.meta["report_fields_missing"]``；
    完全没有 findings 时抛 ``TwinReportError``（CLI 会回退到内置场景）。
    """
    path = Path(report_path)
    if not path.is_file():
        raise TwinReportError("找不到报告文件：%s" % path)
    text, encoding = _read_text(path)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TwinReportError("报告不是合法 JSON：%s（%s）" % (path, exc)) from exc
    return _build_scene(data, source=str(path), encoding=encoding)


#: 内置兜底场景的「伪报告」，字段与真实报告一致，走同一条构造路径
DEMO_REPORT: Dict[str, Any] = {
    "sample_id": "demo_lab",
    "input_path": "data/dev/demo_lab.jpg",
    "scenario": "chemistry_lab",
    "mode": "mock",
    "findings": [
        {
            "risk_type": "chemical_spill",
            "severity": "high",
            "location": "地面/通道",
            "confidence": 0.55,
            "time_range": "第 1~3 秒",
            "status": "confirmed",
        }
    ],
}


def demo_scene() -> Scene:
    """报告缺字段 / 文件不存在时用的内置示意场景。

    只放一个危险源，是为了让对照表读起来是一条完整的故事：
    一个人沿通道走向地上的洒漏区，不干预会撞进去，三种干预分别改变结局。
    """
    return _build_scene(dict(DEMO_REPORT), source="<内置 demo 场景>", encoding="内置")


# ------------------------------------------------------------------ 运动学


def _normalize_intervention(intervention: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """校验并规范化干预参数。未知类型直接报错，不静默忽略。"""
    if intervention is None:
        return None
    if not isinstance(intervention, dict):
        raise ValueError("intervention 必须是 dict 或 None，收到 %r" % (intervention,))
    kind = str(intervention.get("type") or "").strip()
    if kind == "slow_down":
        factor = _safe_float(intervention.get("factor"), 0.5)
        if not 0.05 <= factor <= 1.0:
            raise ValueError("slow_down.factor 必须在 (0, 1] 之间，收到 %r" % factor)
        return {"type": "slow_down", "factor": factor}
    if kind == "detour":
        offset = _safe_float(intervention.get("offset"), 0.6)
        if abs(offset) < 1e-9:
            raise ValueError("detour.offset 不能为 0")
        return {"type": "detour", "offset": offset}
    if kind == "barrier":
        x = _safe_float(intervention.get("x"), None)  # type: ignore[arg-type]
        y = _safe_float(intervention.get("y"), None)  # type: ignore[arg-type]
        if x is None or y is None:
            raise ValueError("barrier 需要 x / y 坐标")
        radius = _safe_float(intervention.get("radius"), BARRIER_RADIUS)
        if radius <= 0:
            raise ValueError("barrier.radius 必须为正数")
        return {"type": "barrier", "x": x, "y": y, "radius": radius}
    raise ValueError("未知的干预类型 %r（支持 slow_down / detour / barrier）" % (kind,))


def _apply_detour(start: Tuple[float, float], dest: Tuple[float, float],
                  offset: float) -> Tuple[Tuple[float, float], Tuple[float, float], float]:
    """把路径整体向垂直方向平移 offset 米（绕开危险源）。

    超出场地时按 0.5 倍逐步缩减，保证人始终在场地内 —— 缩减后的实际偏移
    会由调用方记录，不让「绕行 1.3 m」的名义值骗人。
    """
    dx, dy = dest[0] - start[0], dest[1] - start[1]
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return start, dest, 0.0
    px, py = -dy / length, dx / length
    applied = offset
    for _ in range(8):
        s = (start[0] + px * applied, start[1] + py * applied)
        d = (dest[0] + px * applied, dest[1] + py * applied)
        if 0.4 <= s[0] <= FIELD_WIDTH - 0.4 and 0.4 <= s[1] <= FIELD_HEIGHT - 0.4 and \
                0.4 <= d[0] <= FIELD_WIDTH - 0.4 and 0.4 <= d[1] <= FIELD_HEIGHT - 0.4:
            return s, d, applied
        applied *= 0.5
    return start, dest, 0.0


def _segment_circle_hit(p0: Tuple[float, float], u: Tuple[float, float],
                        center: Tuple[float, float], radius: float) -> Optional[float]:
    """从 p0 沿单位向量 u 前进，首次到达「距 center 为 radius」处的距离。

    无交点返回 None；起点已在圆内返回 0.0（视为立刻被挡住）。
    """
    ox, oy = p0[0] - center[0], p0[1] - center[1]
    c = ox * ox + oy * oy - radius * radius
    if c <= 0:
        return 0.0
    b = ox * u[0] + oy * u[1]
    disc = b * b - c
    if disc < 0:
        return None
    sq = math.sqrt(disc)
    for s in (-b - sq, -b + sq):
        if s > 1e-9:
            return s
    return None


def _init_state(person: Person, intervention: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """按干预参数初始化一个人的运动状态。"""
    start = (person.x, person.y)
    dest = (person.dest_x, person.dest_y)
    speed = person.speed
    applied_detour = 0.0
    if intervention:
        if intervention["type"] == "slow_down":
            speed = max(0.05, speed * float(intervention["factor"]))
        elif intervention["type"] == "detour":
            start, dest, applied_detour = _apply_detour(start, dest, float(intervention["offset"]))
    return {
        "person_id": person.person_id,
        "pos": start,
        "dest": dest,
        "speed": speed,
        "v": speed,
        "react_left": None,   # None = 还没发现危险
        "braking": False,
        "phase": "walk",
        "applied_detour": applied_detour,
    }


def _advance(state: Dict[str, Any], hazards: List[Hazard], dt: float,
             barrier: Optional[Tuple[float, float, float]]) -> None:
    """推进一个人一步：感知 → 反应 → 制动 → 被隔离栏挡住。"""
    if state["phase"] in ("stopped", "blocked"):
        return
    px, py = state["pos"]
    dx, dy = state["dest"][0] - px, state["dest"][1] - py
    remaining = math.hypot(dx, dy)
    if remaining <= 1e-6:
        state["phase"] = "stopped"
        state["v"] = 0.0
        return
    ux, uy = dx / remaining, dy / remaining

    # 感知：只有在前方、且在视距内的危险源才会被发现
    if state["react_left"] is None:
        for hz in hazards:
            vx, vy = hz.x - px, hz.y - py
            if vx * ux + vy * uy <= 0:
                continue
            if math.hypot(vx, vy) <= SIGHT_DISTANCE:
                state["react_left"] = REACTION_TIME
                break

    if state["react_left"] is not None:
        if state["react_left"] > 0:
            # 反应期：保持原速；倒计时归零的那一步就开始制动（不再多走一步）
            state["react_left"] = max(0.0, state["react_left"] - dt)
        if state["react_left"] <= 0:
            state["braking"] = True

    if state["braking"]:
        state["v"] = max(0.0, state["v"] - BRAKE_DECEL * dt)
    else:
        state["v"] = min(state["speed"], remaining / dt)

    step_len = state["v"] * dt

    # 隔离栏：沿当前方向第一次碰到栏杆就停在那里
    if barrier is not None:
        hit = _segment_circle_hit(state["pos"], (ux, uy), (barrier[0], barrier[1]),
                                  barrier[2] + PERSON_RADIUS)
        if hit is not None and hit < step_len:
            state["pos"] = (px + ux * max(0.0, hit), py + uy * max(0.0, hit))
            state["v"] = 0.0
            state["phase"] = "blocked"
            return

    nx, ny = px + ux * step_len, py + uy * step_len
    state["pos"] = (_clamp(nx, 0.0, FIELD_WIDTH), _clamp(ny, 0.0, FIELD_HEIGHT))
    if step_len <= 1e-9 and state["braking"]:
        state["phase"] = "stopped"


def simulate(scene: Scene, duration_s: float = 8.0, dt: float = 0.1,
             intervention: Optional[Dict[str, Any]] = None) -> SimResult:
    """2D 恒定速度运动学推演（**不是**物理引擎）。

    规则（全部显式、可审计）：
    1. 人沿直线走向目标工位，速度恒定；
    2. 危险源进入视距（``SIGHT_DISTANCE``）且在前方 → 记下反应倒计时；
    3. 反应时间（``REACTION_TIME``）内保持原速，之后以 ``BRAKE_DECEL`` 匀减速；
    4. 隔离栏（``barrier``）沿当前方向把路径截断，人停在栏杆前；
    5. 每步检查「人员中心到危险源中心」的距离，≤ 危险半径 + 人体半径 即视为
       进入危险距离，记录**首次**进入时刻。

    :param scene: 由 ``load_scene_from_report`` / ``demo_scene`` 得到的场景
    :param duration_s: 推演时长（秒）
    :param dt: 步长（秒）
    :param intervention: None / slow_down / detour / barrier
    :return: ``SimResult``，含每步位置、最小距离、首次触发时刻
    """
    if duration_s <= 0:
        raise ValueError("duration_s 必须为正数")
    if dt <= 0:
        raise ValueError("dt 必须为正数")
    if dt > duration_s:
        raise ValueError("dt 不能大于 duration_s")
    applied = _normalize_intervention(intervention)

    barrier = None
    if applied and applied["type"] == "barrier":
        barrier = (applied["x"], applied["y"], applied["radius"])

    states = [_init_state(p, applied) for p in scene.persons]
    n_steps = max(1, int(math.ceil(duration_s / dt - 1e-9)))
    steps: List[SimStep] = []
    first_entry: Dict[str, Optional[float]] = {}
    pair_min: Dict[str, float] = {}
    for p in scene.persons:
        for h in scene.hazards:
            first_entry["%s|%s" % (p.person_id, h.hazard_id)] = None
            pair_min["%s|%s" % (p.person_id, h.hazard_id)] = float("inf")

    safety_exit: Optional[float] = None
    for k in range(n_steps + 1):
        if k > 0:
            # Last step may be shorter so the simulation ends exactly at
            # duration_s (never rounds past or short of it).
            step_dt = dt if k < n_steps else duration_s - (n_steps - 1) * dt
            for st in states:
                _advance(st, scene.hazards, step_dt, barrier)
        t = round(k * dt, 6) if k < n_steps else round(duration_s, 6)
        positions = {st["person_id"]: st["pos"] for st in states}
        distances: Dict[str, float] = {}
        in_danger = False
        for p in scene.persons:
            px, py = positions[p.person_id]
            for h in scene.hazards:
                key = "%s|%s" % (p.person_id, h.hazard_id)
                d = math.hypot(px - h.x, py - h.y)
                distances[key] = d
                pair_min[key] = min(pair_min[key], d)
                if d <= h.threshold:
                    in_danger = True
                    if first_entry[key] is None:
                        first_entry[key] = t
        if safety_exit is None:
            for p in scene.persons:
                px, py = positions[p.person_id]
                if not scene.safety_boundary.contains(px, py):
                    safety_exit = t
                    break
        steps.append(SimStep(
            t=t,
            positions=dict(positions),
            distances=distances,
            min_distance=min(distances.values()) if distances else float("inf"),
            in_danger=in_danger,
        ))

    trigger_times = [v for v in first_entry.values() if v is not None]
    triggered_at = min(trigger_times) if trigger_times else None
    min_step = min(steps, key=lambda s: s.min_distance)
    hits = []
    for h in scene.hazards:
        for p in scene.persons:
            key = "%s|%s" % (p.person_id, h.hazard_id)
            hits.append({
                "person": p.person_id,
                "hazard": h.hazard_id,
                "hazard_kind": h.kind,
                "threshold_m": round(h.threshold, 3),
                "first_entry_s": first_entry[key],
                "min_distance_m": round(pair_min[key], 3) if pair_min[key] != float("inf") else None,
            })

    params = {
        "sight_distance_m": SIGHT_DISTANCE,
        "reaction_time_s": REACTION_TIME,
        "brake_decel_mps2": BRAKE_DECEL,
        "person_radius_m": PERSON_RADIUS,
        "barrier_radius_m": BARRIER_RADIUS,
        "detour_applied_m": [st["applied_detour"] for st in states],
        "speeds_used_mps": [round(st["speed"], 3) for st in states],
        "model": PHYSICS_MODEL,
        "physics_engine": "none（自写欧拉积分，无碰撞/流体/化学求解器）",
    }
    if applied is None:
        label, label_en = "不干预", "baseline"
    else:
        label, label_en = _intervention_label(applied)
        if applied["type"] == "detour":
            requested = abs(float(applied["offset"]))
            actuals = [float(v) for v in params["detour_applied_m"]]
            if any(abs(abs(v) - requested) > 1e-9 for v in actuals):
                actual_text = ", ".join("%.2f" % v for v in sorted(set(actuals)))
                label = "绕行（实际偏移 %s m）" % actual_text
                label_en = "detour (applied %s m)" % actual_text
    return SimResult(
        duration_s=duration_s,
        dt=dt,
        steps=steps,
        triggered=triggered_at is not None,
        triggered_at_s=triggered_at,
        min_distance=min_step.min_distance,
        min_distance_at_s=min_step.t,
        hits=hits,
        label=label,
        label_en=label_en,
        intervention=applied,
        params=params,
        safety_exit_at_s=safety_exit,
    )


def _intervention_label(applied: Dict[str, Any]) -> Tuple[str, str]:
    """干预的中文名与英文名（没有中文字体时用英文，保证图能画出来）。"""
    if applied["type"] == "slow_down":
        return ("减速（×%.2f）" % applied["factor"],
                "slow down (x%.2f)" % applied["factor"])
    if applied["type"] == "detour":
        return ("绕行（偏移 %.2f m）" % applied["offset"],
                "detour (%.2f m)" % applied["offset"])
    return ("隔离栏（x=%.2f, y=%.2f）" % (applied["x"], applied["y"]),
            "barrier (%.2f, %.2f)" % (applied["x"], applied["y"]))


def _suggest_barrier(scene: Scene) -> Dict[str, Any]:
    """给对照表挑一个「隔离栏」位置：挡在最危险那条路径的中点。

    为什么是中点：人员从 3 m 外走过来，栏杆放在一半路程处时，人会在离危险源
    约 1.5 m 的地方被挡住，正好落在视距（1.8 m）以内、危险距离以外 ——
    既能显示「栏杆起作用」，又不会因为放得太远而看不出效果。

    每条路径先按人员自己的目标点配对危险源（取离目标最近的；同一目标有多个
    危险源时取半径最大的），再在这些配对里选最危险的一条。不能先取全局半径
    最大的危险源，再把某个人的位置和它拼成中点——那可能不在任何人的路径上。
    """
    best = None
    best_danger = -1.0
    for p in scene.persons:
        if not scene.hazards:
            break
        h = min(
            scene.hazards,
            key=lambda hz: (math.hypot(hz.x - p.dest_x, hz.y - p.dest_y), -hz.danger_radius),
        )
        if h.danger_radius > best_danger:
            best_danger = h.danger_radius
            best = (p, h)
    if best is None:
        return dict(INTERVENTIONS[2])
    p, h = best
    x = p.x + (h.x - p.x) * 0.5
    y = p.y + (h.y - p.y) * 0.5
    return {"name": "隔离栏（阻挡路径）", "type": "barrier",
            "x": round(x, 3), "y": round(y, 3), "radius": BARRIER_RADIUS}


def _intervention_specs(scene: Scene) -> List[Dict[str, Any]]:
    """把 INTERVENTIONS 里的相对参数补成绝对参数（barrier 需要场景坐标）。"""
    specs = []
    for item in INTERVENTIONS:
        if item["type"] == "barrier":
            specs.append(_suggest_barrier(scene))
        else:
            specs.append(dict(item))
    return specs


def simulate_all(scene: Scene, duration_s: float = 8.0, dt: float = 0.1) -> Dict[str, SimResult]:
    """跑「不干预 + 三种干预」四组推演，按名称返回。"""
    results: Dict[str, SimResult] = {"不干预": simulate(scene, duration_s, dt, None)}
    for spec in _intervention_specs(scene):
        payload = {"type": spec["type"]}
        for key in ("factor", "offset", "x", "y", "radius"):
            if key in spec and spec[key] is not None:
                payload[key] = spec[key]
        results[spec["name"]] = simulate(scene, duration_s, dt, payload)
    return results


def _rows_from_results(results: Dict[str, SimResult]) -> List[Dict[str, Any]]:
    base = results["不干预"]
    rows = []
    for name, res in results.items():
        delay = None
        applied_detour_m = None
        detour_requested_m = None
        # 「窗口内没触发」不等于「避免了触发」。这里先只如实记录窗口内结果；
        # counterfactual() 会对未触发的干预延长推演，确认是延迟还是真的不会触发。
        avoided = False
        if base.triggered and res.triggered and res.triggered_at_s is not None \
                and base.triggered_at_s is not None:
            delay = round(res.triggered_at_s - base.triggered_at_s, 2)
        if res is base:
            delay = None
            verdict = "基准（未施加干预）"
        elif not base.triggered:
            verdict = "不干预本身就没触发，对照无意义"
        elif not res.triggered:
            verdict = "在 %.1f s 推演窗口内未触发（是否避免待确认）" % res.duration_s
        elif delay is not None and delay > 0:
            verdict = "推迟 %.2f s 触发" % delay
        elif delay is not None and delay == 0:
            verdict = "触发时刻不变"
        else:
            verdict = "未能推迟"
        if res.intervention and res.intervention.get("type") == "detour":
            detour_requested_m = abs(float(res.intervention["offset"]))
            applied_detour_m = [float(v) for v in res.params.get("detour_applied_m", [])]
            if any(abs(abs(v) - detour_requested_m) > 1e-9 for v in applied_detour_m):
                actual_text = ", ".join("%.2f" % v for v in sorted(set(applied_detour_m)))
                verdict += "；场地边界把实际绕行偏移缩为 %s m（请求 %.2f m）" % (
                    actual_text, detour_requested_m,
                )
        rows.append({
            "name": name,
            "intervention": res.intervention,
            "triggered": res.triggered,
            "triggered_at_s": res.triggered_at_s,
            "delay_s": delay,
            "avoided": bool(avoided),
            "delayed_trigger_at_s": None,
            "avoidance_horizon_s": round(res.duration_s, 6),
            "applied_detour_m": applied_detour_m,
            "detour_requested_m": detour_requested_m,
            "min_distance_m": round(res.min_distance, 3),
            "min_distance_at_s": round(res.min_distance_at_s, 3),
            "verdict": verdict,
        })
    return rows


def _avoidance_horizon(scene: Scene, duration_s: float, dt: float,
                       intervention: Optional[Dict[str, Any]]) -> float:
    """延长到足够覆盖每种干预下人员走完/停下的时间，用于确认「未触发」。"""
    applied = _normalize_intervention(intervention)
    horizon = duration_s
    for person in scene.persons:
        state = _init_state(person, applied)
        distance = math.hypot(
            state["dest"][0] - state["pos"][0],
            state["dest"][1] - state["pos"][1],
        )
        speed = float(state["speed"])
        if speed <= 0.0:
            continue
        enough = distance / speed + REACTION_TIME + speed / BRAKE_DECEL + 2.0 * dt
        horizon = max(horizon, enough)
    # 向上取整到 dt 的整数倍，保证 simulate 的 round(...) 不会截短这一步数。
    steps = max(1, int(math.ceil(horizon / dt - 1e-9)))
    return max(duration_s, steps * dt)


def _confirm_avoidance(scene: Scene, rows: List[Dict[str, Any]], base: Dict[str, Any],
                       duration_s: float, dt: float) -> None:
    """对窗口内未触发的行延长推演，只有延长后仍未触发才标 avoided。"""
    if not base["triggered"]:
        return
    for row in rows:
        if row["triggered"]:
            continue
        horizon = _avoidance_horizon(scene, duration_s, dt, row["intervention"])
        row["avoidance_horizon_s"] = round(horizon, 6)
        extended = simulate(scene, duration_s=horizon, dt=dt, intervention=row["intervention"])
        if extended.triggered and extended.triggered_at_s is not None:
            row["avoided"] = False
            row["delayed_trigger_at_s"] = extended.triggered_at_s
            row["delay_s"] = round(extended.triggered_at_s - base["triggered_at_s"], 2)
            row["verdict"] = (
                "在 %.1f s 推演窗口内未触发；延长推演后在 %.2f s 触发（推迟 %.2f s）"
                % (duration_s, extended.triggered_at_s, row["delay_s"])
            )
        else:
            row["avoided"] = True
            row["verdict"] = "避免了触发（延长推演至 %.1f s 确认）" % horizon


def counterfactual(scene: Scene, duration_s: float = 8.0, dt: float = 0.1) -> Dict[str, Any]:
    """跑「不干预」与三种干预，返回可 JSON 序列化的对照表。

    对照表每行给出：是否触发、触发时刻、相对不干预推迟了多少秒、最小距离、
    以及一句结论（确认避免 / 推迟 N 秒 / 窗口内未触发）。
    """
    results = simulate_all(scene, duration_s, dt)
    rows = _rows_from_results(results)
    base = rows[0]
    _confirm_avoidance(scene, rows, base, duration_s, dt)
    parts = []
    if base["triggered"]:
        parts.append("不干预在 %.1f s 触发（距危险源最近 %.2f m）"
                     % (base["triggered_at_s"], base["min_distance_m"]))
    else:
        parts.append("不干预未触发（最近 %.2f m）" % base["min_distance_m"])
    for row in rows[1:]:
        parts.append("%s：%s" % (row["name"], row["verdict"]))
    return {
        "rows": rows,
        "summary": "；".join(parts),
        "duration_s": duration_s,
        "dt": dt,
        "interventions": _intervention_specs(scene),
        "schematic": SCHEMATIC,
        "physics": PHYSICS_MODEL,
    }


# ------------------------------------------------------------------ 渲染


#: 优先尝试的中文字体（Windows 自带；找不到就退回英文标注，绝不因为缺字体崩掉）
FONT_CANDIDATES = (
    "msyhbd.ttc", "msyh.ttc", "simhei.ttf", "deng.ttf", "simsun.ttc",
    "NotoSansCJK-Regular.ttc", "PingFang.ttc",
)

_FONT_CACHE: Dict[Tuple[int, bool], Tuple[Any, bool]] = {}


def _font(size: int, bold: bool = False) -> Tuple[Any, bool]:
    """加载字体，返回 (font, 是否支持中文)。

    支持中文时画面用中文标注；不支持时自动换成英文短标注，
    保证在没有中文字体的机器上也能出图（只是标注变英文）。
    """
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    from PIL import ImageFont

    names = ("msyhbd.ttc",) + FONT_CANDIDATES if bold else FONT_CANDIDATES
    font_dir = os.environ.get("TWIN_FONT_DIR") or os.path.join(
        os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    candidates = []
    custom = os.environ.get("TWIN_FONT")
    if custom:
        candidates.append(custom)
    candidates += [os.path.join(font_dir, n) for n in names]
    for path in candidates:
        if not path or not os.path.isfile(path):
            continue
        try:
            font = ImageFont.truetype(path, size)
            font.getmask("示意")
        except Exception:  # noqa: BLE001 - 字体加载失败就继续找下一个
            continue
        result = (font, True)
        _FONT_CACHE[key] = result
        return result
    try:
        fallback = ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        fallback = ImageFont.load_default()
    result = (fallback, False)
    _FONT_CACHE[key] = result
    return result


def _txt(cn: str, en: str, cjk: bool) -> str:
    """有中文字体就用中文，没有就用英文（同一条信息，不丢内容）。"""
    return cn if cjk else en


#: 场地内的固定设施（示意）：(x, y, w, h, 中文名, 英文名)
FIXTURES: Tuple[Tuple[float, float, float, float, str, str], ...] = (
    (0.9, 3.0, 8.2, 1.3, "实验台", "bench"),
    (0.35, 0.45, 1.5, 1.3, "水槽", "sink"),
    (7.7, 0.45, 1.7, 1.3, "试剂柜", "cabinet"),
)


def _dashed_line(draw: Any, points: Sequence[Tuple[float, float]], fill: Any,
                 dash: float = 7.0, gap: float = 5.0, width: int = 2) -> None:
    """画虚线折线（PIL 没有虚线，按累计长度在 dash/gap 之间切换）。"""
    if len(points) < 2:
        return
    on = True
    remain = dash
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg <= 1e-9:
            continue
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
        pos = 0.0
        while pos < seg - 1e-9:
            step = min(remain, seg - pos)
            if on and step > 1e-9:
                draw.line([(x0 + ux * pos, y0 + uy * pos),
                           (x0 + ux * (pos + step), y0 + uy * (pos + step))],
                          fill=fill, width=width)
            pos += step
            remain -= step
            if remain <= 1e-9:
                on = not on
                remain = dash if on else gap


def _draw_frame(frame: FrameState, size: Tuple[int, int], compact: bool = False) -> Any:
    """把一帧画成 PIL 图像（俯视图）。"""
    from PIL import Image, ImageDraw

    scene = frame.scene
    if scene is None:
        raise ValueError("FrameState 缺少 scene，无法渲染")
    w, h = size
    img = Image.new("RGB", (w, h), (247, 248, 250))
    draw = ImageDraw.Draw(img)
    f_banner, cjk = _font(max(14, int(h * 0.038)) if not compact else max(11, int(h * 0.040)),
                          bold=True)
    f_small, _ = _font(max(9, int(h * 0.021)), bold=False)
    f_tiny, _ = _font(max(8, int(h * 0.018)), bold=False)
    f_big, _ = _font(max(15, int(h * 0.043)) if not compact else max(12, int(h * 0.045)),
                     bold=True)

    top = int(h * 0.105) if not compact else int(h * 0.115)
    bottom = int(h * 0.095) if not compact else int(h * 0.085)
    margin = int(w * 0.02)
    # ---- 顶部横幅：最大的一行字就是「这是示意图」
    draw.rectangle([0, 0, w, top], fill=(26, 28, 33))
    banner = _txt("示意性推演 · 非真实拍摄 · 非物理仿真",
                  "SCHEMATIC SIMULATION - NOT REAL FOOTAGE - NOT A PHYSICS MODEL", cjk)
    tb = draw.textbbox((0, 0), banner, font=f_banner)
    draw.text(((w - (tb[2] - tb[0])) / 2, max(2, (top - (tb[3] - tb[1])) / 2 - 2)),
              banner, font=f_banner, fill=(255, 214, 102))

    # ---- 场地坐标变换：米 → 像素（y 轴翻转）
    fx0, fy0 = margin, top + int(h * 0.015)
    fx1, fy1 = w - margin, h - bottom
    scale = min((fx1 - fx0) / scene.field_width, (fy1 - fy0) / scene.field_height)
    ox = fx0 + ((fx1 - fx0) - scene.field_width * scale) / 2
    oy = fy0 + ((fy1 - fy0) - scene.field_height * scale) / 2

    def P(x: float, y: float) -> Tuple[float, float]:
        return (ox + x * scale, oy + (scene.field_height - y) * scale)

    draw.rectangle([P(0, 0)[0] - 2, P(0, scene.field_height)[1] - 2,
                    P(scene.field_width, 0)[0] + 2, P(scene.field_width, 0)[1] + 2],
                   fill=(238, 240, 243), outline=(120, 126, 134), width=2)

    # ---- 固定设施 + 格位标记
    for (fx, fy, fw, fh, cn, en) in FIXTURES:
        p0, p1 = P(fx, fy + fh), P(fx + fw, fy)
        draw.rectangle([p0, p1], fill=(222, 226, 232), outline=(150, 156, 164), width=1)
        draw.text((p0[0] + 4, p0[1] + 3), _txt(cn, en, cjk), font=f_tiny, fill=(90, 96, 104))
    for name, slot in SLOTS.items():
        cx, cy = P(*slot["xy"])
        draw.line([(cx - 3, cy), (cx + 3, cy)], fill=(166, 170, 178), width=1)
        draw.line([(cx, cy - 3), (cx, cy + 3)], fill=(166, 170, 178), width=1)
        if not compact:
            draw.text((cx + 4, cy + 1), _txt(slot["label"], name, cjk),
                      font=f_tiny, fill=(150, 155, 162))

    # ---- 安全区边界（虚线）
    pts = [P(px, py) for px, py in scene.safety_boundary.points]
    _dashed_line(draw, pts + [pts[0]], fill=(46, 139, 87), dash=9, gap=6, width=2)
    draw.text((pts[0][0] + 6, pts[0][1] + 3),
              _txt(scene.safety_boundary.label, "safety boundary (schematic)", cjk),
              font=f_tiny, fill=(46, 139, 87))

    # ---- 危险区（半透明圆，叠一层 RGBA）
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for hz in scene.hazards:
        color = HAZARD_COLORS.get(hz.kind, (192, 57, 43))
        c = P(hz.x, hz.y)
        r = hz.danger_radius * scale
        od.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r],
                   fill=color + (72,), outline=color + (215,), width=2)
        # 危险半径的虚线外框，表示「判定阈值」（含人体半径）
        rt = hz.threshold * scale
        od.ellipse([c[0] - rt, c[1] - rt, c[0] + rt, c[1] + rt],
                   outline=color + (120,), width=1)
        od.text((c[0] - r, c[1] - r - 13),
                _txt(hz.kind, HAZARD_KIND_EN.get(hz.kind, "hazard"), cjk),
                font=f_small, fill=color + (235,))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # ---- 隔离栏（如果这个情景有）
    iv = frame.intervention or {}
    if iv.get("type") == "barrier":
        bx, by = P(iv["x"], iv["y"])
        rb = float(iv.get("radius", BARRIER_RADIUS)) * scale
        draw.rectangle([bx - rb, by - rb, bx + rb, by + rb], fill=(70, 76, 86),
                       outline=(35, 38, 44), width=2)
        for k in range(-2, 3):
            draw.line([(bx - rb, by + k * rb / 2.2), (bx + rb, by - k * rb / 2.2)],
                      fill=(200, 205, 212), width=1)
        draw.text((bx - rb, by + rb + 2), _txt("隔离栏", "barrier", cjk),
                  font=f_tiny, fill=(35, 38, 44))

    # ---- 轨迹虚线 + 人员
    person_r = max(4.0, 0.24 * scale)
    for person in scene.persons:
        trail = frame.trails.get(person.person_id) or []
        if len(trail) > 1:
            _dashed_line(draw, [P(x, y) for x, y in trail], fill=(99, 110, 125),
                         dash=6, gap=4, width=1)
        pos = frame.positions.get(person.person_id)
        if pos is None:
            continue
        cx, cy = P(*pos)
        name = person.person_id
        near = any(math.hypot(pos[0] - hz.x, pos[1] - hz.y) <= hz.threshold
                   for hz in scene.hazards)
        fill = (192, 57, 43) if near else (41, 128, 185)
        draw.ellipse([cx - person_r, cy - person_r, cx + person_r, cy + person_r],
                     fill=fill, outline=(255, 255, 255), width=2)
        ang = math.radians(person.heading_deg)
        draw.line([(cx, cy), (cx + math.cos(ang) * person_r * 2.1,
                              cy - math.sin(ang) * person_r * 2.1)], fill=fill, width=2)
        draw.text((cx + person_r + 2, cy - person_r - 3), name, font=f_tiny, fill=(60, 66, 74))

    # ---- 底部信息条：时间戳 + 最小距离 + 状态
    bar_top = h - bottom
    draw.rectangle([0, bar_top, w, h], fill=(26, 28, 33))
    t_text = "t = %.1f s / %.1f s" % (frame.t, frame.duration_s)
    draw.text((margin, bar_top + int(h * 0.016)), t_text, font=f_big, fill=(255, 255, 255))
    if frame.in_danger:
        status = _txt("在危险距离内", "INSIDE danger radius", cjk)
        color = (231, 76, 60)
    elif frame.triggered_at_s is not None and frame.t >= frame.triggered_at_s - 1e-9:
        status = _txt("曾进入，已离开", "was inside, now clear", cjk)
        color = (230, 126, 34)
    else:
        status = _txt("未进入危险距离", "outside danger radius", cjk)
        color = (46, 204, 113)
    tb = draw.textbbox((0, 0), status, font=f_big)
    draw.text((w - margin - (tb[2] - tb[0]), bar_top + int(h * 0.016)), status,
              font=f_big, fill=color)
    if not compact:
        info = _txt("最近危险源 %.2f m" % frame.min_distance,
                    "nearest hazard %.2f m" % frame.min_distance, cjk)
        draw.text((margin, bar_top + int(h * 0.058)), info, font=f_small,
                  fill=(200, 205, 212))
        disc = _txt("俯视运动学沙盘：恒速直线 + 反应延迟 + 匀减速制动；坐标为人工格位示意值",
                    "top-view kinematic board: constant speed + reaction delay + braking", cjk)
        draw.text((w - margin - int(w * 0.60), bar_top + int(h * 0.060)), disc,
                  font=f_tiny, fill=(150, 156, 164))
    return img


def build_frames(scene: Scene, result: SimResult, label: Optional[str] = None) -> List[FrameState]:
    """把一次推演结果转成可渲染的帧序列（带轨迹历史）。"""
    frames: List[FrameState] = []
    trails: Dict[str, List[Tuple[float, float]]] = {p.person_id: [] for p in scene.persons}
    for step in result.steps:
        for pid, pos in step.positions.items():
            trails.setdefault(pid, []).append(pos)
        frames.append(FrameState(
            t=step.t,
            positions=dict(step.positions),
            trails={pid: list(v) for pid, v in trails.items()},
            min_distance=step.min_distance,
            in_danger=step.in_danger,
            label=label or result.label,
            label_en=result.label_en,
            duration_s=result.duration_s,
            scene=scene,
            triggered_at_s=result.triggered_at_s,
            intervention=result.intervention,
        ))
    return frames


def _save_gif(images: List[Any], path: Path, fps: float) -> None:
    ms = max(20, int(round(1000.0 / fps)))
    images[0].save(
        str(path), save_all=True, append_images=images[1:],
        duration=ms, loop=0, disposal=2, optimize=False,
    )


def _save_mp4(images: List[Any], path: Path, fps: float) -> bool:
    """用 cv2 写 MP4。失败返回 False，由调用方回退到 GIF。"""
    try:
        import cv2
        import numpy as np
    except Exception:  # noqa: BLE001 - 没装 cv2 就用 GIF
        return False
    try:
        w, h = images[0].size
        fourcc_fn = getattr(cv2, "VideoWriter_fourcc", None)
        if fourcc_fn is None:  # OpenCV 5 起改成了类方法
            fourcc = cv2.VideoWriter.fourcc(*"mp4v")
        else:
            fourcc = fourcc_fn(*"mp4v")
        writer = cv2.VideoWriter(str(path), fourcc, float(fps), (w, h))
        if not writer.isOpened():
            return False
        for im in images:
            writer.write(np.array(im.convert("RGB"))[:, :, ::-1])
        writer.release()
        return path.exists() and path.stat().st_size > 0
    except Exception:  # noqa: BLE001
        return False


def _draw_contact_sheet(outcome_frames: List[FrameState], path: Path) -> None:
    """4 宫格：不干预 + 三种干预的结局帧，一眼看到四种结局的差别。"""
    from PIL import Image, ImageDraw

    cell_w, cell_h = 470, 300
    head = 46
    gap, margin = 12, 16
    cols, rows = 2, 2
    sheet = Image.new("RGB", (margin * 2 + cell_w * cols + gap,
                              margin * 2 + (head + cell_h) * rows + gap),
                      (250, 250, 252))
    draw = ImageDraw.Draw(sheet)
    f_head, cjk = _font(16, bold=True)
    f_note, _ = _font(11)
    title = _txt("四种结局对照（结局帧）· 示意性推演，非真实拍摄",
                 "outcome frames - schematic, not real footage", cjk)
    draw.text((margin, 6), title, font=f_head, fill=(26, 28, 33))
    top0 = 26
    for i, frame in enumerate(outcome_frames[:4]):
        r, c = divmod(i, cols)
        x0 = margin + c * (cell_w + gap)
        y0 = top0 + r * (head + cell_h + gap)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + head], fill=(38, 42, 50))
        label = frame.label if cjk or not frame.label_en else frame.label_en
        if frame.triggered_at_s is not None:
            status = _txt("触发", "triggered", cjk)
            detail = _txt("触发于 %.1f s · 最近 %.2f m"
                          % (frame.triggered_at_s, frame.min_distance),
                          "triggered @ %.1f s / nearest %.2f m"
                          % (frame.triggered_at_s, frame.min_distance), cjk)
            color = (231, 76, 60)
        else:
            status = _txt("未触发", "not triggered", cjk)
            detail = _txt("全程未进入危险距离 · 最近 %.2f m" % frame.min_distance,
                          "never inside / nearest %.2f m" % frame.min_distance, cjk)
            color = (46, 204, 113)
        draw.text((x0 + 8, y0 + 4), label, font=f_head, fill=(255, 255, 255))
        tb = draw.textbbox((0, 0), status, font=f_head)
        draw.text((x0 + cell_w - 8 - (tb[2] - tb[0]), y0 + 4), status, font=f_head, fill=color)
        draw.text((x0 + 8, y0 + 27), detail, font=f_note, fill=(178, 184, 192))
        cell = _draw_frame(frame, (cell_w, cell_h), compact=True)
        sheet.paste(cell, (x0, y0 + head))
        draw.rectangle([x0, y0 + head, x0 + cell_w - 1, y0 + head + cell_h - 1],
                       outline=(200, 204, 212))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(path), "PNG")


def render_animation(frames: Sequence[FrameState], out_path: Any, fps: float = 10.0,
                     outcome_frames: Optional[Sequence[FrameState]] = None,
                     contact_sheet_path: Any = None) -> Dict[str, Any]:
    """把帧序列渲染成 GIF（默认）或 MP4，并另存一张 ``contact_sheet.png``。

    :param frames: ``build_frames`` 产出的帧序列（单条时间线）
    :param out_path: 输出路径；后缀 ``.mp4`` 时尝试用 cv2 写 MP4，失败自动回退 GIF
    :param fps: 帧率（与 ``simulate`` 的 dt 应满足 fps ≈ 1/dt）
    :param outcome_frames: 4 个结局帧（不干预 + 3 种干预）；不给时从 frames 里抽 4 帧
    :param contact_sheet_path: 默认与动画同目录的 ``contact_sheet.png``
    :return: ``{"animation": 路径, "contact_sheet": 路径, "format": "gif"/"mp4", "frames": n}``
    """
    if not frames:
        raise ValueError("frames 为空，无法渲染")
    if fps <= 0:
        raise ValueError("fps 必须为正数")
    scene = frames[0].scene
    if scene is None:
        raise ValueError("第一帧缺少 scene，无法渲染")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    images = [_draw_frame(f, (960, 600)) for f in frames]
    fmt = "gif"
    anim_path = out
    if out.suffix.lower() == ".mp4":
        if _save_mp4(images, out, fps):
            fmt = "mp4"
        else:
            anim_path = out.with_suffix(".gif")
            _save_gif(images, anim_path, fps)
            print("  ! cv2 写 MP4 失败，已回退 GIF：%s" % anim_path)
    else:
        anim_path = out if out.suffix.lower() == ".gif" else out.with_suffix(".gif")
        _save_gif(images, anim_path, fps)

    if outcome_frames is None:
        idxs = sorted({0, len(frames) // 3, (2 * len(frames)) // 3, len(frames) - 1})
        picks = [frames[i] for i in idxs][:4]
        while len(picks) < 4:
            picks.append(frames[-1])
        outcome_frames = picks
    sheet_path = Path(contact_sheet_path) if contact_sheet_path is not None \
        else anim_path.parent / "contact_sheet.png"
    _draw_contact_sheet(list(outcome_frames), sheet_path)
    return {
        "animation": str(anim_path),
        "contact_sheet": str(sheet_path),
        "format": fmt,
        "frames": len(images),
    }


# ------------------------------------------------------------------ 文本表格


def _disp_width(text: str) -> int:
    """按终端显示宽度算，中文算 2 列，保证列对齐。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _pad(text: str, width: int, align: str = "left") -> str:
    space = max(0, width - _disp_width(text))
    if align == "right":
        return " " * space + text
    return text + " " * space


def format_table(rows: Sequence[Dict[str, Any]]) -> str:
    """把对照表排成等宽 ASCII 表（中文按 2 列宽补齐）。"""
    head = ("情景", "触发", "触发时刻(s)", "推迟(s)", "最小距离(m)", "结论")
    widths = [_disp_width(head[0]), 6, 12, 9, 12, 22]
    body = []
    for row in rows:
        delay = row.get("delay_s")
        cells = [
            str(row["name"]),
            "是" if row["triggered"] else "否",
            "-" if row["triggered_at_s"] is None else "%.1f" % row["triggered_at_s"],
            "-" if delay is None else "%.1f" % delay,
            "%.2f" % row["min_distance_m"],
            str(row["verdict"]),
        ]
        widths[0] = max(widths[0], _disp_width(cells[0]))
        widths[5] = max(widths[5], _disp_width(cells[5]))
        body.append(cells)
    lines = [
        "  ".join(_pad(head[i], widths[i], "left" if i in (0, 5) else "right")
                  for i in range(6)),
        "-" * (sum(widths) + 10),
    ]
    for cells in body:
        lines.append("  ".join([
            _pad(cells[0], widths[0]),
            _pad(cells[1], widths[1], "right"),
            _pad(cells[2], widths[2], "right"),
            _pad(cells[3], widths[3], "right"),
            _pad(cells[4], widths[4], "right"),
            "  " + _pad(cells[5], widths[5]),
        ]))
    return "\n".join(lines)


__all__ = [
    "DISCLAIMER",
    "SCHEMATIC",
    "PHYSICS_MODEL",
    "NOT_BLENDER",
    "FIELD_WIDTH",
    "FIELD_HEIGHT",
    "SIGHT_DISTANCE",
    "REACTION_TIME",
    "BRAKE_DECEL",
    "PERSON_RADIUS",
    "BARRIER_RADIUS",
    "SLOTS",
    "SLOT_APPROACH",
    "LOCATION_RULES",
    "RISK_TYPE_RULES",
    "DEFAULT_SLOT",
    "DEFAULT_RISK_RULE",
    "INTERVENTIONS",
    "TwinReportError",
    "Hazard",
    "Person",
    "SafetyBoundary",
    "Scene",
    "SimStep",
    "SimResult",
    "FrameState",
    "load_scene_from_report",
    "demo_scene",
    "DEMO_REPORT",
    "simulate",
    "simulate_all",
    "counterfactual",
    "build_frames",
    "render_animation",
    "format_table",
]

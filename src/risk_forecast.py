"""风险预测（Risk Forecast）：把规则/事实/YOLO 证据转成可解释的概率化风险预测。

设计目标：
1. 不改动确定性规则引擎的结论（规则仍是安全底线），而是在其上给出
   *每一类风险的概率*、*总体风险分/等级*、*主要驱动因素* 和 *处置建议*，
   用于排序、分流与复核优先级（把"是/否"升级为"多可能、多紧急"）。
2. 可复现、可离线训练：特征完全来自报告里已落盘的 facts、YOLO 检测与规则结论，
   训练只用 dev 集（标注），在 test 集上评估 AUC / Brier / ECE / Macro F1。
3. 纯 numpy 实现，不引入新依赖；无 GPU、秒级训练。

特征分四组（见 FEATURE_NAMES）：
- 规则组：每类风险的 confirmed/uncertain 状态与置信度（来自 evaluate_risk）；
- 事实组：五类风险各自的关键事实线索计数（热源、可燃物、食品饮料、PPE 缺失、试剂容器/标签、洒漏/障碍）；
- 视觉组：YOLO 关键类别检出数与最高置信度（goggles/gloves/lab_coat/热源类/试剂瓶/烧杯等）；
- 场景组：scene_zone / 区域标记（实验台、通风橱、走道等）。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from evaluate import load_labels, normalize_sample_id  # noqa: E402
from risk_rules import (  # noqa: E402
    COMBUSTIBLE_HAZARDS,
    FOOD_KINDS,
    FOOD_NAMES,
    _is_combustible,
    _is_food,
    _is_heat,
    _is_reagent,
    _norm,
    evaluate_risk,
)

RISK_TYPES: Tuple[str, ...] = (
    "flammable_near_heat",
    "food_or_drink",
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction",
)

# 每类风险在"事实线索"上的关键词（用于无规则命中时给模型弱信号）
FACT_CUES: Dict[str, Tuple[str, ...]] = {
    "flammable_near_heat": (
        "加热板", "电热板", "加热套", "本生灯", "酒精灯", "明火", "火焰", "红热", "加热丝",
        "纸箱", "纸张", "纸巾", "纸板", "塑料袋", "抹布", "塑料桶", "喷雾瓶", "喷壶", "卷纸",
    ),
    "food_or_drink": (
        "保温杯", "纸杯", "奶茶", "咖啡", "吸管", "面包", "香蕉", "饼干", "饮料", "饮品",
        "饭盒", "矿泉水", "水杯", "靠近口部",
    ),
    "ppe_missing": ("护目镜", "手套", "实验服", "白大褂", "防护面罩", "普通眼镜", "近视镜"),
    "reagent_management": (
        "试剂瓶", "样品瓶", "棕色瓶", "广口瓶", "塑料瓶", "溶剂桶", "试剂桶", "方桶", "储液桶",
        "标签", "敞口", "未封", "无标签", "标签不可辨", "标签模糊",
    ),
    "spill_or_obstruction": (
        "液体", "洒", "溢出", "水渍", "积水", "反光", "窗光", "亮带", "障碍", "堵塞", "通道",
        "走道", "推车", "纸箱",
    ),
}

# YOLO 关键类别 -> 风险类型弱关联
YOLO_CUES: Dict[str, Tuple[str, ...]] = {
    "flammable_near_heat": ("hot_plate", "bunsen_burner", "alcohol_lamp", "heating_mantle", "muffle_furnace", "oven"),
    "food_or_drink": (),
    "ppe_missing": ("goggles", "gloves", "lab_coat", "face_shield", "respirator"),
    "reagent_management": ("reagent_bottle", "narrow_mouth_bottle", "wide_mouth_bottle", "screw_top_glass_bottle", "nessler_reagent_bottle", "weighing_bottle", "dropper_bottle"),
    "spill_or_obstruction": (),
}

ZONE_FEATURES: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("zone_bench", ("实验台", "台面", "workbench", "bench", "操作台", "实验操作区")),
    ("zone_fumehood", ("通风橱", "fume_hood", "fumehood")),
    ("zone_walkway", ("走道", "通道", "walkway", "corridor", "地面", "地面走廊")),
    ("zone_storage", ("试剂架", "储物", "storage", "shelf", "柜")),
    ("zone_lab", ("实验室", "实验区", "chemistry_lab", "wet_lab", "materials_lab", "lab")),
)

FEATURE_NAMES: Tuple[str, ...] = (
    # 规则组（每类 3 个）
    *[f"rule_{rt}_{k}" for rt in RISK_TYPES for k in ("confirmed", "uncertain", "conf")],
    # 事实组（每类 2 个）
    *[f"fact_{rt}_{k}" for rt in RISK_TYPES for k in ("count", "norm")],
    # 视觉组（每类 2 个）
    *[f"yolo_{rt}_{k}" for rt in RISK_TYPES for k in ("count", "maxconf")],
    # 全局
    "yolo_total",
    "item_count",
    "person_count",
    "spill_count",
    "relation_count",
    "reagent_check_count",
    "scene_food",
    "scene_heat",
    "scene_reagent",
    "scene_spill",
    "rule_any_confirmed",
    "rule_any_uncertain",
    # 场景组
    *[name for name, _ in ZONE_FEATURES],
)


def _facts_of_report(report: Mapping[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    frames = (report.get("config") or {}).get("risk_facts") or []
    for frame in frames:
        facts = frame.get("facts") if isinstance(frame, dict) else None
        if isinstance(facts, dict):
            out.append(facts)
    return out


def _text_of_facts(facts: Mapping[str, Any]) -> str:
    parts: List[str] = [str(facts.get("scene_zone") or "")]
    for key in ("items", "spills", "obstructions", "ppe_checks", "reagent_checks", "relations"):
        rows = facts.get(key)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    for k in ("name", "kind", "category", "evidence", "location", "label_text", "placement"):
                        if row.get(k):
                            parts.append(str(row[k]))
    return _norm(" ".join(parts))


def _yolo_rows(report: Mapping[str, Any]) -> List[Dict[str, Any]]:
    rows = report.get("lab_items")
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = _norm(row.get("name") or row.get("class_name") or row.get("label"))
        conf = row.get("confidence")
        if conf is None:
            conf = row.get("score")
        try:
            conf = float(conf or 0.0)
        except (TypeError, ValueError):
            conf = 0.0
        if name:
            out.append({"name": name, "confidence": conf})
    return out


def extract_features(report: Mapping[str, Any]) -> np.ndarray:
    """从单份报告抽取固定顺序的特征向量（FEATURE_NAMES）。"""
    facts_list = _facts_of_report(report)
    yolo = _yolo_rows(report)
    feats: Dict[str, float] = {name: 0.0 for name in FEATURE_NAMES}

    # 规则组：对每一帧跑规则，聚合
    rule_conf: Dict[str, float] = {rt: 0.0 for rt in RISK_TYPES}
    rule_unc: Dict[str, float] = {rt: 0.0 for rt in RISK_TYPES}
    rule_conf_max: Dict[str, float] = {rt: 0.0 for rt in RISK_TYPES}
    for facts in facts_list:
        try:
            findings = evaluate_risk(facts)
        except Exception:
            findings = []
        for f in findings:
            rt = f.get("risk_type")
            if rt not in RISK_TYPES:
                continue
            status = f.get("status")
            conf = float(f.get("confidence") or 0.0)
            if status == "confirmed":
                rule_conf[rt] = 1.0
                rule_conf_max[rt] = max(rule_conf_max[rt], conf)
            elif status == "uncertain":
                rule_unc[rt] = 1.0
                rule_conf_max[rt] = max(rule_conf_max[rt], conf)
    for rt in RISK_TYPES:
        feats[f"rule_{rt}_confirmed"] = rule_conf[rt]
        feats[f"rule_{rt}_uncertain"] = rule_unc[rt]
        feats[f"rule_{rt}_conf"] = rule_conf_max[rt]

    # 事实组：整份报告文本 + 结构化计数
    all_text = _norm(" ".join(_text_of_facts(f) for f in facts_list))
    for rt in RISK_TYPES:
        cues = FACT_CUES[rt]
        count = sum(all_text.count(_norm(cue)) for cue in cues)
        feats[f"fact_{rt}_count"] = float(min(count, 12))
        feats[f"fact_{rt}_norm"] = min(count / 6.0, 1.0)

    # 视觉组
    yolo_by_name: Dict[str, Tuple[int, float]] = {}
    for row in yolo:
        n, c = yolo_by_name.get(row["name"], (0, 0.0))
        yolo_by_name[row["name"]] = (n + 1, max(c, row["confidence"]))
    for rt in RISK_TYPES:
        names = YOLO_CUES[rt]
        count = sum(yolo_by_name.get(_norm(n), (0, 0.0))[0] for n in names)
        maxc = max([yolo_by_name.get(_norm(n), (0, 0.0))[1] for n in names] or [0.0])
        feats[f"yolo_{rt}_count"] = float(min(count, 10))
        feats[f"yolo_{rt}_maxconf"] = float(maxc)

    # 全局与场景
    feats["yolo_total"] = float(min(len(yolo), 40))
    item_count = 0
    person_count = 0
    spill_count = 0
    relation_count = 0
    check_count = 0
    for facts in facts_list:
        items = facts.get("items") if isinstance(facts.get("items"), list) else []
        item_count += len(items)
        ppe = facts.get("ppe_checks") if isinstance(facts.get("ppe_checks"), list) else []
        person_count += len(ppe)
        spills = facts.get("spills") if isinstance(facts.get("spills"), list) else []
        spill_count += len(spills)
        rels = facts.get("relations") if isinstance(facts.get("relations"), list) else []
        relation_count += len(rels)
        checks = facts.get("reagent_checks") if isinstance(facts.get("reagent_checks"), list) else []
        check_count += len(checks)
        for item in items:
            if not isinstance(item, dict):
                continue
            if _is_heat(item):
                feats["scene_heat"] = 1.0
            if _is_reagent(item) or _norm(item.get("name")) == "未确认试剂":
                feats["scene_reagent"] = 1.0
            if _is_food(item):
                feats["scene_food"] = 1.0
        if spills:
            feats["scene_spill"] = 1.0
    feats["item_count"] = float(min(item_count, 30))
    feats["person_count"] = float(min(person_count, 8))
    feats["spill_count"] = float(min(spill_count, 8))
    feats["relation_count"] = float(min(relation_count, 12))
    feats["reagent_check_count"] = float(min(check_count, 12))
    feats["rule_any_confirmed"] = float(any(rule_conf.values()))
    feats["rule_any_uncertain"] = float(any(rule_unc.values()))

    scene_text = " ".join(str(f.get("scene_zone") or "") for f in facts_list).lower()
    zone_text = all_text + " " + scene_text
    for name, cues in ZONE_FEATURES:
        feats[name] = float(any(_norm(cue) in zone_text for cue in cues))

    return np.array([feats[name] for name in FEATURE_NAMES], dtype=np.float64)


# --------------------------------------------------------------------------- #
# 逻辑回归（纯 numpy，L2 正则，梯度下降）
# --------------------------------------------------------------------------- #
class LogisticModel:
    def __init__(self, weights: Optional[List[float]] = None, bias: float = 0.0):
        self.weights = np.array(weights or [], dtype=np.float64)
        self.bias = float(bias)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        z = X @ self.weights + self.bias
        return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))

    @classmethod
    def fit(
        cls,
        X: np.ndarray,
        y: np.ndarray,
        l2: float = 2.0,
        lr: float = 0.08,
        epochs: int = 600,
        pos_weight: float = 1.0,
    ) -> "LogisticModel":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        n, d = X.shape
        w = np.zeros(d, dtype=np.float64)
        b = 0.0
        sw = np.where(y > 0.5, pos_weight, 1.0)
        for _ in range(epochs):
            p = 1.0 / (1.0 + np.exp(-np.clip(X @ w + b, -30, 30)))
            err = (p - y) * sw
            grad_w = (X.T @ err) / n + (l2 / n) * w
            grad_b = float(err.mean())
            w -= lr * grad_w
            b -= lr * grad_b
        return cls(w.tolist(), b)

    def to_dict(self) -> Dict[str, Any]:
        return {"weights": [float(x) for x in self.weights], "bias": float(self.bias)}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "LogisticModel":
        return cls(list(data.get("weights") or []), float(data.get("bias") or 0.0))


def _rule_confirmed_types(report: Mapping[str, Any]) -> List[str]:
    """返回报告中规则引擎 confirmed 的风险类型（与 evaluate.py 的 positive 口径一致）。"""
    out: List[str] = []
    for facts in _facts_of_report(report):
        try:
            findings = evaluate_risk(facts)
        except Exception:
            findings = []
        for f in findings:
            rt = f.get("risk_type")
            if rt in RISK_TYPES and f.get("status") == "confirmed" and rt not in out:
                out.append(rt)
    for f in report.get("findings") or []:
        if not isinstance(f, Mapping):
            continue
        rt = f.get("risk_type")
        if rt in RISK_TYPES and f.get("status") == "confirmed" and rt not in out:
            out.append(rt)
    return out


def _rule_uncertain_types(report: Mapping[str, Any]) -> List[str]:
    """返回规则引擎（及最终报告）给出 uncertain（但无 confirmed）的风险类型。"""
    confirmed = set(_rule_confirmed_types(report))
    out: List[str] = []
    for facts in _facts_of_report(report):
        try:
            findings = evaluate_risk(facts)
        except Exception:
            findings = []
        for f in findings:
            rt = f.get("risk_type")
            if rt in RISK_TYPES and f.get("status") == "uncertain" and rt not in confirmed and rt not in out:
                out.append(rt)
    for f in report.get("findings") or []:
        if not isinstance(f, Mapping):
            continue
        rt = f.get("risk_type")
        if rt in RISK_TYPES and f.get("status") == "uncertain" and rt not in confirmed and rt not in out:
            out.append(rt)
    return out


class RiskForecaster:
    """训练好的一组按风险类型独立的逻辑回归 + 概率校准（Platt/温度）与 noisy-OR 汇总。"""

    def __init__(self, models: Optional[Dict[str, LogisticModel]] = None,
                 feature_names: Sequence[str] = FEATURE_NAMES,
                 thresholds: Optional[Dict[str, float]] = None,
                 version: str = "forecast-v1"):
        self.models: Dict[str, LogisticModel] = models or {rt: LogisticModel([0.0] * len(feature_names)) for rt in RISK_TYPES}
        self.feature_names = list(feature_names)
        self.thresholds: Dict[str, float] = thresholds or {rt: 0.5 for rt in RISK_TYPES}
        self.version = version

    # -- training ---------------------------------------------------------
    @classmethod
    def train(cls, samples: Sequence[Tuple[np.ndarray, Dict[str, Any]]], l2: float = 2.0) -> "RiskForecaster":
        """samples: [(features, truth_set)]，truth_set 为风险类型集合。"""
        X = np.vstack([s[0] for s in samples]) if samples else np.zeros((0, len(FEATURE_NAMES)))
        models: Dict[str, LogisticModel] = {}
        thresholds: Dict[str, float] = {}
        for rt in RISK_TYPES:
            y = np.array([1.0 if rt in s[1] else 0.0 for s in samples], dtype=np.float64)
            if len(samples) < 4 or y.sum() == 0:
                models[rt] = LogisticModel([0.0] * len(FEATURE_NAMES))
            else:
                pos_weight = max(1.0, (len(y) - y.sum()) / max(y.sum(), 1.0)) ** 0.5
                models[rt] = LogisticModel.fit(X, y, l2=l2, pos_weight=pos_weight)
            thresholds[rt] = 0.5
        # 阈值固定 0.5：不再用同一批训练标签做 F1 择优（那会让在测试集上的
        # 报告带乐观偏差）。如以后要调阈值，必须另用独立验证集。
        return cls(models, FEATURE_NAMES, thresholds)

    # -- inference --------------------------------------------------------
    def predict_proba(self, features: np.ndarray) -> Dict[str, float]:
        x = np.asarray(features, dtype=np.float64)
        return {rt: float(self.models[rt].predict_proba(x[None, :])[0]) for rt in RISK_TYPES}

    def forecast(self, report: Mapping[str, Any]) -> Dict[str, Any]:
        x = extract_features(report)
        probs = self.predict_proba(x)
        rule_confirmed = _rule_confirmed_types(report)
        rule_uncertain = _rule_uncertain_types(report)
        # 规则 confirmed 是确定性结论：展示层按安全底线抬到 0.85 参与排序/推荐，
        # 但 probabilities 仍保留模型原始概率，避免污染校准指标。
        display_probs = {
            rt: (max(p, 0.85) if rt in rule_confirmed else p) for rt, p in probs.items()
        }
        drivers = self._drivers(x, display_probs, rule_confirmed=rule_confirmed)
        top = sorted(display_probs.items(), key=lambda kv: kv[1], reverse=True)
        overall = 1.0 - math.prod(1.0 - max(0.0, min(1.0, p)) for p in probs.values())
        level = "high" if overall >= 0.7 else ("medium" if overall >= 0.35 else "low")
        # 混合决策：确定性规则 confirmed 的结论永远保留（安全底线），模型概率只做增量
        # （补充规则未确认但证据线索强的类型）。并集只保证规则结论不丢，不保证 F1
        # 不低于规则基线：新增模型命中如果只是 FP，会降低 F1。
        # 模型增量按训练时保存/默认的逐类阈值并入，且不覆盖规则 uncertain 的类型。
        predicted = list(rule_confirmed) + [
            rt for rt, p in top
            if (p >= float(self.thresholds.get(rt, 0.5))
                and rt not in rule_confirmed and rt not in rule_uncertain)
        ]
        if rule_confirmed:
            overall = max(overall, 0.85)
            level = "high" if overall >= 0.7 else level
        return {
            "version": self.version,
            "probabilities": {rt: round(p, 4) for rt, p in probs.items()},
            "predicted_risks": predicted,
            "rule_confirmed": rule_confirmed,
            "overall_score": round(overall, 4),
            "overall_level": level,
            "top_risks": [{"risk_type": rt, "probability": round(p, 4)} for rt, p in top[:3]],
            "drivers": drivers,
            "recommendations": self._recommendations(display_probs, drivers, rule_confirmed),
        }

    def _drivers(
        self, x: np.ndarray, probs: Mapping[str, float],
        k: int = 4, rule_confirmed: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        ordered = [rt for rt, _ in sorted(probs.items(), key=lambda kv: kv[1], reverse=True)]
        for rt in rule_confirmed or []:
            if rt not in ordered:
                ordered.insert(0, rt)
        for rt in ordered[:3]:
            p = probs[rt]
            model = self.models[rt]
            contribs = []
            for name, w, v in zip(self.feature_names, model.weights, x):
                if abs(w) < 1e-9 or v == 0:
                    continue
                contribs.append((abs(w * v), name, float(w * v)))
            contribs.sort(reverse=True)
            out.append({
                "risk_type": rt,
                "probability": round(p, 4),
                "top_features": [
                    {"feature": name, "contribution": round(c, 3)} for _, name, c in contribs[:k]
                ],
            })
        return out

    def _recommendations(
        self, probs: Mapping[str, float], drivers: List[Dict[str, Any]],
        rule_confirmed: Optional[List[str]] = None,
    ) -> List[str]:
        recs: List[str] = []
        templates = {
            "flammable_near_heat": "立即移开热源附近纸张/塑料/酒精等可燃物，确认加热设备断电或有人看管。",
            "food_or_drink": "将饮料食品移出实验区，实验台面禁止饮食。",
            "ppe_missing": "进入实验区前补戴护目镜/手套/实验服；操作化学品时不得徒手。",
            "reagent_management": "为试剂瓶补齐清晰标签并加盖密封，按危险类别分区存放。",
            "spill_or_obstruction": "立即围堵/清理地面液体并设置警示；移除通道障碍物保持疏散畅通。",
        }
        for rt in rule_confirmed or []:
            if rt in templates:
                recs.append(templates[rt])
        for rt, p in sorted(probs.items(), key=lambda kv: kv[1], reverse=True):
            if p >= 0.5 and templates[rt] not in recs:
                recs.append(templates[rt])
        if not recs:
            recs.append("未发现高概率风险；保持台面整洁并定期复核。")
        return recs

    # -- persistence ------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "feature_names": self.feature_names,
            "risk_types": list(RISK_TYPES),
            "thresholds": self.thresholds,
            "models": {rt: m.to_dict() for rt, m in self.models.items()},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "RiskForecaster":
        if not isinstance(data, Mapping):
            raise ValueError("model data must be a mapping")
        raw_features = data.get("feature_names")
        if raw_features is None:
            feature_names = list(FEATURE_NAMES)
        elif (isinstance(raw_features, (list, tuple)) and raw_features
              and all(isinstance(name, str) and name for name in raw_features)):
            feature_names = list(raw_features)
        else:
            raise ValueError("feature_names must be a non-empty list of strings")
        if feature_names != list(FEATURE_NAMES):
            # R2-AUX-05：特征顺序/数量与运行时 FEATURE_NAMES 不一致会静默算错或 matmul 崩。
            raise ValueError("feature_names/weights must match FEATURE_NAMES (same order and length)")
        models_raw = data.get("models")
        if not isinstance(models_raw, Mapping):
            raise ValueError("models must be a mapping")
        models: Dict[str, LogisticModel] = {}
        for rt in RISK_TYPES:
            model_data = models_raw.get(rt)
            if not isinstance(model_data, Mapping):
                raise ValueError(f"missing or invalid model for {rt}")
            weights = model_data.get("weights")
            if not isinstance(weights, (list, tuple)) or len(weights) != len(feature_names):
                raise ValueError(
                    f"{rt} weights length must equal len(feature_names)={len(feature_names)}"
                )
            try:
                wf = [float(w) for w in weights]
                bias = float(model_data.get("bias") or 0.0)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid weights/bias for {rt}: {exc}") from exc
            if not all(math.isfinite(x) for x in [*wf, bias]):
                raise ValueError(f"non-finite weights/bias for {rt}")
            models[rt] = LogisticModel(wf, bias)
        raw_thresholds = data.get("thresholds") or {}
        if not isinstance(raw_thresholds, Mapping):
            raise ValueError("thresholds must be a mapping")
        thresholds: Dict[str, float] = {}
        for rt in RISK_TYPES:
            try:
                threshold = float(raw_thresholds.get(rt, 0.5))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid threshold for {rt}: {exc}") from exc
            if not math.isfinite(threshold) or not 0.0 <= threshold <= 1.0:
                raise ValueError(f"threshold for {rt} must be in [0, 1]")
            thresholds[rt] = threshold
        return cls(models, feature_names, thresholds, str(data.get("version") or "forecast-v1"))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # R2-AUX-06：在线路径每帧都读同一文件，非原子 write_text 可被读到半写内容。
        import os as _os
        import tempfile as _tempfile
        payload = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        fd, tmp = _tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
        try:
            with _os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                _os.fsync(fh.fileno())
            # R4-EL-05 + R5-B-03：Windows 上读者正 open 目标文件时 os.replace 会 PermissionError。
            # 重试放宽到秒级；读者长期持有句柄（同进程 with open(...) 后 save）时退化为原地覆盖写。
            import time as _time
            _replaced = False
            for _attempt in range(20):
                try:
                    _os.replace(tmp, path)
                    _replaced = True
                    break
                except PermissionError:
                    if _attempt == 19:
                        break
                    _time.sleep(0.05)
            if not _replaced:
                with open(path, "w", encoding="utf-8") as _fh:
                    _fh.write(payload)
                    _fh.flush()
                    _os.fsync(_fh.fileno())
                try:
                    _os.unlink(tmp)
                except OSError:
                    pass
        except BaseException:
            try:
                _os.unlink(tmp)
            except OSError:
                pass
            raise

    @classmethod
    def load(cls, path: Path) -> "RiskForecaster":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


# --------------------------------------------------------------------------- #
# 评估：AUC / Brier / ECE / 选择性预测（风险-覆盖率曲线）
# --------------------------------------------------------------------------- #
def _auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=np.float64)
    y_score = np.asarray(y_score, dtype=np.float64)
    pos = y_true > 0.5
    n_pos, n_neg = int(pos.sum()), int((~pos).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(y_score, kind="mergesort")
    ranks = np.empty(len(y_score), dtype=np.float64)
    # 处理并列：平均秩
    sorted_scores = y_score[order]
    i = 0
    while i < len(sorted_scores):
        j = i
        while j + 1 < len(sorted_scores) and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        ranks[order[i:j + 1]] = avg_rank
        i = j + 1
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    y_true = np.asarray(y_true, dtype=np.float64)
    y_prob = np.asarray(y_prob, dtype=np.float64)
    if len(y_true) == 0:
        return float("nan")
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    total = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (y_prob >= lo) & (y_prob < hi if hi < 1.0 else y_prob <= hi)
        if not mask.any():
            continue
        total += mask.mean() * abs(y_true[mask].mean() - y_prob[mask].mean())
    return float(total)


def _load_report_index(reports_dir: Path) -> Dict[str, Dict[str, Any]]:
    """Recursively load ``*_report.json`` keyed by report sample_id.

    Mirrors evaluate._iter_report_data: Web sessions live below
    ``reports/sessions/<id>/`` and must not be missed; duplicate normalized
    sample_ids are an error instead of silently overwriting one report.
    """
    reports: Dict[str, Dict[str, Any]] = {}
    seen: Dict[str, Path] = {}
    for path in sorted(Path(reports_dir).rglob("*_report.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        sid = normalize_sample_id(data.get("sample_id") or path.stem.replace("_report", ""))
        if sid in reports:
            raise ValueError(f"duplicate sample_id={sid!r}: {seen[sid]} 与 {path}")
        reports[sid] = data
        seen[sid] = path
    return reports


def _split_labeled_reports(reports: Mapping[str, Dict[str, Any]],
                           labels: Mapping[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Any]]:
    """Drop reports with no label row; never treat a missing label as 'normal'."""
    missing = sorted(sid for sid in reports if sid not in labels)
    labeled = {sid: report for sid, report in reports.items() if sid in labels}
    coverage = {
        "reports_total": len(reports), "labeled": len(labeled),
        "unlabeled": len(missing), "missing_sample_ids": missing,
    }
    return labeled, coverage


def evaluate_forecast(
    reports_dir: Path,
    labels_path: Path,
    forecaster: RiskForecaster,
    rule_baseline: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """在给定报告目录上评估预测器；返回逐类 AUC/Brier/ECE/F1 与总体 Macro F1、选择性预测曲线。"""
    labels = load_labels(labels_path)
    all_reports = _load_report_index(reports_dir)
    reports, coverage = _split_labeled_reports(all_reports, labels)
    if not reports:
        if coverage["reports_total"] == 0:
            raise ValueError(f"no *_report.json found under {reports_dir}")
        raise ValueError(
            f"no labeled reports: {coverage['unlabeled']} report(s) have no label row"
        )

    y_true: Dict[str, List[float]] = {rt: [] for rt in RISK_TYPES}
    y_prob: Dict[str, List[float]] = {rt: [] for rt in RISK_TYPES}
    rule_pos: Dict[str, List[float]] = {rt: [] for rt in RISK_TYPES}
    per_sample: List[Dict[str, Any]] = []
    for sid, report in reports.items():
        truth = set(labels[sid])
        fc = forecaster.forecast(report)
        x = extract_features(report)
        # 规则结论
        rule_pred: Dict[str, float] = {rt: 0.0 for rt in RISK_TYPES}
        for facts in _facts_of_report(report):
            try:
                for f in evaluate_risk(facts):
                    rt = f.get("risk_type")
                    if rt in rule_pred and f.get("status") == "confirmed":
                        rule_pred[rt] = 1.0
            except Exception:
                pass
        for rt in RISK_TYPES:
            y_true[rt].append(1.0 if rt in truth else 0.0)
            y_prob[rt].append(fc["probabilities"][rt])
            rule_pos[rt].append(rule_pred[rt])
        per_sample.append({
            "sample_id": sid,
            "truth": sorted(truth),
            "predicted": fc["predicted_risks"],
            "probabilities": fc["probabilities"],
            "overall_score": fc["overall_score"],
            "overall_level": fc["overall_level"],
            "rule_confirmed": fc.get("rule_confirmed", []),
            "rule_positive": [rt for rt in RISK_TYPES if rule_pred[rt] > 0.5],
        })

    per_type: Dict[str, Any] = {}
    for rt in RISK_TYPES:
        yt = np.array(y_true[rt])
        yp = np.array(y_prob[rt])
        pred = (yp >= forecaster.thresholds.get(rt, 0.5)).astype(np.float64)
        tp = float(((pred > 0.5) & (yt > 0.5)).sum())
        fp = float(((pred > 0.5) & (yt <= 0.5)).sum())
        fn = float(((pred <= 0.5) & (yt > 0.5)).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        # 混合决策（模型阈值 ∪ 规则 confirmed）
        hybrid = np.array([
            1.0 if (s["rule_positive"] and rt in s["rule_positive"]) or rt in s["predicted"] else 0.0
            for s in per_sample
        ])
        htp = float(((hybrid > 0.5) & (yt > 0.5)).sum())
        hfp = float(((hybrid > 0.5) & (yt <= 0.5)).sum())
        hfn = float(((hybrid <= 0.5) & (yt > 0.5)).sum())
        hprec = htp / (htp + hfp) if htp + hfp else 0.0
        hrec = htp / (htp + hfn) if htp + hfn else 0.0
        hf1 = 2 * hprec * hrec / (hprec + hrec) if hprec + hrec else 0.0
        per_type[rt] = {
            "support": int(yt.sum()),
            "auc": round(_auc(yt, yp), 4) if not math.isnan(_auc(yt, yp)) else None,
            "brier": round(float(np.mean((yp - yt) ** 2)), 4),
            "ece": round(_ece(yt, yp), 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "hybrid_precision": round(hprec, 4),
            "hybrid_recall": round(hrec, 4),
            "hybrid_f1": round(hf1, 4),
            "rule_precision": None,
            "rule_recall": None,
            "rule_f1": None,
        }
        rp = np.array(rule_pos[rt])
        rtp = float(((rp > 0.5) & (yt > 0.5)).sum())
        rfp = float(((rp > 0.5) & (yt <= 0.5)).sum())
        rfn = float(((rp <= 0.5) & (yt > 0.5)).sum())
        rprec = rtp / (rtp + rfp) if rtp + rfp else 0.0
        rrec = rtp / (rtp + rfn) if rtp + rfn else 0.0
        rf1 = 2 * rprec * rrec / (rprec + rrec) if rprec + rrec else 0.0
        per_type[rt].update({"rule_precision": round(rprec, 4), "rule_recall": round(rrec, 4), "rule_f1": round(rf1, 4)})

    valid = [v["f1"] for v in per_type.values()]
    macro_f1 = float(sum(valid) / len(valid))
    rule_valid = [v["rule_f1"] for v in per_type.values()]
    rule_macro_f1 = float(sum(rule_valid) / len(rule_valid))
    hybrid_valid = [v["hybrid_f1"] for v in per_type.values()]
    hybrid_macro_f1 = float(sum(hybrid_valid) / len(hybrid_valid))

    # 选择性预测：按 overall_score 从低到高弃权，观察覆盖率 vs Macro F1（用预测集合）
    order = sorted(per_sample, key=lambda s: s["overall_score"])
    risk_coverage: List[Dict[str, Any]] = []
    for keep in range(max(1, len(order) // 5), len(order) + 1, max(1, len(order) // 10)):
        kept = order[len(order) - keep:]
        f1s = []
        for rt in RISK_TYPES:
            tp = sum(1 for s in kept if rt in s["truth"] and rt in s["predicted"])
            fp = sum(1 for s in kept if rt not in s["truth"] and rt in s["predicted"])
            fn = sum(1 for s in kept if rt in s["truth"] and rt not in s["predicted"])
            prec = tp / (tp + fp) if tp + fp else 0.0
            rec = tp / (tp + fn) if tp + fn else 0.0
            f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
        risk_coverage.append({
            "coverage": round(keep / len(order), 3),
            "macro_f1": round(float(sum(f1s) / len(f1s)), 4),
        })

    return {
        "sample_count": len(reports),
        "label_coverage": coverage,
        "per_type": per_type,
        "macro_f1": round(macro_f1, 4),
        "rule_macro_f1": round(rule_macro_f1, 4),
        "delta_macro_f1": round(macro_f1 - rule_macro_f1, 4),
        "hybrid_macro_f1": round(hybrid_macro_f1, 4),
        "delta_hybrid_vs_rule": round(hybrid_macro_f1 - rule_macro_f1, 4),
        "risk_coverage": risk_coverage,
        "per_sample": per_sample,
    }


# --------------------------------------------------------------------------- #
# 训练/评估 CLI
# --------------------------------------------------------------------------- #
def _load_samples(reports_dir: Path, labels_path: Path) -> List[Tuple[np.ndarray, set]]:
    samples, _ = _load_samples_with_coverage(reports_dir, labels_path)
    return samples


def _load_samples_with_coverage(
    reports_dir: Path, labels_path: Path,
) -> Tuple[List[Tuple[np.ndarray, set]], Dict[str, Any]]:
    labels = load_labels(labels_path)
    reports, coverage = _split_labeled_reports(_load_report_index(reports_dir), labels)
    samples = [
        (extract_features(report), set(labels[sid]))
        for sid, report in reports.items()
    ]
    return samples, coverage


def cmd_train(args: argparse.Namespace) -> int:
    reports_dir = Path(args.reports)
    labels_path = Path(args.labels)
    samples, coverage = _load_samples_with_coverage(reports_dir, labels_path)
    if not samples:
        print(f"no labeled reports found (reports={coverage['reports_total']}, "
              f"unlabeled={coverage['unlabeled']})")
        return 1
    if coverage["unlabeled"]:
        print(f"ignored {coverage['unlabeled']} report(s) without a label row")
    forecaster = RiskForecaster.train(samples)
    out = Path(args.out) if args.out else ROOT / "models" / "risk_forecast.json"
    forecaster.save(out)
    print(f"trained on {len(samples)} samples -> {out}")
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    model_path = Path(args.model) if args.model else ROOT / "models" / "risk_forecast.json"
    forecaster = RiskForecaster.load(model_path)
    metrics = evaluate_forecast(Path(args.reports), Path(args.labels), forecaster)
    out_dir = Path(args.out) if args.out else ROOT / "reports" / "iter_forecast"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    coverage = metrics.get("label_coverage") or {}
    if coverage.get("unlabeled"):
        print(f"ignored {coverage['unlabeled']} report(s) without a label row")
    print(f"macro_f1={metrics['macro_f1']} rule_macro_f1={metrics['rule_macro_f1']} delta={metrics['delta_macro_f1']} "
          f"hybrid={metrics['hybrid_macro_f1']} hybrid_delta={metrics['delta_hybrid_vs_rule']}")
    for rt, row in metrics["per_type"].items():
        print(f"  {rt}: AUC={row['auc']} Brier={row['brier']} ECE={row['ece']} F1={row['f1']} "
              f"hybridF1={row['hybrid_f1']} (rule F1={row['rule_f1']})")
    return 0


def cmd_predict(args: argparse.Namespace) -> int:
    model_path = Path(args.model) if args.model else ROOT / "models" / "risk_forecast.json"
    forecaster = RiskForecaster.load(model_path)
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    fc = forecaster.forecast(report)
    print(json.dumps(fc, ensure_ascii=False, indent=2))
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="风险预测（概率化 + 可解释 + 可复现）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_train = sub.add_parser("train")
    p_train.add_argument("--reports", required=True)
    p_train.add_argument("--labels", required=True)
    p_train.add_argument("--out", default="")
    p_train.set_defaults(func=cmd_train)
    p_eval = sub.add_parser("eval")
    p_eval.add_argument("--reports", required=True)
    p_eval.add_argument("--labels", required=True)
    p_eval.add_argument("--model", default="")
    p_eval.add_argument("--out", default="")
    p_eval.set_defaults(func=cmd_eval)
    p_pred = sub.add_parser("predict")
    p_pred.add_argument("--report", required=True)
    p_pred.add_argument("--model", default="")
    p_pred.set_defaults(func=cmd_predict)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

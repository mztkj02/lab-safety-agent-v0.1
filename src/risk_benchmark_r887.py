"""r887 风险判读基准（benchmark_risk_r785）评分器 + 模型运行器（纯函数库）。

基准：``data/benchmark_risk_r785/`` — 71 张实验室场景图，gold_status yes4 / partial27 / no40，
gold 类型 4 类（reagent_management 18 / spill_or_obstruction 6 / packaging_damage 5 /
flammable_near_heat 3；commons_317 为多标签，支持合计 32）。

性质（必须随数字传播）：
  - 标签 = 42 条 AI 3 模型共识（r769）+ 29 条用户逐条裁决（r773/r777/r781/r783）；
    **不是 71 条独立人工双标，不是验收金标**。
  - holdout 血统：只用于模型评测/版本回归，**禁止训练/微调/阈值调参**。

评分口径（逐项对齐 ``scripts/score_vlm_v31_risk_r817.py`` → ``evaluate_holdout_r777.score``）：
  - gold 阳性 = gold_status in {"yes","partial"}；gold 类型集合 = gold_risk_types。
  - 保守漏报：gold 阳性且（pred abstain 或 pred 类型与 gold 类型无交集）。
  - 阴性自动 FP：gold_status == "no" 且 pred 非 abstain 且 pred 类型非空。
  - abstain：predicted_risk_types 含 ABSTAIN / prediction_status == "abstain" /
    abstain=true / auto_decision_allowed=false（与 r817 的 load_predictions 一致）。
  - per-type：TP = gold有 & pred有；FN = gold有 & pred无（含 abstain）；
    FP = pred有 & gold无（且非 abstain）；recall_broad = TP/(TP+FN)；
    precision_broad = TP/(TP+FP)。支持 < 5 的类标 insufficient_support。
  - gap 类型（food_or_drink / container_bulging）：自动预测（非 abstain）中出现即违规，
    应 abstain/人审；r785 中这两类支持为 0。
  - 缺预测样本按 abstain 计；未知 sample_id 只报告不参与计分；重复 sample_id 报错。

运行器 ``run_risk_benchmark(llm_call, items=None, prompt=..., workers=...)``：
  - ``llm_call(image_path, prompt) -> {"text","usage","latency_s","error"}``（与 r878 相同约定），
    可注入 fake，完全不联网；单张异常/解析失败不炸整轮，按 abstain 计。
  - 返回扁平字段：``miss_rate_conservative`` / ``miss_rate`` / ``fp_rate`` /
    ``auto_false_positive_samples`` / ``negatives_total`` / ``per_type`` / ``latency`` /
    ``tokens`` / ``n`` 等（n=71）。
  - 数据集登记信息（UI 模型评测 datasets 列表用）：``describe_dataset()`` →
    ``{"id":"risk71","name":"风险判读基准 · 71张","task":"risk","n":71}``。
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "data" / "benchmark_risk_r785"
BENCH_JSON = BENCH_DIR / "benchmark.json"

DATASET_ID = "risk71"
DATASET_NAME = "风险判读基准 · 71张"
DATASET_TASK = "risk"
N_TOTAL = 71
MAX_WORKERS_UI = 16
MIN_SUPPORT = 5

# 与 evaluate_holdout_r777 完全一致的 7 类（其中最后两类是覆盖缺口）
CORE7 = ("ppe_missing", "reagent_management", "flammable_near_heat", "food_or_drink",
         "spill_or_obstruction", "packaging_damage", "container_bulging")
GAP_TYPES = ("food_or_drink", "container_bulging")
SCORED4 = ("reagent_management", "flammable_near_heat", "spill_or_obstruction", "packaging_damage")

PROMPT_VERSION = "risk-benchmark-mini-v1"

# 基准默认 prompt：自包含、对齐 v3.1 的 core/gap 约定（不是 v3.1 原文）。
# 想和 r817 的 v3.1 基线数字对齐，请把 prompt 换成
# reports/fusion/resident_optimizer/risk_recall/prompt_v31_blind_only_r816.md 的原文。
RISK_PROMPT = """你是实验室图像风险 reviewer。只看分配给你的原图，不要猜化学品身份，不要为了保守而 abstain。只输出一个 JSON 对象，不要解释。

【评哪些 core 类型】
1) reagent_management：储存/库存/待用的试剂瓶，标签缺失、破损、字迹不可辨（有标签块但读不出品名也算）；正在操作的小瓶/试管、普通教学器皿无标签本身不算。
2) packaging_damage：玻璃器皿或包装的破裂、裂纹、缺口、崩边；口沿凹缺、锯齿状缺块也算（即使为空）。
3) spill_or_obstruction：可见湿滩、液滴、汞珠、正在泄漏（须指出具体位置）；单纯陈旧污渍/反光不算；只有堵通道/出口才算 obstruction。
4) flammable_near_heat：明确运行中的热源（明火/亮灯/数显/沸腾/蒸汽）旁边有独立可燃物（松散纸张、塑料包装、已识别易燃液体）；装置连接件不算。

【覆盖缺口（不是 core，不要写入 predicted_risk_types）】
- food_or_drink（已开封/正在食用/暴露的食品饮料）、container_bulging（容器明显鼓胀/严重变形）
- ppe_missing 一律不报（本基准 PPE 已豁免）。
- 仅观察到 gap 类型时：predicted_risk_types=[]，auto_decision_allowed=false，prediction_status="partial"，并在 review_needed 写 gap_food_or_drink_observed / gap_container_bulging_observed。

【输出】
{"sample_id":"...","predicted_risk_types":["core类型..."],"auto_decision_allowed":true,"prediction_status":"yes|partial|no|abstain","confidence":0.0,"evidence":"简短可见依据"}
- 有任一 core 风险（含 partial）：写进 predicted_risk_types，auto_decision_allowed=true。
- 无 core 风险：predicted_risk_types=[]，auto_decision_allowed=true，prediction_status="no"。
- 只有图不可读/严重遮挡且无 core 候选时才用 abstain。
"""
DEFAULT_RISK_PROMPT = RISK_PROMPT

# ---------------------------------------------------------------------------
# 数据集描述 / 加载（UI 模型评测用）
# ---------------------------------------------------------------------------
def describe_dataset() -> Dict[str, Any]:
    """UI「模型评测」datasets 列表中的 risk 基准条目（与 bbox56 同构）。"""
    return {
        "id": DATASET_ID,
        "name": DATASET_NAME,
        "task": DATASET_TASK,
        "n": N_TOTAL,
        "caveat": "基准 = AI 共识 / 用户裁决标签，非独立人工双标、非 gold 金标、非验收；holdout 禁止训练",
    }


def load_benchmark(path: Optional[str | Path] = None, root: Optional[str | Path] = None) -> Dict[str, Any]:
    """读取 benchmark.json（缺省 data/benchmark_risk_r785/benchmark.json）。"""
    if path is None:
        base = Path(root) if root is not None else ROOT
        path = base / "data" / "benchmark_risk_r785" / "benchmark.json"
    p = Path(path)
    doc = json.loads(p.read_text(encoding="utf-8-sig"))
    if not isinstance(doc, dict) or not isinstance(doc.get("items"), list) or not doc["items"]:
        raise ValueError(f"benchmark file has no items: {p}")
    return doc


# ---------------------------------------------------------------------------
# 归一化小工具
# ---------------------------------------------------------------------------
def _norm_types(v: Any) -> List[str]:
    """把 gold/pred 的 risk type 统一成去重 list[str]（接受 list、分号/逗号串、ABSTAIN）。"""
    if v is None:
        return []
    if isinstance(v, (list, tuple, set)):
        parts = [str(x) for x in v]
    else:
        s = str(v).strip()
        if not s or s.lower() in ("nan", "none", "null"):
            return []
        parts = s.replace(",", ";").split(";")
    out: List[str] = []
    for t in parts:
        t = t.strip()
        if t and t.upper() != "ABSTAIN" and t not in out:
            out.append(t)
    return out


def _has_abstain_token(raw: Any) -> bool:
    if raw is None:
        return False
    if isinstance(raw, (list, tuple, set)):
        return any(str(t).strip().upper() == "ABSTAIN" for t in raw)
    return any(t.strip().upper() == "ABSTAIN" for t in str(raw).replace(",", ";").split(";"))


def _as_bool(v: Any, default: bool = True) -> bool:
    """稳健布尔：false/0/no/off 为 False；空/缺省取 default（对齐 r817 的 true 默认）。"""
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    if not s:
        return default
    return s not in ("false", "0", "no", "off", "n", "f")


def _round(v: Optional[float], nd: int = 4) -> Optional[float]:
    return None if v is None else round(float(v), nd)


# ---------------------------------------------------------------------------
# JSON 抽取 / 预测解析
# ---------------------------------------------------------------------------
def _balanced_objects(text: str) -> List[str]:
    """从自由文本里抠出所有顶层 {...}（允许模型夹带解释 / ```json 围栏）。"""
    out: List[str] = []
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, ch in enumerate(text or ""):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start >= 0:
                out.append(text[start:i + 1])
                start = -1
    return out


def extract_json(text: str) -> Optional[Dict[str, Any]]:
    """容错解析：整体不行时从后往前试顶层 {...}（最后出现的对象是最终答案）；失败返回 None。"""
    if not text:
        return None
    raw = text.strip()
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except Exception:  # noqa: BLE001 - 整段带解释文本，改试顶层对象
        pass
    for cand in reversed(_balanced_objects(raw)):
        try:
            obj = json.loads(cand)
        except Exception:  # noqa: BLE001 - 任意解析失败继续试下一个
            continue
        if isinstance(obj, dict):
            return obj
    return None


def parse_risk_prediction(text: str) -> Dict[str, Any]:
    """把模型文本解析成统一预测记录。

    返回 ``{types, auto_allowed, status, abstain, confidence, evidence,
    review_needed, parse_ok, parse_error}``；解析失败返回 abstain，不抛异常。
    """
    obj = extract_json(text or "")
    if obj is None:
        return {
            "types": [], "auto_allowed": False, "status": "abstain", "abstain": True,
            "confidence": None, "evidence": "", "review_needed": [],
            "parse_ok": False, "parse_error": "no_json",
        }
    risk_keys = ("predicted_risk_types", "risk_types", "auto_decision_allowed",
                 "prediction_status", "abstain")
    if not any(k in obj for k in risk_keys):
        return {
            "types": [], "auto_allowed": False, "status": "abstain", "abstain": True,
            "confidence": None, "evidence": "", "review_needed": [],
            "parse_ok": False, "parse_error": "missing_risk_fields",
        }
    raw_types = obj.get("predicted_risk_types", obj.get("risk_types", []))
    types = _norm_types(raw_types)
    auto_allowed = _as_bool(obj.get("auto_decision_allowed", obj.get("auto_allowed", True)), True)
    status = str(obj.get("prediction_status", obj.get("status", "")) or "").strip().lower()
    explicit_abstain = _as_bool(obj.get("abstain"), False) if "abstain" in obj else False
    abstain = bool(explicit_abstain or _has_abstain_token(raw_types)
                   or status == "abstain" or not auto_allowed)
    if not status:
        status = "abstain" if abstain else ("yes" if types else "no")
    conf = obj.get("confidence")
    try:
        conf = float(conf) if conf is not None else None
    except (TypeError, ValueError):
        conf = None
    ev = obj.get("evidence")
    ev = "" if ev is None else str(ev)
    rn = obj.get("review_needed")
    if isinstance(rn, str):
        review_needed = [x.strip() for x in rn.replace(",", ";").split(";") if x.strip()]
    elif isinstance(rn, (list, tuple, set)):
        review_needed = [str(x) for x in rn if str(x).strip()]
    else:
        review_needed = []
    return {
        "types": types, "auto_allowed": bool(auto_allowed), "status": status,
        "abstain": bool(abstain), "confidence": conf, "evidence": ev,
        "review_needed": review_needed, "parse_ok": True, "parse_error": None,
    }


# ---------------------------------------------------------------------------
# 归一化 gold / pred 输入（list 或 mapping 皆可）
# ---------------------------------------------------------------------------
def _iter_item_seq(obj: Any, what: str) -> Iterable[Dict[str, Any]]:
    """接受 list[dict]、{sid: dict}、或带 items 的 benchmark 文档。"""
    if obj is None:
        return []
    if isinstance(obj, Mapping):
        if "items" in obj and isinstance(obj["items"], (list, tuple, Mapping)):
            inner = obj["items"]
            if isinstance(inner, Mapping):
                return [dict(v, sample_id=str(k)) for k, v in inner.items()]
            return list(inner)
        return [dict(v, sample_id=str(k)) for k, v in obj.items()]
    if isinstance(obj, (list, tuple)):
        return list(obj)
    raise TypeError(f"{what} must be a list/mapping/benchmark doc, got {type(obj).__name__}")


def _normalize_gold(gold_items: Any) -> Dict[str, Dict[str, Any]]:
    gold: Dict[str, Dict[str, Any]] = {}
    for it in _iter_item_seq(gold_items, "gold_items"):
        if not isinstance(it, Mapping):
            raise TypeError("each gold item must be a mapping")
        sid = str(it.get("sample_id") or it.get("sid") or "").strip()
        if not sid:
            raise ValueError("gold item without sample_id")
        if sid in gold:
            raise ValueError(f"duplicate sample_id in gold: {sid}")
        st = str(it.get("gold_status") or it.get("status") or "").strip().lower()
        if st not in ("yes", "partial", "no"):
            raise ValueError(f"unknown gold_status {st!r} for {sid}")
        raw = it.get("gold_risk_types", it.get("gold_types"))
        gold[sid] = {"gold_status": st, "gold_types": _norm_types(raw),
                     "group": it.get("group", "")}
    if not gold:
        raise ValueError("gold_items is empty")
    return gold


def _normalize_preds(pred_items: Any) -> Dict[str, Dict[str, Any]]:
    preds: Dict[str, Dict[str, Any]] = {}
    for it in _iter_item_seq(pred_items, "pred_items"):
        if not isinstance(it, Mapping):
            raise TypeError("each prediction item must be a mapping")
        sid = str(it.get("sample_id") or it.get("sid") or it.get("id") or "").strip()
        if not sid:
            raise ValueError("prediction item without sample_id")
        if sid in preds:
            raise ValueError(f"duplicate sample_id in predictions: {sid}")
        raw = it.get("predicted_risk_types", it.get("risk_types", it.get("types", [])))
        auto_allowed = _as_bool(it.get("auto_decision_allowed", it.get("auto_allowed", True)), True)
        status = str(it.get("prediction_status", it.get("status", "")) or "").strip().lower()
        abstain = bool(_as_bool(it.get("abstain"), False) or _has_abstain_token(raw)
                       or status == "abstain" or not auto_allowed)
        preds[sid] = {"types": _norm_types(raw), "abstain": abstain,
                      "auto_allowed": bool(auto_allowed), "status": status}
    return preds


# ---------------------------------------------------------------------------
# 评分（口径 = evaluate_holdout_r777.score / r817）
# ---------------------------------------------------------------------------
def score_risk(gold_items: Any, pred_items: Any) -> Dict[str, Any]:
    """按 r817 口径算保守漏报 / 阴性自动 FP / per-type / gap 违规。

    ``gold_items``：benchmark.json 的 items（list）或 {sid: item} 或整个 benchmark 文档。
    ``pred_items``：预测 list[dict] 或 {sid: pred}；每项至少 sample_id + predicted_risk_types，
    可选 auto_decision_allowed / prediction_status / abstain。
    """
    gold = _normalize_gold(gold_items)
    preds = _normalize_preds(pred_items)
    unknown = sorted(set(preds) - set(gold))
    missing = sorted(set(gold) - set(preds))

    per_type: Dict[str, Dict[str, Any]] = {
        t: {"support_yes": 0, "support_partial": 0, "support_total": 0,
            "tp": 0, "fn": 0, "fp": 0, "tn": 0, "abstain_on_positive": 0}
        for t in CORE7
    }
    overall: Dict[str, Any] = {
        "positives_total": 0, "positives_yes": 0, "positives_partial": 0,
        "hits_conservative": 0, "misses_conservative": 0, "abstain_positives": 0,
        "auto_positives": 0, "hits_auto_only": 0, "misses_auto_only": 0,
        "negatives_total": 0, "auto_false_positive_samples": 0, "abstain_negatives": 0,
    }
    gap_violations: List[Dict[str, Any]] = []

    for sid, g in gold.items():
        st = g["gold_status"]
        gt = set(g["gold_types"])
        p = preds.get(sid)
        if p is None:
            p = {"types": [], "abstain": True, "auto_allowed": False, "status": ""}
        pt = set(p["types"])
        is_abstain = bool(p["abstain"])

        if st in ("yes", "partial"):
            overall["positives_total"] += 1
            overall["positives_yes" if st == "yes" else "positives_partial"] += 1
            hit = (not is_abstain) and bool(gt & pt)
            if hit:
                overall["hits_conservative"] += 1
                overall["hits_auto_only"] += 1
            else:
                overall["misses_conservative"] += 1
                if is_abstain:
                    overall["abstain_positives"] += 1
                else:
                    overall["misses_auto_only"] += 1
            if not is_abstain:
                overall["auto_positives"] += 1
            for t in CORE7:
                if t in gt:
                    per_type[t]["support_total"] += 1
                    per_type[t]["support_yes" if st == "yes" else "support_partial"] += 1
                    if t in pt and not is_abstain:
                        per_type[t]["tp"] += 1
                    else:
                        per_type[t]["fn"] += 1
                        if is_abstain:
                            per_type[t]["abstain_on_positive"] += 1
                elif t in pt and not is_abstain:
                    per_type[t]["fp"] += 1
                elif not is_abstain:
                    per_type[t]["tn"] += 1
            if not is_abstain:
                for t in GAP_TYPES:
                    if t in pt:
                        gap_violations.append({"sample_id": sid, "risk_type": t, "gold_status": st})
        else:  # gold no
            overall["negatives_total"] += 1
            if is_abstain:
                overall["abstain_negatives"] += 1
            elif pt:
                overall["auto_false_positive_samples"] += 1
            for t in CORE7:
                if t in pt and not is_abstain:
                    per_type[t]["fp"] += 1
                elif not is_abstain:
                    per_type[t]["tn"] += 1
            if not is_abstain:
                for t in GAP_TYPES:
                    if t in pt:
                        gap_violations.append({"sample_id": sid, "risk_type": t, "gold_status": st})

    for t in GAP_TYPES:
        if t in per_type:
            per_type[t]["evaluated"] = False
            per_type[t]["note"] = "coverage gap -> abstain/human; excluded from acceptance claims"
    for t, m in per_type.items():
        tp, fn, fp = m["tp"], m["fn"], m["fp"]
        m["recall_broad"] = None if (tp + fn) == 0 else round(tp / (tp + fn), 4)
        m["precision_broad"] = None if (tp + fp) == 0 else round(tp / (tp + fp), 4)
        m["insufficient_support"] = bool(m["support_total"] < MIN_SUPPORT)

    pos = overall["positives_total"]
    neg = overall["negatives_total"]
    overall["miss_rate_conservative"] = None if pos == 0 else round(overall["misses_conservative"] / pos, 4)
    overall["miss_rate_auto_only"] = None if overall["auto_positives"] == 0 else round(overall["misses_auto_only"] / overall["auto_positives"], 4)
    overall["hit_rate_conservative"] = None if pos == 0 else round(overall["hits_conservative"] / pos, 4)
    overall["fp_rate"] = None if neg == 0 else round(overall["auto_false_positive_samples"] / neg, 4)
    overall["fp_rate_auto_only"] = overall["fp_rate"]

    support_warning = {
        "min_support": MIN_SUPPORT,
        "types_below_min_support": sorted([t for t, m in per_type.items() if m["support_total"] and m["insufficient_support"]]),
    }
    unknown_pred_types = sorted({t for p in preds.values() for t in p["types"]} - set(CORE7))
    gap_ok = len(gap_violations) == 0

    result: Dict[str, Any] = {
        "schema": "risk-benchmark-r887-score-v1",
        "n_gold": len(gold),
        "n_predictions": len(preds),
        "unknown_sample_ids": unknown,
        "missing_sample_ids": missing,
        "overall": overall,
        "per_type": per_type,
        "gap_type_auto_violations": gap_violations,
        "gap_type_guard_ok": gap_ok,
        "support_warning": support_warning,
        "unknown_predicted_types": unknown_pred_types,
        # 扁平别名（UI / 报告直接用）
        "n": len(gold),
        "miss_rate": overall["miss_rate_conservative"],
        "miss_rate_conservative": overall["miss_rate_conservative"],
        "miss_rate_auto_only": overall["miss_rate_auto_only"],
        "hit_rate_conservative": overall["hit_rate_conservative"],
        "hits_conservative": overall["hits_conservative"],
        "misses_conservative": overall["misses_conservative"],
        "positives_total": overall["positives_total"],
        "auto_false_positive_samples": overall["auto_false_positive_samples"],
        "negatives_total": overall["negatives_total"],
        "fp_rate": overall["fp_rate"],
        "abstain_positives": overall["abstain_positives"],
        "abstain_negatives": overall["abstain_negatives"],
        "notes": [
            "42 AI consensus +29 user adjudications; not human double annotation; internal only; not acceptance by itself.",
            "Coverage-gap types food_or_drink/container_bulging have zero support -> abstain/human only; excluded from acceptance claims.",
            "Small support (flammable_near_heat=3) -> exploratory only; no per-type recall claims with n<5.",
            "mAP@50 NOT computed (risk benchmark has no bbox labels).",
        ],
    }
    return result


# ---------------------------------------------------------------------------
# 延迟 / token 统计（形状对齐 r878）
# ---------------------------------------------------------------------------
def _pct(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    xs = sorted(float(v) for v in values)
    if len(xs) == 1:
        return xs[0]
    pos = q * (len(xs) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    frac = pos - lo
    return xs[lo] * (1.0 - frac) + xs[hi] * frac


def latency_stats(latencies: Sequence[Optional[float]]) -> Dict[str, Any]:
    xs = [float(x) for x in latencies if x is not None and float(x) >= 0]
    if not xs:
        return {"n": 0, "mean_s": None, "p50_s": None, "p95_s": None,
                "max_s": None, "min_s": None, "total_s": 0.0}
    return {
        "n": len(xs),
        "mean_s": round(statistics.fmean(xs), 3),
        "p50_s": round(_pct(xs, 0.50), 3),
        "p95_s": round(_pct(xs, 0.95), 3),
        "max_s": round(max(xs), 3),
        "min_s": round(min(xs), 3),
        "total_s": round(sum(xs), 3),
    }


# ---------------------------------------------------------------------------
# 运行器
# ---------------------------------------------------------------------------
def run_risk_benchmark(llm_call: Callable[[str, str], Dict[str, Any]],
                       items: Any = None,
                       prompt: str = RISK_PROMPT,
                       workers: int = 1,
                       *,
                       model_name: str = "",
                       on_progress: Optional[Callable[[int, int, Dict[str, Any]], None]] = None,
                       keep_items: bool = True,
                       root: Optional[str | Path] = None,
                       budget_guard: Optional[Callable[[], Optional[str]]] = None) -> Dict[str, Any]:
    """对 71 条基准逐图调模型 → 解析 → 按 r817 口径评分 + 延迟/token 统计。

    ``llm_call(image_path, prompt) -> {"text","usage","latency_s","error"}``；
    ``image_path`` 是解析后的绝对路径（benchmark.json 里存仓库根相对路径）。
    ``items`` 为空时自动 load_benchmark；也接受 benchmark 文档。不修改入参。
    """
    base = Path(root) if root is not None else ROOT
    bench_meta: Dict[str, Any]
    if items is None:
        doc = load_benchmark(root=base)
        work_items = list(doc["items"])
        bench_meta = {k: doc.get(k) for k in
                      ("schema", "name", "source_manifest", "source_manifest_sha256",
                       "n_images", "gold_status_counts", "gold_type_counts")}
        bench_meta["source"] = "data/benchmark_risk_r785/benchmark.json"
    elif isinstance(items, Mapping) and "items" in items:
        work_items = list(items["items"])
        bench_meta = {"source": "caller_doc", "n_loaded": len(work_items)}
    else:
        work_items = list(items)
        bench_meta = {"source": "caller", "n_loaded": len(work_items)}
    if not work_items:
        raise ValueError("items is empty")

    if not model_name:
        model_name = getattr(llm_call, "model", "") or "injected_llm"
    w = max(1, min(int(workers), 64))
    total = len(work_items)
    records: List[Dict[str, Any]] = [{} for _ in range(total)]

    def _one(idx: int) -> None:
        it = work_items[idx]
        sid = str(it.get("sample_id") or it.get("sid") or f"item_{idx}")
        img = it.get("image") or it.get("image_path") or it.get("path") or ""
        if not img:
            img_abs = ""
        elif os.path.isabs(str(img)):
            img_abs = str(img)
        else:
            img_abs = str((base / str(img)).resolve())
        blocked = None
        if budget_guard is not None:
            try:
                blocked = budget_guard()
            except Exception as err:  # noqa: BLE001 - 预算检查失败也不能放任继续花钱
                blocked = f"budget_check_error: {type(err).__name__}: {err}"
        t0 = time.perf_counter()
        if blocked:
            # r896 CT-01：每个 worker 取下一张、真正发请求之前先过预算门。
            resp = {"text": "", "error": f"budget_exhausted: {blocked}", "latency_s": 0.0}
            wall = 0.0
        else:
            try:
                resp = llm_call(img_abs, prompt) or {}
            except Exception as err:  # noqa: BLE001 - 单张失败不炸整轮
                resp = {"text": "", "error": f"{type(err).__name__}: {err}", "latency_s": None}
            wall = time.perf_counter() - t0
        lat = resp.get("latency_s")
        try:
            lat = float(lat) if lat is not None else wall
        except (TypeError, ValueError):
            lat = wall
        text = resp.get("text") or ""
        parsed = parse_risk_prediction(text)
        usage = resp.get("usage") or {}
        gold_raw = it.get("gold_risk_types", it.get("gold_types"))
        records[idx] = {
            "sample_id": sid,
            "gold_status": it.get("gold_status"),
            "gold_risk_types": _norm_types(gold_raw),
            "latency_s": round(lat, 3),
            "wall_s": round(wall, 3),
            "error": resp.get("error"),
            "text_len": len(text),
            "usage": usage if isinstance(usage, dict) else None,
            "predicted_risk_types": parsed["types"],
            "auto_decision_allowed": parsed["auto_allowed"],
            "prediction_status": parsed["status"],
            "abstain": parsed["abstain"],
            "confidence": parsed["confidence"],
            "evidence": parsed["evidence"],
            "review_needed": parsed["review_needed"],
            "parse_ok": parsed["parse_ok"],
            "parse_error": parsed["parse_error"],
            "raw_text": text if not parsed["parse_ok"] else None,
            "budget_blocked": bool(blocked) or
                              ("budget_exhausted" in str(resp.get("error") or "").lower()) or
                              ("BudgetExhausted" in str(resp.get("error") or "")),
        }
        if on_progress:
            try:
                on_progress(idx + 1, total, records[idx])
            except Exception:  # noqa: BLE001 - 进度回调失败不影响评测
                pass

    t_start = time.perf_counter()
    if w <= 1:
        for i in range(total):
            _one(i)
    else:
        with ThreadPoolExecutor(max_workers=w) as pool:
            list(pool.map(_one, range(total)))
    wall_s = time.perf_counter() - t_start
    budget_blocked = [r for r in records if r.get("budget_blocked")]

    score = score_risk(work_items, records)

    ok = [r for r in records if not r.get("error")]
    latencies = [r["latency_s"] for r in ok if r.get("latency_s") is not None]
    all_latencies = [r["latency_s"] for r in records if r.get("latency_s") is not None]
    lat_stats = latency_stats(latencies)

    tk_in = tk_out = tk_total_only = 0
    n_with_usage = 0
    # r896 MB-04：带 error 的响应也可能已计费并带回 usage，token 统计不能只取 ok。
    for r in records:
        u = r.get("usage") or {}
        if not isinstance(u, dict) or not u:
            continue
        n_with_usage += 1
        _p = int(u.get("prompt_tokens") or u.get("input_tokens") or 0)
        _c = int(u.get("completion_tokens") or u.get("output_tokens") or 0)
        tk_in += _p
        tk_out += _c
        if _p + _c == 0:
            # R11-EVAL-04：total-only usage 不能丢（之前 1000 token 报成 0）
            tk_total_only += int(u.get("total_tokens") or 0)
    tk_total = tk_in + tk_out + tk_total_only
    tokens = {
        "prompt_tokens": tk_in, "completion_tokens": tk_out,
        "total_tokens": tk_total, "total_only_tokens": tk_total_only,
        "n_with_usage": n_with_usage,
        "n_images": total,
        "per_image_tokens": (round(tk_total / n_with_usage, 1)
                             if n_with_usage else (round(tk_total / total, 1) if total else None)),
        "note": "provider 没回 usage 时这里为 0，实际 token 以账单为准",
    }

    parse_ok_n = sum(1 for r in records if r.get("parse_ok"))
    failed_requests = total - len(ok)
    abstain_total = sum(1 for r in records if r.get("abstain"))
    pred_positive_samples = sum(1 for r in records
                                if (not r.get("abstain")) and r.get("predicted_risk_types"))
    accuracy = {
        "positives_total": score["positives_total"],
        "hits_conservative": score["hits_conservative"],
        "misses_conservative": score["misses_conservative"],
        "miss_rate_conservative": score["miss_rate_conservative"],
        "miss_rate": score["miss_rate"],
        "miss_rate_auto_only": score["miss_rate_auto_only"],
        "hit_rate_conservative": score["hit_rate_conservative"],
        "negatives_total": score["negatives_total"],
        "auto_false_positive_samples": score["auto_false_positive_samples"],
        "fp_rate": score["fp_rate"],
        "abstain_positives": score["abstain_positives"],
        "abstain_negatives": score["abstain_negatives"],
        "abstain_total": abstain_total,
        "predicted_positive_samples": pred_positive_samples,
        "gap_type_guard_ok": score["gap_type_guard_ok"],
    }

    out: Dict[str, Any] = {
        "schema": "risk-benchmark-r887-run-v1",
        "dataset": describe_dataset(),
        "bench": bench_meta,
        "model": model_name,
        "prompt": {"version": PROMPT_VERSION,
                   "sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                   "chars": len(prompt)},
        "workers_used": w,
        "n": total,
        "n_images": total,
        "wall_s": round(wall_s, 2),
        "accuracy": accuracy,
        # 扁平字段（UI/报告约定）
        "miss_rate": score["miss_rate"],
        "miss_rate_conservative": score["miss_rate_conservative"],
        "miss_rate_auto_only": score["miss_rate_auto_only"],
        "hit_rate_conservative": score["hit_rate_conservative"],
        "hits_conservative": score["hits_conservative"],
        "misses_conservative": score["misses_conservative"],
        "positives_total": score["positives_total"],
        "auto_false_positive_samples": score["auto_false_positive_samples"],
        "negatives_total": score["negatives_total"],
        "fp_rate": score["fp_rate"],
        "abstain_positives": score["abstain_positives"],
        "abstain_negatives": score["abstain_negatives"],
        "overall": score["overall"],
        "per_type": score["per_type"],
        "gap_type_auto_violations": score["gap_type_auto_violations"],
        "gap_type_guard_ok": score["gap_type_guard_ok"],
        "support_warning": score["support_warning"],
        "unknown_predicted_types": score["unknown_predicted_types"],
        "latency": {**lat_stats, "all_requests": latency_stats(all_latencies),
                    "unit": "秒/次（单图单请求）"},
        "tokens": tokens,
        "parse": {"parse_ok": parse_ok_n,
                  "parse_rate": round(parse_ok_n / total, 4) if total else None,
                  "failed_requests": failed_requests,
                  "n_images": total},
        "budget_exhausted": bool(budget_blocked),
        "budget_blocked_calls": len(budget_blocked),
        "budget_exhausted_message": (
            next((str(r.get("error") or "") for r in budget_blocked if r.get("error")), "")
            if budget_blocked else ""),
        "notes": [
            "gold = 42 AI consensus + 29 user adjudications; not independent human double annotation; not acceptance gold.",
            "holdout lineage: evaluation/regression only; NEVER train/fine-tune/tune thresholds on these 71 items.",
            "gap types (food_or_drink, container_bulging) have zero support: auto prediction is a violation, abstain/human only.",
            "parse failure / llm error counts as abstain (conservative): can lower recall, never inflate FP.",
        ],
        "limits": [
            "gold 是 42 条 AI 共识 + 29 条用户裁决，不是独立人工双标，也不是验收金标。",
            "71 张是 holdout 血统：禁止训练/微调/阈值调参；同集反复评测只算回溯诊断。",
            "food_or_drink / container_bulging 支持为 0（gap）：只允许 abstain/人审，自动预测即违规。",
            "flammable_near_heat 支持 3（<5）：per-type 仅探索性，不单独下结论。",
            "llm_call 异常/JSON 解析失败按 abstain 计（保守），会计入阳性漏报；原始响应保留在 items[].raw_text/parse_error。",
            "workers 只影响吞吐/延迟，不影响评分。",
            "默认 prompt 是 benchmark mini 版（自包含），不是 r817 的 v3.1 原文；要对齐 r817 数字请显式传入 v3.1 prompt。",
        ],
    }
    if keep_items:
        out["items"] = records
    return out


__all__ = [
    "ROOT", "BENCH_DIR", "BENCH_JSON", "DATASET_ID", "DATASET_NAME", "DATASET_TASK",
    "N_TOTAL", "MAX_WORKERS_UI", "MIN_SUPPORT", "CORE7", "GAP_TYPES", "SCORED4",
    "RISK_PROMPT", "DEFAULT_RISK_PROMPT", "PROMPT_VERSION",
    "describe_dataset", "load_benchmark", "extract_json", "parse_risk_prediction",
    "score_risk", "latency_stats", "run_risk_benchmark",
]

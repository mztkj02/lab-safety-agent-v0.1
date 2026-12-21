"""评测模块。

支持：
- 多标签样本（一个样本可同时包含多种风险）
- per-class 与 macro / micro 的 Precision / Recall / F1
- 混淆对统计（把 A 误判成 B 的次数）
- “证据不足时是否正确输出不确定”的弃权率统计
- 白名单外类型、分析失败、样本级/条件风险漏报率
- 多组结果横向对比（基础版 / 多 Agent 版 / 自进化版 / 消融实验）

用法：
    python src/evaluate.py --labels data/web_labels_test.csv --reports reports/run_base reports/run_multi \
        --names 基础版 多Agent版 --out-md reports/eval.md
"""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:  # 既支持 python src/evaluate.py，也支持 import src.evaluate
    from .risk_registry import (
        RISK_TYPE_WHITELIST,
        SENSOR_FUSION_RISK_TYPES,
        VISUAL_RISK_TYPES,
    )
except ImportError:  # pragma: no cover - 取决于调用方的导入路径
    from risk_registry import (
        RISK_TYPE_WHITELIST,
        SENSOR_FUSION_RISK_TYPES,
        VISUAL_RISK_TYPES,
    )

NORMAL = "normal"
ABSTAIN = "abstain"
INVALID_PREDICTION = "invalid_prediction"
#: 兼容旧调用方；统一定义已迁移到 risk_registry。
RISK_TYPES = VISUAL_RISK_TYPES
#: 计入“系统给出了风险结论”的状态
POSITIVE_STATUSES = {"confirmed", "simulated", "analyzed"}
#: 计入“系统主动弃权”的状态
ABSTAIN_STATUSES = {"uncertain"}
#: 报告中允许出现的全部风险状态；未知状态必须显式失败，不能静默丢弃。
KNOWN_STATUSES = POSITIVE_STATUSES | ABSTAIN_STATUSES | {"candidate", "warning", "rejected"}


# ------------------------------------------------------------------ 数据读取


#: Web 端历史报告的时间戳前缀，如 20261129_150000_
_TIMESTAMP_PREFIX = re.compile(r"^\d{8}_\d{6}_")


def normalize_sample_id(raw: str) -> str:
    """把标注里的 sample_id 与报告里的 sample_id 归一到同一形式。

    背景：`scripts/build_web_dataset.py` 曾给 Pexels 样本加 `web_` 前缀
    （如 `web_8851786`），而流水线用 `input_path.stem` 作 sample_id，
    报告里是没有前缀的 `8851786`。两边对不上时，评测会把该样本当成
    「没有预测」——真值是 normal 就白算一次正确，真值是风险就白算一次漏报，
    指标整体失真（实测有 18/43 张受影响）。

    这里统一去掉 `web_` 前缀。只动 ID，不动划分，也不重跑模型。

    另外 Web 端早前把 `sample_id` 存成 `20261129_150000_<文件名>`（时间戳前缀），
    而标注只有文件名——这批历史报告同样对不上，所以顺带剥掉 `YYYYMMDD_HHMMSS_`。
    新报告已改为直接用文件名 stem，这里只是兼容旧数据。
    """
    sid = (raw or "").strip()
    if sid.startswith("web_"):
        sid = sid[len("web_"):]
    if _TIMESTAMP_PREFIX.match(sid):
        sid = _TIMESTAMP_PREFIX.sub("", sid, count=1)
    return sid


def load_labels(labels_path: Path) -> Dict[str, Set[str]]:
    """读取标注 CSV。同一 sample_id 出现多行即视为多标签样本。"""
    labels: Dict[str, Set[str]] = defaultdict(set)
    with labels_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sample_id = normalize_sample_id(row.get("sample_id") or "")
            risk_type = (row.get("risk_type") or NORMAL).strip() or NORMAL
            if sample_id:
                labels[sample_id].add(risk_type)
    return dict(labels)


def _iter_report_files(reports_dir: Path):
    """报告可能平铺，也可能一层层按会话建子目录（Web 端 reports/sessions/<id>/）。

    早期只用 `glob("*_report.json")`，导致 Web 端评测一个报告都读不到、
     「全部样本都被判成没预测」，指标恒等于全漏报。这里改成递归；
     同一个 sample_id 出现多份时直接报错，避免静默覆盖。
    """
    reports_dir = Path(reports_dir)
    if not reports_dir.exists():
        return []
    return sorted(reports_dir.rglob("*_report.json"))


def _iter_report_data(reports_dir: Path):
    """Yield report data with normalized, unique sample IDs for all loaders."""
    seen: Dict[str, Path] = {}
    for path in _iter_report_files(reports_dir):
        data = json.loads(path.read_text(encoding="utf-8"))
        sample_id = normalize_sample_id(
            data.get("sample_id") or path.stem.replace("_report", "")
        )
        if sample_id in seen:
            raise ValueError(f"重复 sample_id={sample_id!r}: {seen[sample_id]} 与 {path}")
        seen[sample_id] = path
        yield path, data, sample_id


def load_predictions(reports_dir: Path) -> Dict[str, Dict[str, Any]]:
    """从报告目录读取预测。返回 sample_id -> {positive, abstain, rejected, invalid, failed}。"""
    predictions: Dict[str, Dict[str, Any]] = {}
    for path, data, sample_id in _iter_report_data(reports_dir):
        positive, abstain, rejected, invalid, warning = set(), set(), set(), set(), set()
        for finding in data.get("findings", []):
            status = str(finding.get("status") or "").strip()
            risk_type = (finding.get("risk_type") or "").strip()
            if not risk_type:
                continue
            if status not in KNOWN_STATUSES:
                raise ValueError(
                    f"{path}: sample_id={sample_id!r} 未知风险状态 {status!r}"
                    f"（risk_type={risk_type!r}）"
                )
            if status == "rejected":
                # 复核驳回的条目已经不算系统预测：即使 risk_type 有拼写错误，
                # 也只进 rejected 计数，不能当 invalid prediction / 样本级误报。
                rejected.add(risk_type)
                continue
            if risk_type not in RISK_TYPE_WHITELIST:
                invalid.add(risk_type)
                continue
            if status in POSITIVE_STATUSES:
                positive.add(risk_type)
            elif status == "warning":
                warning.add(risk_type)
            elif status in ABSTAIN_STATUSES:
                abstain.add(risk_type)
        predictions[sample_id] = {
            "positive": positive,
            "abstain": abstain,
            "rejected": rejected,
            "warning": warning,
            "invalid": invalid,
            # 分析彻底失败的样本：模型没跑成，它的「无风险」不是结论。
            # 评测仍纳入样本分母；风险样本按漏报计，另报 failure_rate。
            "failed": bool(data.get("analysis_errors")),
        }
    return predictions


def load_costs(reports_dir: Path) -> Dict[str, Dict[str, float]]:
    """读取每个样本的处理耗时与调用成本，用于成本对比。"""
    costs: Dict[str, Dict[str, float]] = {}
    for _path, data, sample_id in _iter_report_data(reports_dir):
        costs[sample_id] = {
            "duration_ms": float(data.get("duration_ms") or 0),
            "model_calls": float(data.get("model_calls") or 0),
            "tool_calls": float(data.get("tool_calls") or 0),
        }
    return costs


# ------------------------------------------------------------------ 指标计算


def _clean_types(values: Any) -> Set[str]:
    return {str(value).strip() for value in (values or ()) if str(value or "").strip()}


def _prediction_sets(pred_all: Optional[Dict[str, Any]]) -> Tuple[Set[str], Set[str], Set[str], Set[str]]:
    """返回合法的 positive/abstain、原始 rejected（驳回不是预测），以及独立的无效预测集合。"""
    pred = pred_all or {}
    positive = _clean_types(pred.get("positive"))
    abstain = _clean_types(pred.get("abstain"))
    rejected = _clean_types(pred.get("rejected"))
    invalid = _clean_types(pred.get("invalid"))
    # rejected 是复核后的否决记录，不参与“无效预测/误报”口径；其中的 risk_type
    # 可能是拼写错误，但驳回本身说明系统没有把它当结论输出。
    invalid |= (positive | abstain) - RISK_TYPE_WHITELIST
    return (
        positive & RISK_TYPE_WHITELIST,
        abstain & RISK_TYPE_WHITELIST,
        rejected,
        invalid,
    )


def _true_risks(true_set: Set[str]) -> Set[str]:
    risks = set(true_set) - {NORMAL, ABSTAIN}
    unknown = risks - RISK_TYPE_WHITELIST
    if unknown:
        raise ValueError(f"标注包含白名单外的风险类型，不能静默创建评测类别：{sorted(unknown)}")
    return risks


def _class_counts(
    labels: Dict[str, Set[str]],
    predictions: Dict[str, Dict[str, Any]],
    sample_ids: List[str],
) -> Tuple[Counter, Counter, Counter]:
    """按同一套失败/白名单规则计数，供 bootstrap 复用。"""
    tp, fp, fn = Counter(), Counter(), Counter()
    for sample_id in sample_ids:
        if labels[sample_id] == {ABSTAIN}:
            continue
        true_risks = _true_risks(labels[sample_id])
        pred_all = predictions.get(sample_id)
        if pred_all is None or pred_all.get("failed"):
            positive = set()
        else:
            positive, _, _, _ = _prediction_sets(pred_all)
        for risk_type in true_risks:
            if risk_type in positive:
                tp[risk_type] += 1
            else:
                fn[risk_type] += 1
        for risk_type in positive - true_risks:
            fp[risk_type] += 1
    return tp, fp, fn


def _macro_f1_from_counts(tp: Counter, fp: Counter, fn: Counter, classes: List[str]) -> float:
    scores = []
    for risk_type in classes:
        p = _div(tp[risk_type], tp[risk_type] + fp[risk_type])
        r = _div(tp[risk_type], tp[risk_type] + fn[risk_type])
        scores.append(_f1(p, r))
    return _mean(scores)


def evaluate_run(
    labels: Dict[str, Set[str]],
    predictions: Dict[str, Dict[str, Any]],
    costs: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    tp, fp, fn = Counter(), Counter(), Counter()
    confusion: Counter = Counter()
    abstained_samples = 0
    missed_samples: Set[str] = set()
    false_positive_samples: Set[str] = set()
    failed_samples: List[str] = []
    missing_samples: List[str] = []
    invalid_samples: Set[str] = set()
    invalid_types: Set[str] = set()
    invalid_prediction_count = 0
    rejected_total = 0
    normal_samples = 0
    analyzed_normal_samples = 0
    risk_samples = 0
    failed_risk_samples = 0
    failed_normal_samples = 0
    fp_on_normal = 0
    abstain_label_ids: List[str] = []
    abstain_label_positive_samples = 0
    abstain_label_positive_count = 0
    abstain_label_invalid_samples = 0
    warning_samples = 0
    alert_samples = 0
    normal_alert_samples = 0

    total_samples = len(labels)
    abstain_label_samples = sum(1 for true_set in labels.values() if true_set == {ABSTAIN})
    evaluated_samples = total_samples - abstain_label_samples
    for sample_id, true_set in labels.items():
        if true_set == {ABSTAIN}:
            pred_all = predictions.get(sample_id)
            positive, _, _, invalid = _prediction_sets(pred_all)
            abstain_label_ids.append(sample_id)
            abstain_label_positive_samples += bool(positive)
            abstain_label_positive_count += len(positive)
            abstain_label_invalid_samples += bool(invalid)
            continue
        true_risks = _true_risks(true_set)
        pred_all = predictions.get(sample_id)
        positive, abstain, rejected, invalid = _prediction_sets(pred_all)
        missing = pred_all is None
        failed = missing or bool(pred_all and pred_all.get("failed"))
        if missing:
            missing_samples.append(sample_id)

        if true_risks:
            risk_samples += 1
        else:
            normal_samples += 1

        if failed:
            failed_samples.append(sample_id)
            if true_risks:
                failed_risk_samples += 1
                # 失败或缺失不是正常结论：风险样本仍按漏报进入 FN 和样本漏报率。
                for risk_type in true_risks:
                    fn[risk_type] += 1
                missed_samples.add(sample_id)
            else:
                failed_normal_samples += 1
            continue

        if not true_risks:
            analyzed_normal_samples += 1
        rejected_total += len(rejected)
        if pred_all and pred_all.get("warning"):
            warning_samples += 1
        invalid_prediction_count += len(invalid)
        if invalid:
            invalid_samples.add(sample_id)
            invalid_types |= invalid
        if not positive and not (pred_all and pred_all.get("warning")) and abstain:
            abstained_samples += 1
        if positive or (pred_all and pred_all.get("warning")):
            alert_samples += 1
            if not true_risks:
                normal_alert_samples += 1

        # 白名单外类型计样本级误报，但不进入 per-class/Macro/Micro 的类别 FP。
        has_false_positive = bool((positive - true_risks) or invalid)
        if has_false_positive:
            false_positive_samples.add(sample_id)
            if not true_risks:
                fp_on_normal += 1

        for risk_type in true_risks:
            if risk_type in positive:
                tp[risk_type] += 1
            else:
                fn[risk_type] += 1
                missed_samples.add(sample_id)
                wrong = positive - true_risks
                if invalid:
                    wrong = wrong | {INVALID_PREDICTION}
                for wrong_type in wrong:
                    confusion[f"{risk_type} -> {wrong_type}"] += 1

        for risk_type in positive - true_risks:
            fp[risk_type] += 1

    # per-class/Macro 只覆盖有金标准支持的类别；合法但无标签的预测仍计 Micro FP。
    classes = sorted((set(tp) | set(fn)) & RISK_TYPE_WHITELIST)
    per_class = []
    for risk_type in classes:
        p = _div(tp[risk_type], tp[risk_type] + fp[risk_type])
        r = _div(tp[risk_type], tp[risk_type] + fn[risk_type])
        per_class.append({
            "risk_type": risk_type,
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(_f1(p, r), 4),
            "support": tp[risk_type] + fn[risk_type],
            "tp": tp[risk_type],
            "fp": fp[risk_type],
            "fn": fn[risk_type],
        })

    macro_p = _mean([
        _div(tp[risk_type], tp[risk_type] + fp[risk_type]) for risk_type in classes
    ])
    macro_r = _mean([
        _div(tp[risk_type], tp[risk_type] + fn[risk_type]) for risk_type in classes
    ])
    macro_f1 = _macro_f1_from_counts(tp, fp, fn, classes)

    total_tp = sum(tp.values())
    total_fp = sum(fp.values())
    total_fn = sum(fn.values())
    micro_p = _div(total_tp, total_tp + total_fp)
    micro_r = _div(total_tp, total_tp + total_fn)
    analyzed_samples = evaluated_samples - len(failed_samples)
    sample_miss_rate = _div(len(missed_samples), risk_samples)
    conditional_recall = _div(total_tp, total_tp + total_fn)
    conditional_miss_rate = _div(total_fn, total_tp + total_fn)
    normal_fp_rate = _div(fp_on_normal, normal_samples)

    # 成本仍只汇总成功分析的样本；失败成本单列在原始报告中，不混入成功样本均值。
    cost_scope = {
        sid for sid in labels
        if labels[sid] != {ABSTAIN}
        if predictions.get(sid) is not None and not predictions[sid].get("failed")
    }
    cost_block = _summarize_costs(costs, cost_scope)

    return {
        "sample_count": total_samples,
        "evaluated_samples": evaluated_samples,
        "abstain_label_samples": abstain_label_samples,
        "abstain_label_ids": sorted(abstain_label_ids),
        "abstain_label_positive_samples": abstain_label_positive_samples,
        "abstain_label_positive_count": abstain_label_positive_count,
        "abstain_label_invalid_samples": abstain_label_invalid_samples,
        "analyzed_samples": analyzed_samples,
        "predicted_samples": len(predictions),
        "failed_samples": len(failed_samples),
        "failed_sample_ids": sorted(failed_samples),
        "missing_samples": len(missing_samples),
        "missing_sample_ids": sorted(missing_samples),
        "missing_rate": round(_div(len(missing_samples), evaluated_samples), 4),
        "failed_risk_samples": failed_risk_samples,
        "failed_normal_samples": failed_normal_samples,
        "failure_rate": round(_div(len(failed_samples), evaluated_samples), 4),
        "risk_samples": risk_samples,
        "normal_samples": normal_samples,
        "analyzed_normal_samples": analyzed_normal_samples,
        "per_class": per_class,
        "macro": {"precision": round(macro_p, 4), "recall": round(macro_r, 4), "f1": round(macro_f1, 4)},
        "micro": {"precision": round(micro_p, 4), "recall": round(micro_r, 4), "f1": round(_f1(micro_p, micro_r), 4)},
        "totals": {"tp": total_tp, "fp": total_fp, "fn": total_fn},
        "false_positive_samples": len(false_positive_samples),
        "missed_samples": len(missed_samples),
        "false_positive_rate": round(normal_fp_rate, 4),
        "false_positive_rate_on_normal": round(normal_fp_rate, 4),
        "false_positive_rate_on_analyzed_normal": round(_div(fp_on_normal, analyzed_normal_samples), 4),
        "rejected_findings": rejected_total,
        "sample_miss_rate": round(sample_miss_rate, 4),
        # 兼容旧字段名，但分母已改为风险样本数，不再包含正常图。
        "miss_rate": round(sample_miss_rate, 4),
        "risk_conditional_recall": round(conditional_recall, 4),
        "risk_conditional_miss_rate": round(conditional_miss_rate, 4),
        "invalid_prediction_count": invalid_prediction_count,
        "invalid_prediction_samples": len(invalid_samples),
        "invalid_prediction_types": sorted(invalid_types),
        "invalid_prediction_rate": round(_div(len(invalid_samples), evaluated_samples), 4),
        "abstain_samples": abstained_samples,
        "abstain_rate": round(_div(abstained_samples, analyzed_samples), 4),
        "warning_samples": warning_samples,
        "warning_rate": round(_div(warning_samples, analyzed_samples), 4),
        "alert_samples": alert_samples,
        "alert_rate": round(_div(alert_samples, analyzed_samples), 4),
        "normal_alert_samples": normal_alert_samples,
        "normal_any_alert_rate": round(_div(normal_alert_samples, normal_samples), 4),
        "confusions": [{"pair": k, "count": v} for k, v in confusion.most_common()],
        "cost": cost_block,
        "evaluation_level": "sample",
        "event_level_available": False,
        "event_level": None,
        # 每类测试支持数只有 3~5 个，单样本翻转就能让该类 recall 变动 25~33 个百分点，
        # 所以 macro F1 必须给区间而不是只给一个点估计。
        "bootstrap": bootstrap_macro_f1(labels, predictions),
    }



# ------------------------------------------------------------------ 置信区间


def bootstrap_macro_f1(
    labels: Dict[str, Set[str]],
    predictions: Dict[str, Dict[str, Any]],
    n_boot: int = 500,
    seed: int = 20261129,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """对样本做有放回重采样，给 macro F1 一个 95% 区间。

    失败样本与点估计使用同一口径：风险失败计入 FN；无效类型不进入类别集合。
    类别集合固定为有金标准支持的白名单类别，避免合法但无标签的预测制造 per-class 指标，
    也避免某个类别在某次重采样中消失后改变 Macro 分母。固定随机种子，保证结果可复现。
    """
    sample_ids = [sid for sid, true_set in labels.items() if true_set != {ABSTAIN}]
    if not sample_ids:
        return {}

    class_set: Set[str] = set()
    for sample_id in sample_ids:
        class_set |= _true_risks(labels[sample_id])
    classes = sorted(class_set & RISK_TYPE_WHITELIST)
    if not classes:
        return {}

    def macro_f1_for(ids: List[str]) -> float:
        tp, fp, fn = _class_counts(labels, predictions, ids)
        return _macro_f1_from_counts(tp, fp, fn, classes)

    import random

    rng = random.Random(seed)
    values = []
    for _ in range(n_boot):
        resample = [rng.choice(sample_ids) for _ in sample_ids]
        values.append(macro_f1_for(resample))
    values.sort()
    low_idx = int(n_boot * (alpha / 2))
    high_idx = min(int(n_boot * (1 - alpha / 2)), n_boot - 1)
    point = macro_f1_for(sample_ids)
    return {
        "macro_f1": round(point, 4),
        "ci_low": round(values[low_idx], 4),
        "ci_high": round(values[high_idx], 4),
        "n_boot": n_boot,
        "seed": seed,
    }


def _summarize_costs(
    costs: Optional[Dict[str, Dict[str, float]]],
    sample_ids: Optional[Set[str]] = None,
) -> Dict[str, float]:
    """按样本集合汇总成本。

    `sample_ids` 给出时只统计这批样本；评测传入的是成功分析样本，失败成本不混入均值。
    """
    if not costs:
        return {}
    scope = {k: v for k, v in costs.items() if sample_ids is None or k in sample_ids}
    n = len(scope)
    if not n:
        return {}
    return {
        "avg_duration_ms": round(sum(c["duration_ms"] for c in scope.values()) / n, 1),
        "avg_model_calls": round(sum(c["model_calls"] for c in scope.values()) / n, 2),
        "avg_tool_calls": round(sum(c["tool_calls"] for c in scope.values()) / n, 2),
        "total_model_calls": int(sum(c["model_calls"] for c in scope.values())),
        "total_tool_calls": int(sum(c["tool_calls"] for c in scope.values())),
        "cost_sample_count": n,
    }


def _div(a: float, b: float) -> float:
    return a / b if b else 0.0


def _f1(p: float, r: float) -> float:
    return 2 * p * r / (p + r) if (p + r) else 0.0


def _mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


# ------------------------------------------------------------------ 输出


def render_markdown(runs: List[Tuple[str, Path, Dict[str, Any]]]) -> str:
    lines = ["# 评测结果", "", "## 总体对比", ""]
    lines.append("| 实验组 | 样本数 | 分析失败 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 样本漏报率 | 条件漏报率 | 正常误报率 | 无效预测 | 弃权率 | Warning率 | Alert率 | Normal任意Alert率 | 不可判定标签 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, _, m in runs:
        failed = m.get("failed_samples", 0)
        failed_txt = f"{failed} ({m.get('failure_rate', 0):.1%})" if failed else "0"
        boot = m.get("bootstrap") or {}
        ci_txt = (f"{boot['ci_low']:.3f}~{boot['ci_high']:.3f}" if boot else "—")
        lines.append(
            f"| {name} | {m['sample_count']} | {failed_txt} | {m['macro']['precision']:.3f} | {m['macro']['recall']:.3f} "
            f"| {m['macro']['f1']:.3f} | {ci_txt} | {m['micro']['f1']:.3f} | {m['sample_miss_rate']:.3f} "
            f"| {m['risk_conditional_miss_rate']:.3f} | {m['false_positive_rate_on_normal']:.3f} "
            f"| {m['invalid_prediction_samples']} | {m['abstain_rate']:.3f} "
            f"| {m['warning_rate']:.3f} | {m['alert_rate']:.3f} | {m['normal_any_alert_rate']:.3f} "
            f"| {m.get('abstain_label_samples', 0)} |"
        )

    if any(m.get("bootstrap") for _, _, m in runs):
        lines.extend([
            "",
            "> **F1 95% CI** 是按样本有放回重采样（固定种子 20261129）得到的区间。",
            "> 重采样包含失败样本，风险失败按 FN 计；无效预测不进入 Macro/Micro 类别。",
            "> 测试集每类只有 3~5 个正样本：**两组区间重叠时，不要声称谁更好**。",
        ])

    if any(m.get("failed_samples") for _, _, m in runs):
        lines.extend([
            "",
            "> **关于「分析失败」**：失败样本仍计入样本分母；风险失败按漏报（FN）计，",
            "> 正常失败单列为失败，不冒充正确正常样本。`failure_rate` 与漏报率同时报告。",
            "> 每组的失败样本编号见 `comparison.json` 的 `failed_sample_ids`。",
        ])

    for name, _, m in runs:
        if m.get("abstain_label_ids"):
            lines.extend([
                "",
                f"> **{name} 不可判定标签**：{', '.join(m['abstain_label_ids'])}；"
                f"其中系统报阳性 {m.get('abstain_label_positive_samples', 0)} 张、"
                f"阳性结论 {m.get('abstain_label_positive_count', 0)} 条。",
            ])

    lines.extend([
        "",
        "> **评测层级**：当前报告与标注没有 track ID，以上均为 sample-level（样本级）指标；",
        "> 不计算、也不声称 event-level（事件级）指标。",
        "> **告警口径**：warning/alert 率分母为成功分析样本；normal_any_alert_rate 分母为全部 normal（含失败/缺失）。",
        "> **无效预测**：白名单外类型计样本级误报，但不进入 Macro/Micro 类别 FP。",
    ])

    if any(m.get("cost") for _, _, m in runs):
        lines.extend(["", "## 处理成本对比", ""])
        lines.append("| 实验组 | 平均耗时 (ms) | 平均模型调用 | 平均工具调用 | 模型调用总数 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for name, _, m in runs:
            c = m.get("cost") or {}
            lines.append(
                f"| {name} | {c.get('avg_duration_ms', '—')} | {c.get('avg_model_calls', '—')} "
                f"| {c.get('avg_tool_calls', '—')} | {c.get('total_model_calls', '—')} |"
            )

    for name, _, m in runs:
        lines.extend(["", f"## {name} — 分类别指标", ""])
        lines.append("| 风险类型 | Precision | Recall | F1 | 支持数 | TP | FP | FN |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for c in m["per_class"]:
            lines.append(
                f"| {c['risk_type']} | {c['precision']:.3f} | {c['recall']:.3f} | {c['f1']:.3f} "
                f"| {c['support']} | {c['tp']} | {c['fp']} | {c['fn']} |"
            )
        if m["confusions"]:
            lines.extend(["", "主要混淆对：", ""])
            for row in m["confusions"][:8]:
                lines.append(f"- `{row['pair']}` × {row['count']}")

    lines.append("")
    return "\n".join(lines)


def render_console(runs: List[Tuple[str, Path, Dict[str, Any]]]) -> str:
    out = []
    for name, _, m in runs:
        out.append(f"=== {name} ===")
        out.append(f"samples={m['sample_count']} analyzed={m['analyzed_samples']} predicted={m['predicted_samples']} level={m['evaluation_level']}")
        out.append(
            f"failed={m['failed_samples']} ({m['failure_rate']:.1%}) invalid={m['invalid_prediction_samples']}"
        )
        out.append(
            f"macro  P={m['macro']['precision']:.3f} R={m['macro']['recall']:.3f} F1={m['macro']['f1']:.3f}"
            f" | micro F1={m['micro']['f1']:.3f}"
        )
        out.append(
            f"样本漏报率={m['sample_miss_rate']:.3f} 条件漏报率={m['risk_conditional_miss_rate']:.3f} "
            f"条件召回率={m['risk_conditional_recall']:.3f} 正常误报率={m['false_positive_rate_on_normal']:.3f} "
            f"弃权率={m['abstain_rate']:.3f}"
        )
        out.append(
            f"warning={m['warning_samples']} ({m['warning_rate']:.1%}) "
            f"alert={m['alert_samples']} ({m['alert_rate']:.1%}) "
            f"normal_any_alert={m['normal_alert_samples']} ({m['normal_any_alert_rate']:.1%})"
        )
        c = m.get("cost") or {}
        if c:
            out.append(
                f"成本：平均耗时 {c.get('avg_duration_ms')} ms｜平均模型调用 {c.get('avg_model_calls')} 次"
                f"｜平均工具调用 {c.get('avg_tool_calls')} 次"
            )
        for cc in m["per_class"]:
            out.append(
                f"  {cc['risk_type']:<24} P={cc['precision']:.3f} R={cc['recall']:.3f} F1={cc['f1']:.3f} "
                f"(TP={cc['tp']} FP={cc['fp']} FN={cc['fn']})"
            )
        out.append("")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="评测风险识别结果（支持多标签与多组对比）")
    parser.add_argument("--labels", required=True, help="标注 CSV，例如 data/web_labels_test.csv")
    parser.add_argument("--reports", required=True, nargs="+", help="一个或多个报告目录")
    parser.add_argument("--names", default=None, help="与 --reports 对应的实验组名称，逗号分隔")
    parser.add_argument("--out-json", default=None, help="把完整指标写入 JSON")
    parser.add_argument("--out-md", default=None, help="把对比表写入 Markdown")
    args = parser.parse_args()

    if args.names is not None:
        names = [name.strip() for name in args.names.split(",")]
        if len(names) != len(args.reports):
            parser.error("--names 的数量必须与 --reports 相同")
        if any(not name for name in names):
            parser.error("--names 中不能有空名称")
        if len(set(names)) != len(names):
            parser.error("--names 不能有重复名称（会覆盖 out-json 中的结果）")
    else:
        names = [Path(report).name for report in args.reports]
        if len(set(names)) != len(names):
            parser.error("多个 --reports 目录同名，请用 --names 指定唯一实验组名称")

    labels = load_labels(Path(args.labels))

    runs: List[Tuple[str, Path, Dict[str, Any]]] = []
    for idx, reports in enumerate(args.reports):
        reports_dir = Path(reports)
        name = names[idx]
        predictions = load_predictions(reports_dir)
        runs.append((name, reports_dir, evaluate_run(labels, predictions, load_costs(reports_dir))))

    print(render_console(runs))

    if args.out_json:
        payload = {name: metrics for name, _, metrics in runs}
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"指标已写入 {args.out_json}")

    if args.out_md:
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(render_markdown(runs), encoding="utf-8")
        print(f"对比表已写入 {args.out_md}")


if __name__ == "__main__":
    main()

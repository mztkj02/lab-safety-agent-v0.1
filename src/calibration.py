"""置信度校准与统计检验（Calibration & Statistical Testing）。

用途：
1. 评估端到端风险的"置信度"是否可信：ECE / MCE / Brier / 可靠性图 / 风险-覆盖率曲线（AURC）；
2. 比较两个系统/两次运行是否有统计显著差异：McNemar 精确检验、配对 bootstrap（Macro F1 / 准确率差）；
3. 为自进化闸门提供统计依据：新版本是否"真的"优于旧版本，而非 43 条样本上的随机波动。

纯标准库 + numpy 实现，不引入 scipy/statsmodels 依赖（离线环境可控）。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from evaluate import ABSTAIN, load_labels, normalize_sample_id, _iter_report_data  # noqa: E402

RISK_TYPES: Tuple[str, ...] = (
    "flammable_near_heat",
    "food_or_drink",
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction",
    # R2-SEVAL-02：补齐当前 7 类视觉风险，否则这两类逐类指标静默缺失
    "packaging_damage",
    "container_bulging",
)


# --------------------------------------------------------------------------- #
# 基础指标
# --------------------------------------------------------------------------- #
def expected_calibration_error(y_true: Sequence[float], y_prob: Sequence[float], n_bins: int = 10) -> float:
    """ECE：按置信度分箱，|平均置信度 - 实际正例率| 的加权平均。"""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    if len(yt) == 0:
        return float("nan")
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    total = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (yp >= lo) & (yp < hi if hi < 1.0 else yp <= hi)
        if not mask.any():
            continue
        total += mask.mean() * abs(yt[mask].mean() - yp[mask].mean())
    return float(total)


def maximum_calibration_error(y_true: Sequence[float], y_prob: Sequence[float], n_bins: int = 10) -> float:
    """MCE：最差分箱的校准误差。"""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    if len(yt) == 0:
        return float("nan")
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    worst = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (yp >= lo) & (yp < hi if hi < 1.0 else yp <= hi)
        if not mask.any():
            continue
        worst = max(worst, abs(float(yt[mask].mean()) - float(yp[mask].mean())))
    return float(worst)


def brier_score(y_true: Sequence[float], y_prob: Sequence[float]) -> float:
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    if len(yt) == 0:
        return float("nan")
    return float(np.mean((yp - yt) ** 2))


def reliability_curve(y_true: Sequence[float], y_prob: Sequence[float], n_bins: int = 10) -> List[Dict[str, Any]]:
    """可靠性图数据：每箱 (置信度下界, 样本数, 平均置信度, 实际正例率)。"""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    rows: List[Dict[str, Any]] = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        mask = (yp >= lo) & (yp < hi if hi < 1.0 else yp <= hi)
        rows.append({
            "bin_low": round(float(lo), 2),
            "bin_high": round(float(hi), 2),
            "count": int(mask.sum()),
            "mean_confidence": round(float(yp[mask].mean()), 4) if mask.any() else None,
            "accuracy": round(float(yt[mask].mean()), 4) if mask.any() else None,
        })
    return rows


def risk_coverage_curve(y_true: Sequence[float], y_prob: Sequence[float], n_points: int = 10) -> List[Dict[str, Any]]:
    """选择性预测：按置信度从高到低保留样本，返回 (覆盖率, 准确率, 平均置信度)。"""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    n = len(yt)
    if n == 0:
        return []
    order = np.argsort(-yp, kind="mergesort")
    rows: List[Dict[str, Any]] = []
    steps = sorted({max(1, int(round(n * (i + 1) / n_points))) for i in range(n_points)})
    for k in steps:
        idx = order[:k]
        rows.append({
            "coverage": round(k / n, 3),
            "accuracy": round(float((yt[idx] > 0.5).mean()), 4),
            "mean_confidence": round(float(yp[idx].mean()), 4),
        })
    return rows


def aurc(y_true: Sequence[float], y_prob: Sequence[float]) -> float:
    """AURC：风险-覆盖率曲线下面积（越小越好）。risk = 1 - accuracy。"""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_prob, dtype=np.float64)
    n = len(yt)
    if n == 0:
        return float("nan")
    order = np.argsort(-yp, kind="mergesort")
    risks = []
    correct = 0.0
    for i, idx in enumerate(order, 1):
        correct += 1.0 if yt[idx] > 0.5 else 0.0
        risks.append(1.0 - correct / i)
    # 梯形积分（覆盖率从 1/n 到 1）
    coverage = np.arange(1, n + 1) / n
    return float(np.trapz(np.array(risks), coverage)) if hasattr(np, "trapz") else float(np.trapezoid(np.array(risks), coverage))


# --------------------------------------------------------------------------- #
# 统计检验
# --------------------------------------------------------------------------- #
def _binom_cdf(k: int, n: int) -> float:
    """P(X <= k)，X~Binomial(n, 0.5)，用于精确 McNemar。"""
    total = 0.0
    for i in range(0, k + 1):
        total += math.comb(n, i)
    return total / (2 ** n)


def mcnemar_test(a: Sequence[bool], b: Sequence[bool]) -> Dict[str, Any]:
    """配对 McNemar 精确检验：a/b 为两个系统在每个样本上是否正确（bool）。"""
    if len(a) != len(b):
        raise ValueError(f"mcnemar_test 需要等长配对序列：a={len(a)}, b={len(b)}")
    n = len(a)
    b01 = sum(1 for i in range(n) if not a[i] and b[i])  # A 错 B 对
    b10 = sum(1 for i in range(n) if a[i] and not b[i])  # A 对 B 错
    m = b01 + b10
    if m == 0:
        p = 1.0
    else:
        k = min(b01, b10)
        p = min(1.0, 2.0 * _binom_cdf(k, m))
    return {
        "n": n,
        "a_only_correct": b10,
        "b_only_correct": b01,
        "discordant": m,
        "p_value": round(float(p), 6),
        "significant_0.05": bool(p < 0.05),
    }


def paired_bootstrap(
    a_metric: Sequence[float],
    b_metric: Sequence[float],
    n_boot: int = 2000,
    seed: int = 20261129,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """配对 bootstrap：对逐样本指标差 (a-b) 重采样，给出均值差与置信区间。"""
    if len(a_metric) != len(b_metric):
        raise ValueError(
            f"paired_bootstrap 需要等长配对序列：a={len(a_metric)}, b={len(b_metric)}"
        )
    a = np.asarray(a_metric, dtype=np.float64)
    b = np.asarray(b_metric, dtype=np.float64)
    n = len(a)
    if n == 0:
        return {"mean_diff": 0.0, "ci_low": 0.0, "ci_high": 0.0, "p_two_sided": 1.0, "n": 0}
    diff = a[:n] - b[:n]
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        boots.append(float(np.mean(diff[idx])))
    boots.sort()
    lo = boots[int((alpha / 2) * (n_boot - 1))]
    hi = boots[int((1 - alpha / 2) * (n_boot - 1))]
    mean = float(diff.mean())
    # 双侧 bootstrap p 值（零假设 diff 均值=0）：2*min(P(boot<=0), P(boot>=0))
    le = sum(1 for x in boots if x <= 0) / n_boot
    ge = sum(1 for x in boots if x >= 0) / n_boot
    p = min(1.0, 2.0 * min(le, ge))
    return {
        "n": n,
        "mean_diff": round(mean, 4),
        "ci_low": round(float(lo), 4),
        "ci_high": round(float(hi), 4),
        "p_two_sided": round(float(p), 6),
        "significant_0.05": bool(p < 0.05),
        "improved": bool(mean > 0),
    }


# --------------------------------------------------------------------------- #
# 端到端运行评估
# --------------------------------------------------------------------------- #
def _load_run(reports_dir: Path) -> Dict[str, Dict[str, Any]]:
    """读整个报告目录树；sample_id 以报告内字段为准，重复 ID / 坏 JSON 显式失败。"""
    out: Dict[str, Dict[str, Any]] = {}
    for _path, report, sid in _iter_report_data(Path(reports_dir)):
        out[sid] = report
    return out


def _sample_confidence(report: Mapping[str, Any]) -> Optional[float]:
    """样本级置信度：最终 confirmed findings 的最高置信度；无 confirmed 时取 1-最高 uncertain 置信度。

    分析失败（``analysis_errors`` 非空）没有可用的样本级结论，返回 None；调用方必须剔除，
    不能把失败当成 100% 置信。
    """
    if report.get("analysis_errors"):
        return None
    findings = report.get("findings") or []
    confs = [float(f.get("confidence") or 0.0) for f in findings
             if isinstance(f, dict) and f.get("status") in {"confirmed", "simulated", "analyzed"}]
    if confs:
        return max(confs)
    unc = [float(f.get("confidence") or 0.0) for f in findings
           if isinstance(f, dict) and f.get("status") == "uncertain"]
    if unc:
        return 1.0 - max(unc)
    # R2-SEVAL-01：无任何正/不确定 finding 的“干净无风险”报告 → P(风险)=0，不能是 1.0。
    return 0.0


def _sample_positive(report: Mapping[str, Any]) -> List[str]:
    out = []
    for f in report.get("findings") or []:
        if isinstance(f, dict) and f.get("status") in {"confirmed", "simulated", "analyzed"}:
            rt = f.get("risk_type")
            if rt:
                out.append(rt)
    return sorted(set(out))


def evaluate_calibration(reports_dir: Path, labels_path: Path) -> Dict[str, Any]:
    """样本级校准：把"是否存在任一风险"作为二分类，置信度取 finding 最高置信度。

    总体是 labels（不是碰巧有报告的样本）：缺报告与失败报告单列，labels 外报告忽略。
    """
    labels = load_labels(Path(labels_path))
    reports = _load_run(Path(reports_dir))
    abstain_ids = sorted(sid for sid, true_set in labels.items() if true_set == {ABSTAIN})
    abstain_set = set(abstain_ids)
    label_ids = [sid for sid in sorted(labels) if sid not in abstain_set]
    label_set = set(label_ids)
    report_ids = set(reports)
    missing_ids = sorted(label_set - report_ids)
    ignored_ids = sorted(report_ids - label_set)
    y_true: List[float] = []
    y_prob: List[float] = []
    per_sample: List[Dict[str, Any]] = []
    failed_ids: List[str] = []
    for sid in label_ids:
        report = reports.get(sid)
        if report is None:
            continue
        conf = _sample_confidence(report)
        if conf is None:
            failed_ids.append(sid)
            continue
        truth = labels[sid]
        positive = any(t != "normal" for t in truth)
        y_true.append(1.0 if positive else 0.0)
        y_prob.append(conf)
        per_sample.append({
            "sample_id": sid,
            "truth_positive": positive,
            "predicted": _sample_positive(report),
            "confidence": round(conf, 4),
        })
    yt = np.array(y_true)
    yp = np.array(y_prob)
    return {
        "sample_count": len(y_true),
        "label_samples": len(label_ids),
        "missing_samples": len(missing_ids),
        "missing_sample_ids": missing_ids,
        "failed_samples": len(failed_ids),
        "failed_sample_ids": sorted(failed_ids),
        "ignored_report_samples": len(ignored_ids),
        "ignored_report_ids": ignored_ids,
        "abstain_label_samples": len(abstain_ids),
        "abstain_label_ids": abstain_ids,
        "ece": round(expected_calibration_error(yt, yp), 4),
        "mce": round(maximum_calibration_error(yt, yp), 4),
        "brier": round(brier_score(yt, yp), 4),
        "aurc": round(aurc(yt, yp), 4),
        "reliability": reliability_curve(yt, yp),
        "risk_coverage": risk_coverage_curve(yt, yp),
        "per_sample": per_sample,
    }


def _per_type_correct(labels: Mapping[str, set], reports: Mapping[str, Mapping[str, Any]]) -> Dict[str, List[bool]]:
    """每个风险类型上，每个样本的样本级判断是否正确（truth 是否含该类型 vs pred 是否含该类型）。"""
    out: Dict[str, List[bool]] = {rt: [] for rt in RISK_TYPES}
    for sid in sorted(reports):
        if sid not in labels or labels[sid] == {ABSTAIN}:
            continue
        truth = labels[sid]
        pred = set(_sample_positive(reports[sid]))
        for rt in RISK_TYPES:
            t = rt in truth
            p = rt in pred
            out[rt].append(t == p)
    return out


def compare_runs(
    reports_a: Path,
    reports_b: Path,
    labels_path: Path,
    name_a: str = "A",
    name_b: str = "B",
) -> Dict[str, Any]:
    """比较两个运行的样本级判断（正例集合完全一致视为正确），做 McNemar 与配对 bootstrap。"""
    labels = load_labels(Path(labels_path))
    ra = _load_run(Path(reports_a))
    rb = _load_run(Path(reports_b))
    eligible = {sid for sid, true_set in labels.items() if true_set != {ABSTAIN}}
    common = sorted(set(ra) & set(rb) & eligible)
    if not common:
        return {
            "error": "no common samples", "n": 0,
            "label_samples": len(eligible),
            "missing_in_a": len(eligible - set(ra)),
            "missing_in_b": len(eligible - set(rb)),
            "excluded_unlabeled_reports": len((set(ra) | set(rb)) - eligible),
        }

    def exact_correct(reports: Mapping[str, Mapping[str, Any]]) -> List[bool]:
        out = []
        for sid in common:
            truth = {t for t in labels[sid] if t != "normal"}
            pred = set(_sample_positive(reports[sid]))
            out.append(truth == pred)
        return out

    ca, cb = exact_correct(ra), exact_correct(rb)
    mcnemar = mcnemar_test(ca, cb)
    boot = paired_bootstrap([1.0 if x else 0.0 for x in ca], [1.0 if x else 0.0 for x in cb])
    per_type = {}
    ta = _per_type_correct(labels, {k: ra[k] for k in common})
    tb = _per_type_correct(labels, {k: rb[k] for k in common})
    for rt in RISK_TYPES:
        per_type[rt] = {
            "mcnemar": mcnemar_test(ta[rt], tb[rt]),
            "bootstrap": paired_bootstrap([1.0 if x else 0.0 for x in ta[rt]], [1.0 if x else 0.0 for x in tb[rt]]),
        }
    return {
        "n": len(common),
        "label_samples": len(eligible),
        "missing_in_a": len(eligible - set(ra)),
        "missing_in_b": len(eligible - set(rb)),
        "excluded_unlabeled_reports": len((set(ra) | set(rb)) - eligible),
        "name_a": name_a,
        "name_b": name_b,
        "exact_match_accuracy_a": round(sum(ca) / len(ca), 4),
        "exact_match_accuracy_b": round(sum(cb) / len(cb), 4),
        "mcnemar": mcnemar,
        "bootstrap": boot,
        "per_type": per_type,
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def cmd_eval(args: argparse.Namespace) -> int:
    metrics = evaluate_calibration(Path(args.reports), Path(args.labels))
    out = Path(args.out) if args.out else ROOT / "reports" / "iter_calibration"
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibration.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"n={metrics['sample_count']} ECE={metrics['ece']} MCE={metrics['mce']} Brier={metrics['brier']} AURC={metrics['aurc']}")
    for row in metrics["reliability"]:
        print(f"  bin {row['bin_low']}-{row['bin_high']}: n={row['count']} conf={row['mean_confidence']} acc={row['accuracy']}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    result = compare_runs(Path(args.a), Path(args.b), Path(args.labels), args.name_a, args.name_b)
    out = Path(args.out) if args.out else ROOT / "reports" / "iter_calibration"
    out.mkdir(parents=True, exist_ok=True)
    (out / "compare.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if "error" in result:
        print(result["error"])
        return 1
    print(f"n={result['n']} acc_A={result['exact_match_accuracy_a']} acc_B={result['exact_match_accuracy_b']}")
    print(f"McNemar p={result['mcnemar']['p_value']} (A only correct={result['mcnemar']['a_only_correct']}, B only={result['mcnemar']['b_only_correct']})")
    print(f"paired bootstrap diff={result['bootstrap']['mean_diff']} CI=[{result['bootstrap']['ci_low']}, {result['bootstrap']['ci_high']}] p={result['bootstrap']['p_two_sided']}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """生成可读 Markdown 报告。"""
    reports_dir = Path(args.reports)
    labels = Path(args.labels)
    cal = evaluate_calibration(reports_dir, labels)
    lines = [
        "# 置信度校准与统计检验报告",
        "",
        f"- 运行目录：`{reports_dir}`",
        f"- 样本数：{cal['sample_count']}",
        f"- ECE：{cal['ece']}　MCE：{cal['mce']}　Brier：{cal['brier']}　AURC：{cal['aurc']}",
        "",
        "## 可靠性图（置信度分箱）",
        "",
        "| 置信度区间 | 样本数 | 平均置信度 | 实际正例率 |",
        "| --- | --- | --- | --- |",
    ]
    for row in cal["reliability"]:
        lines.append(f"| {row['bin_low']:.1f}-{row['bin_high']:.1f} | {row['count']} | {row['mean_confidence']} | {row['accuracy']} |")
    lines += ["", "## 风险-覆盖率（选择性预测）", "", "| 覆盖率 | 准确率 | 平均置信度 |", "| --- | --- | --- |"]
    for row in cal["risk_coverage"]:
        lines.append(f"| {row['coverage']} | {row['accuracy']} | {row['mean_confidence']} |")
    out = Path(args.out) if args.out else ROOT / "reports" / "iter_calibration"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out / 'report.md'}")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="置信度校准与统计检验")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("eval")
    p.add_argument("--reports", required=True)
    p.add_argument("--labels", required=True)
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_eval)
    p = sub.add_parser("compare")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--labels", required=True)
    p.add_argument("--name-a", default="A")
    p.add_argument("--name-b", default="B")
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_compare)
    p = sub.add_parser("report")
    p.add_argument("--reports", required=True)
    p.add_argument("--labels", required=True)
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_report)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

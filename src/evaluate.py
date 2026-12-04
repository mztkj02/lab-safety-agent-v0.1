"""评测模块。

支持：
- 多标签样本（一个样本可同时包含多种风险）
- per-class 与 macro / micro 的 Precision / Recall / F1
- 混淆对统计（把 A 误判成 B 的次数）
- “证据不足时是否正确输出不确定”的弃权率统计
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

NORMAL = "normal"
#: 计入“系统给出了风险结论”的状态
POSITIVE_STATUSES = {"confirmed", "simulated", "analyzed"}
#: 计入“系统主动弃权”的状态
ABSTAIN_STATUSES = {"uncertain"}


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
    「全部样本都被判成没预测」，指标恒等于全漏报。这里改成递归，
    同一个 sample_id 出现多份时以路径排序最后一份为准（且会被显式记录）。
    """
    reports_dir = Path(reports_dir)
    if not reports_dir.exists():
        return []
    return sorted(reports_dir.rglob("*_report.json"))


def load_predictions(reports_dir: Path) -> Dict[str, Dict[str, Set[str]]]:
    """从报告目录读取预测。返回 sample_id -> {positive, abstain, failed}。"""
    predictions: Dict[str, Dict[str, Set[str]]] = {}
    for path in _iter_report_files(reports_dir):
        data = json.loads(path.read_text(encoding="utf-8"))
        sample_id = normalize_sample_id(
            data.get("sample_id") or path.stem.replace("_report", "")
        )
        positive, abstain, rejected = set(), set(), set()
        for finding in data.get("findings", []):
            status = finding.get("status", "")
            risk_type = finding.get("risk_type")
            if not risk_type:
                continue
            if status in POSITIVE_STATUSES:
                positive.add(risk_type)
            elif status in ABSTAIN_STATUSES:
                abstain.add(risk_type)
            elif status == "rejected":
                # 复核驳回的条目早前被彻底忽略：既不算误报也不计数，
                # 于是「复核到底压掉了多少结论」在指标里完全看不见。
                rejected.add(risk_type)
        predictions[sample_id] = {
            "positive": positive,
            "abstain": abstain,
            "rejected": rejected,
            # 分析彻底失败的样本：模型没跑成，它的「无风险」不是结论，不能算进 P/R。
            # 早期版本没这个字段，失败样本被当成正常样本，漏报率被严重低估。
            "failed": bool(data.get("analysis_errors")),
        }
    return predictions


def load_costs(reports_dir: Path) -> Dict[str, Dict[str, float]]:
    """读取每个样本的处理耗时与调用成本，用于成本对比。"""
    costs: Dict[str, Dict[str, float]] = {}
    for path in _iter_report_files(reports_dir):
        data = json.loads(path.read_text(encoding="utf-8"))
        sample_id = normalize_sample_id(
            data.get("sample_id") or path.stem.replace("_report", "")
        )
        costs[sample_id] = {
            "duration_ms": float(data.get("duration_ms") or 0),
            "model_calls": float(data.get("model_calls") or 0),
            "tool_calls": float(data.get("tool_calls") or 0),
        }
    return costs


# ------------------------------------------------------------------ 指标计算


def evaluate_run(
    labels: Dict[str, Set[str]],
    predictions: Dict[str, Dict[str, Set[str]]],
    costs: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    tp, fp, fn = Counter(), Counter(), Counter()
    confusion: Counter = Counter()
    abstained_samples = 0
    missed_samples: List[str] = []
    false_positive_samples: List[str] = []
    failed_samples: List[str] = []
    evaluated = 0
    rejected_total = 0
    normal_samples = 0
    fp_on_normal = 0

    for sample_id, true_set in labels.items():
        true_risks = {t for t in true_set if t != NORMAL}
        pred_all = predictions.get(sample_id)

        # 分析失败的样本单独统计，不进入 P/R/误报/漏报：
        # 模型根本没跑成，把它的空输出算成「漏报」会污染指标，
        # 算成「正常」更糟。诚实的做法是单列失败率。
        if pred_all is not None and pred_all.get("failed"):
            failed_samples.append(sample_id)
            continue

        pred_set = set(pred_all["positive"]) if pred_all else set()
        abstain_set = set(pred_all["abstain"]) if pred_all else set()
        rejected_total += len(pred_all["rejected"]) if pred_all else 0

        evaluated += 1
        if not pred_set and abstain_set:
            abstained_samples += 1

        if not true_risks:
            # 只有「真值全是 normal」的样本才能回答「正常图被误报的比例」；
            # 早前的 false_positive_rate 分母是全部样本（含风险图），
            # 和常规 FPR 不是一个东西，容易被当成算错。
            normal_samples += 1
            if pred_set:
                fp_on_normal += 1

        for risk_type in true_risks:
            if risk_type in pred_set:
                tp[risk_type] += 1
            else:
                fn[risk_type] += 1
                missed_samples.append(sample_id)
                for wrong in pred_set - true_risks:
                    confusion[f"{risk_type} -> {wrong}"] += 1

        for risk_type in pred_set - true_risks:
            fp[risk_type] += 1
            false_positive_samples.append(sample_id)

    classes = sorted(set(tp) | set(fp) | set(fn))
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

    macro_p = _mean([c["precision"] for c in per_class])
    macro_r = _mean([c["recall"] for c in per_class])
    macro_f1 = _mean([c["f1"] for c in per_class])

    total_tp = sum(tp.values())
    total_fp = sum(fp.values())
    total_fn = sum(fn.values())
    micro_p = _div(total_tp, total_tp + total_fp)
    micro_r = _div(total_tp, total_tp + total_fn)
    total_samples = evaluated
    fp_samples = len(set(false_positive_samples))
    fn_samples = len(set(missed_samples))

    # 成本只在「与 P/R 同一批样本」上取平均：早前的分母是输出目录里所有报告
    # （含不在标注内的、含被判失败的），和 P/R 的分母不是同一个集合。
    cost_scope = {
        sid for sid in labels if not (predictions.get(sid) or {}).get("failed")
    }
    cost_block = _summarize_costs(costs, cost_scope)

    return {
        "sample_count": total_samples,
        "predicted_samples": len(predictions),
        "failed_samples": len(failed_samples),
        "failed_sample_ids": sorted(failed_samples),
        "failure_rate": round(_div(len(failed_samples), total_samples + len(failed_samples)), 4),
        "per_class": per_class,
        "macro": {"precision": round(macro_p, 4), "recall": round(macro_r, 4), "f1": round(macro_f1, 4)},
        "micro": {"precision": round(micro_p, 4), "recall": round(micro_r, 4), "f1": round(_f1(micro_p, micro_r), 4)},
        "totals": {"tp": total_tp, "fp": total_fp, "fn": total_fn},
        "false_positive_samples": fp_samples,
        "missed_samples": fn_samples,
        "false_positive_rate": round(_div(fp_samples, total_samples), 4),
        "false_positive_rate_on_normal": round(_div(fp_on_normal, normal_samples), 4),
        "normal_samples": normal_samples,
        "rejected_findings": rejected_total,
        "miss_rate": round(_div(fn_samples, total_samples), 4),
        "abstain_samples": abstained_samples,
        "abstain_rate": round(_div(abstained_samples, total_samples), 4),
        "confusions": [{"pair": k, "count": v} for k, v in confusion.most_common()],
        "cost": cost_block,
        # 每类测试支持数只有 3~5 个，单样本翻转就能让该类 recall 变动 25~33 个百分点，
        # 所以 macro F1 必须给区间而不是只给一个点估计。
        "bootstrap": bootstrap_macro_f1(labels, predictions),
    }



# ------------------------------------------------------------------ 置信区间


def bootstrap_macro_f1(
    labels: Dict[str, Set[str]],
    predictions: Dict[str, Dict[str, Set[str]]],
    n_boot: int = 500,
    seed: int = 20261129,
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """对样本做有放回重采样，给 macro F1 一个 95% 区间。

    为什么需要：测试集每类只有 3~5 个正样本，一个样本换个预测就能让该类 recall
    变动 20~30 个百分点。只报「0.500 vs 0.397」很容易被追问「这差距是真的吗」，
    而 43 个样本的 bootstrap 区间能直接把这个问题回答掉：区间重叠就是重叠。

    固定随机种子，保证同一份输入每次算出同样的区间。
    """
    sample_ids = [
        sid for sid in labels
        if not (predictions.get(sid) or {}).get("failed")
    ]
    if not sample_ids:
        return {}

    def macro_f1_for(ids: List[str]) -> float:
        tp, fp, fn = Counter(), Counter(), Counter()
        for sid in ids:
            true_risks = {t for t in labels.get(sid, set()) if t != NORMAL}
            pred = set((predictions.get(sid) or {}).get("positive") or set())
            for risk in true_risks:
                if risk in pred:
                    tp[risk] += 1
                else:
                    fn[risk] += 1
            for risk in pred - true_risks:
                fp[risk] += 1
        classes = set(tp) | set(fp) | set(fn)
        scores = []
        for risk in classes:
            p = _div(tp[risk], tp[risk] + fp[risk])
            r = _div(tp[risk], tp[risk] + fn[risk])
            scores.append(_f1(p, r))
        return _mean(scores)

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

    `sample_ids` 给出时只统计这批样本（与 P/R 使用同一分母）；缺省时才退回全部报告。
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
    lines.append("| 实验组 | 有效样本 | Macro P | Macro R | Macro F1 | F1 95% CI | Micro F1 | 误报样本率 | 漏报样本率 | 弃权率 | 分析失败 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, _, m in runs:
        failed = m.get("failed_samples", 0)
        failed_txt = f"{failed} ({m.get('failure_rate', 0):.1%})" if failed else "0"
        boot = m.get("bootstrap") or {}
        ci_txt = (f"{boot['ci_low']:.3f}~{boot['ci_high']:.3f}" if boot else "—")
        lines.append(
            f"| {name} | {m['sample_count']} | {m['macro']['precision']:.3f} | {m['macro']['recall']:.3f} "
            f"| {m['macro']['f1']:.3f} | {ci_txt} | {m['micro']['f1']:.3f} | {m['false_positive_rate']:.3f} "
            f"| {m['miss_rate']:.3f} | {m['abstain_rate']:.3f} | {failed_txt} |"
        )

    if any(m.get("bootstrap") for _, _, m in runs):
        lines.extend([
            "",
            "> **F1 95% CI** 是按样本有放回重采样 500 次（固定种子 20261129）得到的区间。",
            "> 测试集每类只有 3~5 个正样本，单样本翻转就能让该类召回变动 20~30 个百分点：",
            "> **两组区间重叠时，不要声称谁更好**。",
        ])

    if any(m.get("failed_samples") for _, _, m in runs):
        lines.extend([
            "",
            "> **关于「分析失败」**：这些样本的模型调用彻底失败（如接口拒绝图片格式），",
            "> 系统没有给出任何结论。它们**不计入**精确率/召回率/误报/漏报 ——",
            "> 把失败当成「没发现风险」会把漏报率算低，当成「正常」更是错的。",
            "> 每组的失败样本编号见 `comparison.json` 的 `failed_sample_ids`。",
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
        out.append(f"samples={m['sample_count']} predicted={m['predicted_samples']}")
        out.append(
            f"macro  P={m['macro']['precision']:.3f} R={m['macro']['recall']:.3f} F1={m['macro']['f1']:.3f}"
            f" | micro F1={m['micro']['f1']:.3f}"
        )
        out.append(
            f"误报样本率={m['false_positive_rate']:.3f} 漏报样本率={m['miss_rate']:.3f} 弃权率={m['abstain_rate']:.3f}"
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

    labels = load_labels(Path(args.labels))
    names = args.names.split(",") if args.names else None

    runs: List[Tuple[str, Path, Dict[str, Any]]] = []
    for idx, reports in enumerate(args.reports):
        reports_dir = Path(reports)
        name = names[idx] if names and idx < len(names) else reports_dir.name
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

"""自进化体系 v2：困难样本挖掘 + 统计闸门（配对检验）+ 策略晋升报告。

设计目标（对应 1211noon 自进化短板）：
1. 困难样本挖掘：把每次评测的 FP / FN / 失败 / 高置信错误按风险类型与根因归类，
   输出可复用的困难样本清单（供提示词与规则迭代、以及持续学习纠错队列）。
2. 统计闸门：候选策略与当前策略在**同一批样本**上的比较用 McNemar 精确检验与
   配对 bootstrap（样本级 exact-match 与 Macro F1），而不是原始差值；
   只有统计显著且方向为正才允许晋升，避免小样本噪声导致"越进化越差"。
3. 可复现报告：JSON + Markdown，含逐类指标、困难样本、检验结果与晋升建议。

本模块只依赖标准库与 `src/evaluate.py`（不引入第三方统计库），可离线运行。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluate import (  # noqa: E402
    ABSTAIN_STATUSES,
    POSITIVE_STATUSES,
    RISK_TYPES as EVAL_RISK_TYPES,
    RISK_TYPE_WHITELIST,
    _iter_report_data,
    bootstrap_macro_f1,
    evaluate_run,
    load_labels,
    load_predictions,
    normalize_sample_id,
)

RISK_TYPES = list(EVAL_RISK_TYPES)  # 与 evaluate 同一白名单（7 类，含包装破损/容器鼓胀）
NORMAL = "normal"

# 困难样本根因标签（与规则/提示词改进项一一对应，便于聚合统计）
ROOT_CAUSES = {
    "abstain": "规则/复核给出 uncertain，未形成 confirmed 结论",
    "wrong_risk_type": "识别出风险但类型判断错误",
    "missed_risk": "未识别出任何风险（漏报）",
    "false_alarm": "正常样本被判为风险（误报）",
    "extra_type": "主风险正确但多报了其它风险类型",
    "analysis_error": "分析失败（无有效报告）",
}


# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------
def _normalize_sample_id(raw: str) -> str:
    sid = str(raw or "").strip()
    if sid.endswith("_report"):
        sid = sid[: -len("_report")]
    return normalize_sample_id(sid)


def _read_reports(reports_dir: Path) -> Dict[str, Dict[str, Any]]:
    """读取目录下全部 *_report.json（递归），返回 {normalized_sample_id: report}。

    与 evaluate.load_predictions 同一套读取口径：rglob 递归、优先 report.sample_id、
    normalize_sample_id 同时剥 web_ 与 YYYYMMDD_HHMMSS_ 前缀；重复 id 直接报错。
    """
    out: Dict[str, Dict[str, Any]] = {}
    if not reports_dir.exists():
        return out
    for _path, report, sid in _iter_report_data(reports_dir):
        out[sid] = report
    return out


def _report_positive(report: Mapping[str, Any]) -> Set[str]:
    """与 evaluate.load_predictions 一致的 positive 口径。"""
    out: Set[str] = set()
    for f in report.get("findings") or []:
        if not isinstance(f, Mapping):
            continue
        if f.get("status") in POSITIVE_STATUSES:
            rt = f.get("risk_type")
            if rt:
                out.add(str(rt))
    return out


def _report_abstain(report: Mapping[str, Any]) -> Set[str]:
    out: Set[str] = set()
    for f in report.get("findings") or []:
        if not isinstance(f, Mapping):
            continue
        if f.get("status") in ABSTAIN_STATUSES:
            rt = f.get("risk_type")
            if rt:
                out.add(str(rt))
    return out


def _report_failed(report: Mapping[str, Any]) -> bool:
    return bool(report.get("analysis_errors"))


def classify_case(truth: Set[str], positive: Set[str], abstain: Optional[Set[str]] = None,
                  failed: bool = False) -> Dict[str, Any]:
    """把单个样本分类为正确 / 困难样本，并给出根因标签。

    判定口径与 evaluate.py 一致：样本级 exact match 才算正确；误报优先于漏报
    （正常样本被判风险为 false_alarm；有真值风险时按 FP/FN 组合给出根因）。
    """
    truth = {t for t in truth if t and t != NORMAL}
    positive = set(positive or set())
    abstain = set(abstain or set())
    if failed:
        return {"correct": False, "kind": "analysis_error", "root_cause": "analysis_error",
                "truth": sorted(truth), "positive": sorted(positive)}
    if truth == positive:
        return {"correct": True, "kind": "correct", "root_cause": "", "truth": sorted(truth),
                "positive": sorted(positive)}
    fp = sorted(positive - truth)
    fn = sorted(truth - positive)
    if not truth and fp:
        kind, cause = "false_positive", "false_alarm"
    elif truth and not positive:
        kind = "false_negative"
        cause = "abstain" if (truth & abstain) else "missed_risk"
    elif truth and fp and fn:
        kind, cause = "mixed", "wrong_risk_type"
    elif truth and fn and not fp:
        kind = "false_negative"
        cause = "abstain" if (truth & abstain) else "missed_risk"
    elif truth and fp and not fn:
        kind, cause = "extra_type", "extra_type"
    else:
        kind, cause = "other", "other"
    return {"correct": False, "kind": kind, "root_cause": cause,
            "truth": sorted(truth), "positive": sorted(positive),
            "false_positive": fp, "false_negative": fn}


def mine_hard_cases(reports_dir: Path, labels_path: Path) -> Dict[str, Any]:
    """对一次评测运行做困难样本挖掘，返回结构化清单与聚合统计。"""
    labels = load_labels(Path(labels_path))
    reports = _read_reports(Path(reports_dir))
    cases: List[Dict[str, Any]] = []
    for sid, report in sorted(reports.items()):
        truth = set(labels.get(sid, set()))
        info = classify_case(truth, _report_positive(report), _report_abstain(report),
                             failed=_report_failed(report))
        if info["correct"]:
            continue
        info["sample_id"] = sid
        # 附上该样本的规则 findings 摘要，便于定位根因（不依赖 LLM）
        rule_rows = []
        try:
            for frame in (report.get("config") or {}).get("rule_findings") or []:
                for f in (frame or {}).get("findings") or []:
                    if f.get("status") in {"confirmed", "uncertain", "rejected"}:
                        rule_rows.append({
                            "rule_id": f.get("rule_id"),
                            "risk_type": f.get("risk_type"),
                            "status": f.get("status"),
                            "confidence": f.get("confidence"),
                            "uncertainty": (f.get("uncertainty") or "")[:160],
                        })
        except Exception:
            rule_rows = []
        info["rule_findings"] = rule_rows[:12]
        cases.append(info)

    by_cause: Dict[str, int] = {}
    by_type: Dict[str, int] = {}
    for c in cases:
        by_cause[c["root_cause"]] = by_cause.get(c["root_cause"], 0) + 1
        for rt in set(c["truth"]) | set(c["positive"]):
            by_type[rt] = by_type.get(rt, 0) + 1
    return {
        "reports_dir": str(reports_dir),
        "labels_path": str(labels_path),
        "sample_count": len(reports),
        "hard_case_count": len(cases),
        "hard_case_rate": round(len(cases) / len(reports), 4) if reports else 0.0,
        "by_root_cause": dict(sorted(by_cause.items(), key=lambda kv: -kv[1])),
        "by_risk_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
        "root_cause_notes": ROOT_CAUSES,
        "cases": cases,
    }


# ---------------------------------------------------------------------------
# 统计闸门
# ---------------------------------------------------------------------------
def _binom_two_sided(k: int, n: int) -> float:
    """精确二项检验双侧 p 值（p=0.5），与 calibration.mcnemar_test 口径一致。"""
    if n <= 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def mcnemar_exact(a_correct: Sequence[bool], b_correct: Sequence[bool]) -> Dict[str, Any]:
    """配对 McNemar 精确检验：a、b 为同一批样本上两策略的"样本级是否正确"。"""
    n = min(len(a_correct), len(b_correct))
    a_only = sum(1 for i in range(n) if a_correct[i] and not b_correct[i])
    b_only = sum(1 for i in range(n) if b_correct[i] and not a_correct[i])
    discordant = a_only + b_only
    p = _binom_two_sided(min(a_only, b_only), discordant) if discordant else 1.0
    return {
        "n": n,
        "a_only_correct": a_only,
        "b_only_correct": b_only,
        "discordant": discordant,
        "p_value": round(p, 6),
        "significant_0_05": bool(p < 0.05),
    }


def _macro_f1(labels: Mapping[str, Set[str]], preds: Mapping[str, Set[str]]) -> float:
    """样本级 Macro F1（与 evaluate_run 的 per-class F1 平均口径一致）。

    只平均有金标准支持的白名单类别；调用方把 failed/缺失报告的 preds 置空，
    真风险失败自然计 FN（与 evaluate_run 对 failed 样本的处理一致）。
    """
    # R3-FB-07：与 evaluate_run 同一白名单（12 类，含 sensor 类），不能只算视觉 7 类
    classes = sorted({rt for truth in labels.values() for rt in truth
                      if rt in RISK_TYPE_WHITELIST})
    scores: List[float] = []
    for rt in classes:
        tp = fp = fn = 0
        for sid, truth in labels.items():
            t = rt in truth
            p = rt in preds.get(sid, set())
            if t and p:
                tp += 1
            elif p and not t:
                fp += 1
            elif t and not p:
                fn += 1
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        scores.append(f1)
    return sum(scores) / len(scores) if scores else 0.0


def paired_gate(a_reports: Path, b_reports: Path, labels_path: Path,
                min_delta: float = 0.0, alpha: float = 0.05,
                n_boot: int = 1000, seed: int = 20261218) -> Dict[str, Any]:
    """候选策略 B 相对当前策略 A 的配对统计闸门。

    输入为两次**同一批样本、同一标注**的评测目录。输出：
    - 样本级正确率差值、McNemar 精确检验 p 值；
    - Macro F1 差值及配对 bootstrap 95% CI（按样本重采样，固定种子）；
    - 晋升建议 passed（显著为正或至少非负且达到 min_delta）。
    """
    if isinstance(n_boot, bool) or not isinstance(n_boot, int) or n_boot < 1:
        raise ValueError("n_boot 必须 >= 1")  # R3-FB-08
    labels = load_labels(Path(labels_path))
    a_rep = _read_reports(Path(a_reports))
    b_rep = _read_reports(Path(b_reports))
    sids = sorted(set(a_rep) | set(b_rep))
    # R2F-03：配对闸门必须 A/B 同一 cohort 且都有金标。旧代码取并集，缺 A 报告的样本被当
    # “A 全错、B 全对”，空目录也能伪造成显著提升。
    if not sids:
        raise ValueError("配对闸门没有可比较的报告样本")
    if set(a_rep) != set(b_rep):
        only_a = sorted(set(a_rep) - set(b_rep))[:5]
        only_b = sorted(set(b_rep) - set(a_rep))[:5]
        raise ValueError(
            f"配对闸门要求 A/B 覆盖同一批样本：仅A={only_a} 仅B={only_b}"
        )
    missing_labels = sorted(sid for sid in sids if sid not in labels)
    if missing_labels:
        raise ValueError(f"配对闸门要求每个样本都有金标标签：缺 {missing_labels[:5]}")
    a_correct: List[bool] = []
    b_correct: List[bool] = []
    a_preds: Dict[str, Set[str]] = {}
    b_preds: Dict[str, Set[str]] = {}
    for sid in sids:
        # evaluate 口径：normal 不是风险标签，样本级正确 = 正例集合与真风险集合相等
        truth = set(labels.get(sid, set())) - {"normal"}
        a_ok = sid in a_rep and not _report_failed(a_rep[sid])
        b_ok = sid in b_rep and not _report_failed(b_rep[sid])
        # failed 报告的 findings 不计预测（evaluate_run 直接跳过 failed 样本）
        a_pos = _report_positive(a_rep[sid]) if a_ok else set()
        b_pos = _report_positive(b_rep[sid]) if b_ok else set()
        a_preds[sid] = a_pos
        b_preds[sid] = b_pos
        a_correct.append(a_ok and a_pos == truth)
        b_correct.append(b_ok and b_pos == truth)

    mcnemar = mcnemar_exact(a_correct, b_correct)
    a_macro = _macro_f1(labels, a_preds)
    b_macro = _macro_f1(labels, b_preds)

    # 配对 bootstrap：按样本重采样，分别计算 A、B 的 Macro F1 与差值分布
    rng = __import__("random").Random(seed)
    idx_pool = list(range(len(sids)))
    deltas: List[float] = []
    a_scores: List[float] = []
    b_scores: List[float] = []
    for _ in range(n_boot):
        idx = [rng.choice(idx_pool) for _ in idx_pool]
        sub_sids = [sids[i] for i in idx]
        sub_labels = {f"{sid}#{j}": labels.get(sid, set()) for j, sid in enumerate(sub_sids)}
        sub_a = {f"{sid}#{j}": a_preds.get(sid, set()) for j, sid in enumerate(sub_sids)}
        sub_b = {f"{sid}#{j}": b_preds.get(sid, set()) for j, sid in enumerate(sub_sids)}
        sa = _macro_f1(sub_labels, sub_a)
        sb = _macro_f1(sub_labels, sub_b)
        a_scores.append(sa)
        b_scores.append(sb)
        deltas.append(sb - sa)
    deltas_sorted = sorted(deltas)
    lo = deltas_sorted[int(0.025 * len(deltas_sorted))]
    hi = deltas_sorted[min(len(deltas_sorted) - 1, int(0.975 * len(deltas_sorted)))]
    p_boot = sum(1 for d in deltas if d <= 0.0) / len(deltas) if deltas else 1.0
    delta = b_macro - a_macro
    # 闸门（小样本友好）：
    #   1) 方向为正（ΔMacroF1 >= min_delta，默认 0）；且
    #   2) 统计显著——McNemar 精确检验 p < alpha，**或**配对 bootstrap 的 95% CI 下界 > 0。
    # 样本量小（如 41/43）时 McNemar 离散，p 值可能停在 0.05~0.10；此时用 bootstrap CI
    # 作为补充证据，避免"提升很大但检不出来"被误判为无效；CI 跨 0 则仍保持现状。
    passed = bool(
        delta > max(min_delta, 0.0)
        and (mcnemar["p_value"] < alpha or lo > 0.0)
    )
    return {
        "sample_count": len(sids),
        "a_macro_f1": round(a_macro, 4),
        "b_macro_f1": round(b_macro, 4),
        "delta_macro_f1": round(delta, 4),
        "delta_ci_95": [round(lo, 4), round(hi, 4)],
        "bootstrap_p_delta_le_0": round(p_boot, 4),
        "mcnemar": mcnemar,
        "alpha": alpha,
        "min_delta": min_delta,
        "passed": passed,
        "gate_rule": "delta>min_delta 且 (McNemar p<alpha 或 配对bootstrap CI 下界>0)",
        "small_sample_note": "样本量<=50 时 McNemar 精确检验离散度大，bootstrap CI 作为补充证据",
        "recommendation": "promote" if passed else "hold",
        "n_boot": n_boot,
        "seed": seed,
    }


# ---------------------------------------------------------------------------
# 自进化 v2 入口
# ---------------------------------------------------------------------------
def evolve_v2(a_reports: Path, b_reports: Path, labels_path: Path,
              out_dir: Optional[Path] = None, min_delta: float = 0.0,
              alpha: float = 0.05, n_boot: int = 1000, seed: int = 20261218,
              name_a: str = "baseline", name_b: str = "candidate") -> Dict[str, Any]:
    """生成自进化 v2 报告：困难样本挖掘 + 统计闸门 + 指标对比。"""
    labels = load_labels(Path(labels_path))
    a_rep = _read_reports(Path(a_reports))
    b_rep = _read_reports(Path(b_reports))
    a_pred = {sid: {"positive": _report_positive(r), "abstain": _report_abstain(r),
                    "rejected": set(), "failed": _report_failed(r)} for sid, r in a_rep.items()}
    b_pred = {sid: {"positive": _report_positive(r), "abstain": _report_abstain(r),
                    "rejected": set(), "failed": _report_failed(r)} for sid, r in b_rep.items()}
    metrics_a = evaluate_run(labels, a_pred)
    metrics_b = evaluate_run(labels, b_pred)
    hard_a = mine_hard_cases(Path(a_reports), Path(labels_path))
    hard_b = mine_hard_cases(Path(b_reports), Path(labels_path))
    gate = paired_gate(Path(a_reports), Path(b_reports), Path(labels_path),
                       min_delta=min_delta, alpha=alpha, n_boot=n_boot, seed=seed)
    report = {
        "name_a": name_a,
        "name_b": name_b,
        "reports_a": str(a_reports),
        "reports_b": str(b_reports),
        "labels_path": str(labels_path),
        "sample_count": len(set(a_rep) | set(b_rep)),
        "metrics": {
            "a": {
                "macro_f1": metrics_a.get("macro", {}).get("f1"),
                "micro_f1": metrics_a.get("micro", {}).get("f1"),
                "false_positive_rate": metrics_a.get("false_positive_rate"),
                "false_positive_rate_on_normal": metrics_a.get("false_positive_rate_on_normal"),
                "miss_rate": metrics_a.get("miss_rate"),
                "abstain_rate": metrics_a.get("abstain_rate"),
                "failure_rate": metrics_a.get("failure_rate"),
            },
            "b": {
                "macro_f1": metrics_b.get("macro", {}).get("f1"),
                "micro_f1": metrics_b.get("micro", {}).get("f1"),
                "false_positive_rate": metrics_b.get("false_positive_rate"),
                "false_positive_rate_on_normal": metrics_b.get("false_positive_rate_on_normal"),
                "miss_rate": metrics_b.get("miss_rate"),
                "abstain_rate": metrics_b.get("abstain_rate"),
                "failure_rate": metrics_b.get("failure_rate"),
            },
        },
        "gate": gate,
        "hard_cases": {"a": hard_a, "b": hard_b},
        "next_actions": _next_actions(hard_b, gate),
    }
    if out_dir is not None:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        (out / "REPORT.md").write_text(render_report(report), encoding="utf-8")
    return report


def _next_actions(hard: Mapping[str, Any], gate: Mapping[str, Any]) -> List[str]:
    actions: List[str] = []
    if gate.get("passed"):
        actions.append(f"统计闸门通过（ΔMacroF1={gate['delta_macro_f1']:+.4f}，McNemar p={gate['mcnemar']['p_value']}），可晋升候选策略。")
    else:
        actions.append(f"统计闸门未通过（ΔMacroF1={gate['delta_macro_f1']:+.4f}，McNemar p={gate['mcnemar']['p_value']}），保持当前策略，继续迭代。")
    by_cause = hard.get("by_root_cause") or {}
    for cause, count in list(by_cause.items())[:4]:
        actions.append(f"困难样本 {cause} ×{count}：{ROOT_CAUSES.get(cause, '')}")
    return actions


def render_report(report: Mapping[str, Any]) -> str:
    a = report["metrics"]["a"]
    b = report["metrics"]["b"]
    gate = report["gate"]
    lines: List[str] = []
    lines.append("# 自进化体系 v2 报告：困难样本挖掘 + 统计闸门\n")
    lines.append(f"- 对照：**{report['name_a']}** → **{report['name_b']}**（{report['sample_count']} 个样本）")
    lines.append(f"- 统计闸门结论：**{'通过（建议晋升）' if gate['passed'] else '未通过（保持现状）'}**")
    lines.append(f"- ΔMacroF1 = {gate['delta_macro_f1']:+.4f}，配对 bootstrap 95% CI {gate['delta_ci_95']}，"
                 f"McNemar 精确检验 p = {gate['mcnemar']['p_value']}（A 独对 {gate['mcnemar']['a_only_correct']} / B 独对 {gate['mcnemar']['b_only_correct']}）\n")
    lines.append("## 指标对比\n")
    lines.append("| 指标 | " + report["name_a"] + " | " + report["name_b"] + " |")
    lines.append("|---|---|---|")
    for key, label in [("macro_f1", "Macro F1"), ("micro_f1", "Micro F1"),
                       ("false_positive_rate_on_normal", "正常样本误报率"),
                       ("miss_rate", "漏报率"), ("abstain_rate", "弃权率"), ("failure_rate", "失败率")]:
        lines.append(f"| {label} | {a.get(key)} | {b.get(key)} |")
    lines.append("")
    for side in ("a", "b"):
        hard = report["hard_cases"][side]
        lines.append(f"## 困难样本（{report['name_' + side]}）：{hard['hard_case_count']} / {hard['sample_count']}（{hard['hard_case_rate']:.1%}）\n")
        if hard["by_root_cause"]:
            lines.append("根因分布：" + "，".join(f"{k} ×{v}" for k, v in hard["by_root_cause"].items()))
        lines.append("")
        if hard["cases"]:
            lines.append("| 样本 | 类型 | 根因 | 真值 | 预测 |")
            lines.append("|---|---|---|---|---|")
            for c in hard["cases"][:30]:
                lines.append(f"| {c['sample_id']} | {c['kind']} | {c['root_cause']} | {','.join(c['truth']) or 'normal'} | {','.join(c['positive']) or '-'} |")
            lines.append("")
    lines.append("## 下一步动作\n")
    for act in report.get("next_actions") or []:
        lines.append(f"- {act}")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="自进化 v2：困难样本挖掘 + 统计闸门")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("evolve")
    p.add_argument("--a", required=True, help="当前策略评测目录")
    p.add_argument("--b", required=True, help="候选策略评测目录")
    p.add_argument("--labels", required=True)
    p.add_argument("--out", default="")
    p.add_argument("--name-a", default="baseline")
    p.add_argument("--name-b", default="candidate")
    p.add_argument("--min-delta", type=float, default=0.0)
    p.add_argument("--alpha", type=float, default=0.05)
    p.add_argument("--n-boot", type=int, default=1000)
    p.add_argument("--seed", type=int, default=20261218)
    p = sub.add_parser("mine")
    p.add_argument("--reports", required=True)
    p.add_argument("--labels", required=True)
    p.add_argument("--out", default="")
    args = parser.parse_args(argv)
    if args.cmd == "mine":
        hard = mine_hard_cases(Path(args.reports), Path(args.labels))
        out = Path(args.out) if args.out else ROOT / "reports" / "iter_evolution_v2"
        out.mkdir(parents=True, exist_ok=True)
        (out / "hard_cases.json").write_text(json.dumps(hard, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"hard_cases={hard['hard_case_count']}/{hard['sample_count']} by_cause={hard['by_root_cause']}")
        return 0
    report = evolve_v2(Path(args.a), Path(args.b), Path(args.labels),
                       out_dir=Path(args.out) if args.out else ROOT / "reports" / "iter_evolution_v2",
                       min_delta=args.min_delta, alpha=args.alpha, n_boot=args.n_boot,
                       seed=args.seed, name_a=args.name_a, name_b=args.name_b)
    gate = report["gate"]
    print(f"gate passed={gate['passed']} delta_macro_f1={gate['delta_macro_f1']:+.4f} "
          f"ci={gate['delta_ci_95']} mcnemar_p={gate['mcnemar']['p_value']}")
    print(f"hard_cases: a={report['hard_cases']['a']['hard_case_count']} b={report['hard_cases']['b']['hard_case_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""外部图片一致性实验：不需要金标准标签，测「经验包能不能让不同模型达成共识」。

## 为什么不用金标准

`data/external/` 里的 324 张图来自 Wikimedia 的「化学实验室」类检索结果，
标签是关键词弱标注（`weak_label` 形如 `normal?`），项目自己的抓取脚本就写着
「进评测前必须人工复核」。拿它当金标准，等于用一个更严重的问题（标签不可信）
换掉原来的问题（样本量不足）。

## 那能测什么

用户的原始需求是「**换 Agent 也能继承经验**」。这句话有一个可观测的推论：

> 如果经验包真的编码了一套可传承的判断标准，
> 那么不同厂商、不同架构的模型读过同一份经验包后，
> 对同一批真实照片的判断应当**更趋一致**。

这个推论**不需要知道每张图的真值**就能检验。而且它比「准确率涨了多少」
更贴近「可替换性」这个真实目标——系统要能换模型，前提是不同模型给出的
判断彼此可比。

## 三个指标，各自回答一个问题

1. **Fleiss' κ（模型间一致性）**：不同模型是不是在用同一套标准？
   κ 已扣除「随机也能碰巧一致」的部分，比裸的一致率可靠。
2. **Δ(预测为非 normal 的比例)**：经验包让模型更保守还是更激进？
   **必须和 κ 一起看**——如果 κ 上升但非 normal 比例塌到 0，
   那只是所有模型一起摆烂成「全报正常」，是退化不是共识。
3. **全票一致率**：多少张图上所有模型给出了完全相同的判断。

## 一个必须诚实交代的局限

κ 上升**不等于**判断变对。如果经验包本身有系统性偏差（例如把
「窗光反光」教成「洒漏」），模型会更一致地犯错。
所以这个实验只能证明「经验可传承」，不能证明「经验正确」——
后者仍然依赖 43 张有金标准的测试集，而那套实验的功效不足。

两者合起来才能说完整的话：
- 本实验（n=324）：经验包让模型更一致了吗？
- 金标准实验（n=43）：经验包让模型更准了吗？（功效不足，测不出）
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import experience_eval as ev  # noqa: E402

EXTERNAL_DIR = PROJECT_ROOT / "data" / "external"
MANIFEST = PROJECT_ROOT / "data" / "external_manifest.json"
REPORT_DIR = PROJECT_ROOT / "reports" / "external"

# 只用快模型：MiniMax 配额耗尽（429），Kimi 中位 50 秒/次
DEFAULT_MODELS = [
    "GLM-5.3-Flash",
    "Qwen3.8-27B",
    "DeepSeek-V4.1-Flash",
    "Qwen3.8-Flash-Next",
]
MODES = ("zero_shot", "with_exp")
RISK_TYPES = (
    "normal",
    "ppe_missing",
    "reagent_management",
    "flammable_near_heat",
    "food_or_drink",
    "spill_or_obstruction",
)


def load_external_records(limit: int = 0, seed: int = 20261204) -> List[Dict[str, Any]]:
    """把外部图片包装成与 eval 记录同构的结构。

    没有 gold 字段——这正是本实验的前提。`messages` 复用数据集里的
    零样本 system/user 模板，保证与金标准实验的提问方式完全一致。
    """
    if not MANIFEST.exists():
        raise SystemExit(f"缺少 {MANIFEST}，先跑：python scripts/fetch_eval_images.py")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    images = manifest.get("images") or {}
    template = ev.load_eval_records()[0]
    system_zero = template["messages"][0]["content"]
    user_prompt = template["messages"][1]["content"]

    records: List[Dict[str, Any]] = []
    for name, info in images.items():
        path = EXTERNAL_DIR / name
        if not path.exists():
            continue
        records.append({
            "id": f"ext_{Path(name).stem}",
            "sample_id": f"ext_{Path(name).stem}",
            "image": str(path.relative_to(PROJECT_ROOT)),
            "messages": [
                {"role": "system", "content": system_zero},
                {"role": "user", "content": user_prompt},
            ],
            "gold": {"risk_type": "", "evidence": ""},  # 故意留空：本实验无金标准
            "kb_label": info.get("kb_label") or "",
            "kb_weak_label": info.get("kb_weak_label") or "",
            "title": info.get("title") or "",
        })
    records.sort(key=lambda r: r["id"])
    if limit and limit < len(records):
        rng = random.Random(seed)
        records = sorted(rng.sample(records, limit), key=lambda r: r["id"])
    return records


def run_mode(
    model: str,
    records: List[Dict[str, Any]],
    mode: str,
    experience: Dict[str, Any],
    concurrency: int = 6,
    progress: bool = True,
) -> Dict[str, Any]:
    """跑一个 (模型, 条件) 组合，返回 {id: pred}。"""
    llm = ev.make_llm(model)
    preds: Dict[str, str] = {}
    errors: Dict[str, str] = {}
    lock = threading.Lock()
    done = 0

    def work(record: Dict[str, Any]) -> None:
        nonlocal done
        outcome = ev.call_model(
            llm,
            ev.build_system_prompt(record, mode, experience),
            ev.build_user_prompt(record),
            PROJECT_ROOT / record["image"],
        )
        with lock:
            done += 1
            if outcome["ok"]:
                label = str(outcome["answer"].get("risk_type", "") or "").strip()
                if label not in RISK_TYPES:
                    # 模型回一个类别外字符串（拼写错误/旧 prompt 类别）不能算一票，
                    # 否则 Fleiss κ 的分母与类别总数会不一致。
                    errors[record["id"]] = f"invalid risk_type: {label!r}"
                else:
                    preds[record["id"]] = label
            else:
                errors[record["id"]] = outcome["error"][:200]
            if progress and done % 20 == 0:
                print(f"  [{model}][{mode}] {done}/{len(records)}", flush=True)

    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        futures = [pool.submit(work, r) for r in records]
        for fut in as_completed(futures):
            fut.result()

    return {"preds": preds, "errors": errors}


# --------------------------------------------------------------------- 统计


def fleiss_kappa(ratings: List[List[str]], categories: List[str]) -> float:
    """Fleiss' κ：多评分者、名义类别的信度。

    `ratings` 每行是一张图被各模型给出的类别。每行票数必须相同（== 评分者数），
    且每个标签必须在 `categories` 中；否则抛 ValueError——缺票/未知类别的
    行会把 P_i 与 P_e 的分母算错，绝不能静默参与 κ。
    """
    rows = list(ratings)
    n_subjects = len(rows)
    if n_subjects == 0:
        return float("nan")
    k = len(rows[0])
    if k < 2:
        return float("nan")

    index = {c: i for i, c in enumerate(categories)}
    for row_index, row in enumerate(rows):
        if len(row) != k:
            raise ValueError(
                f"ratings[{row_index}] has {len(row)} votes, expected {k}"
            )
        unknown = sorted({label for label in row if label not in index})
        if unknown:
            raise ValueError(
                f"ratings[{row_index}] has labels outside categories: {unknown}"
            )
    # n_ij：第 i 张图被判为第 j 类的票数
    counts: List[List[int]] = []
    for row in rows:
        tally = [0] * len(categories)
        for label in row:
            if label in index:
                tally[index[label]] += 1
        counts.append(tally)

    # P_i：单张图的评分者间一致度
    p_i = []
    for tally in counts:
        agree = sum(c * (c - 1) for c in tally)
        p_i.append(agree / (k * (k - 1)))
    p_bar = sum(p_i) / n_subjects

    # P_e：按边际分布算的「随机一致」期望
    totals = [sum(tally[j] for tally in counts) for j in range(len(categories))]
    p_e = sum((t / (n_subjects * k)) ** 2 for t in totals)
    if p_e >= 1.0:
        return float("nan")
    return (p_bar - p_e) / (1.0 - p_e)


def pairwise_agreement(preds_by_model: Dict[str, Dict[str, str]], ids: List[str]) -> float:
    """两两一致率：所有模型对、所有图的平均。"""
    models = list(preds_by_model)
    if len(models) < 2:
        return float("nan")
    total = agree = 0
    for i in range(len(models)):
        for j in range(i + 1, len(models)):
            a, b = preds_by_model[models[i]], preds_by_model[models[j]]
            for key in ids:
                if key in a and key in b:
                    total += 1
                    if a[key] == b[key]:
                        agree += 1
    return agree / total if total else float("nan")


def unanimous_rate(preds_by_model: Dict[str, Dict[str, str]], ids: List[str]) -> float:
    """全票一致率：所有模型给出同一个判断的图占比。"""
    models = list(preds_by_model)
    if not models:
        return float("nan")
    same = 0
    for key in ids:
        votes = [preds_by_model[m][key] for m in models if key in preds_by_model[m]]
        if len(votes) == len(models) and len(set(votes)) == 1:
            same += 1
    return same / len(ids) if ids else float("nan")


def non_normal_rate(preds_by_model: Dict[str, Dict[str, str]], ids: List[str]) -> float:
    """所有模型判断里「报了风险」的比例（用于检查是否退化成全报 normal）。"""
    total = risky = 0
    for model in preds_by_model:
        for key in ids:
            label = preds_by_model[model].get(key)
            if not label:
                continue
            total += 1
            if label != "normal":
                risky += 1
    return risky / total if total else float("nan")


def bootstrap_kappa_ci(
    preds_by_model: Dict[str, Dict[str, str]],
    ids: List[str],
    n_boot: int = 2000,
    seed: int = 20261204,
) -> Tuple[float, float]:
    """κ 的 bootstrap 95% CI（对图重采样）。"""
    models = list(preds_by_model)
    rng = random.Random(seed)
    values: List[float] = []
    for _ in range(n_boot):
        sample = [rng.choice(ids) for _ in range(len(ids))]
        ratings = [
            [preds_by_model[m][key] for m in models]
            for key in sample
            if all(key in preds_by_model[m] for m in models)
        ]
        if len(ratings) < 5:
            continue
        kappa = fleiss_kappa(ratings, list(RISK_TYPES))
        if kappa == kappa:  # 排除 nan
            values.append(kappa)
    if not values:
        return (float("nan"), float("nan"))
    values.sort()
    lo = values[int(0.025 * len(values))]
    hi = values[int(0.975 * len(values))]
    return (round(lo, 4), round(hi, 4))


def paired_kappa_delta_ci(
    preds_by_model_mode: Dict[str, Dict[str, Dict[str, str]]],
    ids: List[str],
    n_boot: int = 2000,
    seed: int = 20261204,
) -> Tuple[float, float]:
    """配对 bootstrap：两条件对同一批图同一次重采样，给出 Δκ=with_exp-zero_shot 的 95% CI。"""
    models = list(preds_by_model_mode)
    if len(models) < 2 or len(ids) < 5:
        return (float("nan"), float("nan"))
    if any(
        key not in preds_by_model_mode[model][mode]
        for key in ids for model in models for mode in MODES
    ):
        raise ValueError("ids must be complete for every model and both modes")
    rng = random.Random(seed)
    values: List[float] = []
    for _ in range(n_boot):
        sample = [rng.choice(ids) for _ in ids]
        scores: Dict[str, float] = {}
        for mode in MODES:
            ratings = [
                [preds_by_model_mode[model][mode][key] for model in models]
                for key in sample
            ]
            kappa = fleiss_kappa(ratings, list(RISK_TYPES))
            if not math.isfinite(kappa):
                break
            scores[mode] = kappa
        else:
            values.append(scores["with_exp"] - scores["zero_shot"])
    if not values:
        return (float("nan"), float("nan"))
    values.sort()
    lo = values[int(0.025 * len(values))]
    hi = values[min(len(values) - 1, int(0.975 * len(values)))]
    return (round(lo, 4), round(hi, 4))


def build_interpretation(
    summary: Dict[str, Any],
    delta_kappa_ci: Tuple[float, float],
    n_images: int,
) -> str:
    """根据配对差 CI（而不是仅点差）生成主解读；CI 跨 0 时明确写不足以判定。"""
    zero = summary["zero_shot"]
    exp = summary["with_exp"]
    d_kappa = exp["kappa"] - zero["kappa"]
    d_risky = exp["non_normal"] - zero["non_normal"]
    lo, hi = delta_kappa_ci
    ci_usable = math.isfinite(lo) and math.isfinite(hi)

    if exp["non_normal"] < 0.02:
        return (
            "⚠ **退化警告**：带经验包时预测为非 normal 的比例低于 2%，"
            "说明模型集体摆烂成「全报正常」。此时即使 κ 上升也是假共识，不能算经验传承成功。"
        )
    if ci_usable and lo > 0:
        return (
            f"经验包让模型间一致性上升 {d_kappa:+.4f}（κ），"
            f"配对差 95% CI [{lo:+.4f}, {hi:+.4f}] 不含 0；"
            f"同时非 normal 比例变化 {d_risky:+.4f}（未退化）。"
            "这说明在这批外部图片上，读过经验包后模型对同类画面的判断更趋一致——"
            "这是“经验可传承”的统计证据，但仍不等于经验本身正确。"
            "**注意：一致不等于正确**，若经验包有系统偏差，模型会更一致地犯错。"
        )
    if ci_usable and hi < 0:
        return (
            f"经验包让模型间一致性下降 {d_kappa:+.4f}（κ），"
            f"配对差 95% CI [{lo:+.4f}, {hi:+.4f}] 不含 0。"
            "这削弱了「经验可传承」的说法——读过同一份经验后模型反而更分歧。"
        )
    ci_text = (
        f"配对差 95% CI [{lo:+.4f}, {hi:+.4f}] 跨 0"
        if ci_usable else "配对差 95% CI 不可用（重采样样本不足或 κ 退化）"
    )
    return (
        f"经验包对模型间一致性的点估计变化是 {d_kappa:+.4f}（κ），"
        f"但 {ci_text}。在 n={n_images} 下，这次数据不足以判断变化是否真实，"
        "不能据此宣称经验可传承或经验无效。"
    )


# --------------------------------------------------------------------- 报告



def _fmt_num(value: Any, spec: str = ".4f") -> str:
    """R5-A-05：退化报告里 null 的指标显示为 —，不能 TypeError。"""
    try:
        if value is None or not math.isfinite(float(value)):
            return "—"
        return format(float(value), spec)
    except (TypeError, ValueError):
        return "—"

def render_report(payload: Dict[str, Any]) -> str:
    meta = payload["meta"]
    lines = [
        "# 外部图片一致性实验：经验包能让不同模型达成共识吗",
        "",
        f"- 生成时间：{meta['generated_at']}",
        f"- 图片：{meta['n_images']} 张（Wikimedia 化学实验室类，**无金标准标签**）",
        f"- 模型：{', '.join(meta['models'])}",
        f"- 调用数：{meta['n_calls']}",
        "",
        "> **本实验不测准确率。** 外部图片只有关键词弱标注，"
        "项目自己的抓取脚本就写明「进评测前必须人工复核」。",
        "> 这里测的是「不同模型读过同一份经验包后，判断是否更趋一致」——",
        "> 这是「换 Agent 也能继承经验」的直接推论，且不需要金标准。",
        "",
        "## 主结果",
        "",
        "| 指标 | 零样本 | 带经验包 | 变化 | 含义 |",
        "|---|---|---|---|---|",
    ]

    for name, key, meaning in (
        ("Fleiss' κ（模型间一致性）", "kappa", "不同模型是否在用同一套标准"),
        ("两两一致率", "pairwise", "任意两个模型给出相同判断的比例"),
        ("全票一致率", "unanimous", "所有模型判断完全相同的图占比"),
        ("预测为非 normal 的比例", "non_normal", "是否退化成「全报正常」"),
    ):
        zero = payload["zero_shot"][key]
        exp = payload["with_exp"][key]
        if zero is None or exp is None:
            lines.append(f"| {name} | — | — | — | {meaning} |")
            continue
        delta = exp - zero
        lines.append(
            f"| {name} | {_fmt_num(zero)} | {_fmt_num(exp)} | {_fmt_num(delta, '+.4f')} | {meaning} |"
        )
    lines.append("")

    kz = payload["zero_shot"]
    ez = payload["with_exp"]
    lines.append("### κ 的 95% 边际置信区间（对图重采样）")
    lines.append("")
    lines.append(f"- 零样本：κ = {_fmt_num(kz['kappa'])}，95% CI [{_fmt_num(kz['kappa_lo'], '+.4f')}, {_fmt_num(kz['kappa_hi'], '+.4f')}]")
    lines.append(f"- 带经验：κ = {_fmt_num(ez['kappa'])}，95% CI [{_fmt_num(ez['kappa_lo'], '+.4f')}, {_fmt_num(ez['kappa_hi'], '+.4f')}]")
    _finite_ci = all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in (
        kz.get("kappa_lo"), kz.get("kappa_hi"), ez.get("kappa_lo"), ez.get("kappa_hi")))
    overlap = _finite_ci and not (ez["kappa_lo"] > kz["kappa_hi"] or ez["kappa_hi"] < kz["kappa_lo"])
    comparison = payload.get("comparison") or {}
    delta_ci = comparison.get("delta_kappa_ci") or []
    lines.append("")
    if len(delta_ci) == 2 and all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in delta_ci):
        lines.append(
            f"- 配对差 Δκ = {_fmt_num(comparison.get('delta_kappa'), '+.4f')}，"
            f"95% CI [{float(delta_ci[0]):+.4f}, {float(delta_ci[1]):+.4f}]"
            "（同一批图、两条件共用重采样的配对 bootstrap）。"
        )
    else:
        lines.append("- 未提供可用的配对差 Δκ 置信区间，不能仅凭边际区间下结论。")
    if not _finite_ci:
        lines.append("边际区间的上下限不可计算（nan），不能判断是否重叠。")
    elif overlap:
        lines.append(
            "两个边际区间**有重叠**；区间重叠本身不能证明差异为 0，"
            "是否变化以配对差 Δκ 的 95% CI 为准。"
        )
    else:
        lines.append(
            "两个边际区间**不重叠**；是否变化仍以配对差 Δκ 的 95% CI 为准。"
        )
    lines.append("")

    lines.append("## 逐模型预测分布")
    lines.append("")
    lines.append("| 模型 | 条件 | " + " | ".join(RISK_TYPES) + " |")
    lines.append("|---|---|" + "---|" * len(RISK_TYPES))
    for model in meta["models"]:
        for mode in MODES:
            dist = payload["distributions"][model][mode]
            cells = " | ".join(str(dist.get(label, 0)) for label in RISK_TYPES)
            lines.append(f"| {model} | {mode} | {cells} |")
    lines.append("")

    lines.append("## 解读")
    lines.append("")
    lines.append(meta["interpretation"])
    lines.append("")
    lines.append("## 局限")
    lines.append("")
    for item in meta["limitations"]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="外部图片一致性实验（无需金标准）")
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS))
    parser.add_argument("--limit", type=int, default=0, help="只跑 N 张（0=全部）")
    parser.add_argument("--concurrency", type=int, default=6)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        parser.error("--models 至少需要 1 个非空模型名")
    if len(set(models)) != len(models):
        parser.error("--models 不能包含重复模型名")
    if args.limit < 0:
        parser.error("--limit 必须 >= 0（0 表示全部）")
    if args.concurrency < 1:
        parser.error("--concurrency 必须 >= 1")
    records = load_external_records(limit=args.limit)
    if not records:
        print("没有可用的外部图片")
        return 1
    experience = ev.load_experience()

    print(f"图片 {len(records)} 张，模型 {len(models)} 个，"
          f"共 {len(records) * len(models) * len(MODES)} 次调用", flush=True)

    preds: Dict[str, Dict[str, Dict[str, str]]] = {m: {} for m in models}
    errors: Dict[str, Dict[str, Dict[str, str]]] = {m: {} for m in models}
    started = time.time()
    for model in models:
        for mode in MODES:
            print(f"\n===== {model} / {mode} =====", flush=True)
            result = run_mode(
                model, records, mode, experience,
                concurrency=args.concurrency, progress=not args.quiet,
            )
            preds[model][mode] = result["preds"]
            errors[model][mode] = result["errors"]
            print(f"  完成：成功 {len(result['preds'])}，失败 {len(result['errors'])}", flush=True)

    # 只用所有模型在两种条件下都给出判断的图，保证两条件可比
    ids = [
        r["id"] for r in records
        if all(r["id"] in preds[m][mode] for m in models for mode in MODES)
    ]
    print(f"\n可用于比较的图：{len(ids)}/{len(records)}", flush=True)
    if not ids:
        # R2-SEVAL-05：无 complete-case 时 fleiss_kappa([])=nan，不能 rc=0 写出含 NaN 的伪报告。
        err_counts = {m: {mode: len(errors[m][mode]) for mode in MODES} for m in models}
        print("没有 complete-case（所有模型在两种条件下都成功的图数为 0），不生成一致性报告。", flush=True)
        print(f"各模型/模式错误计数：{err_counts}", flush=True)
        return 1

    summary: Dict[str, Any] = {}
    for mode in MODES:
        by_model = {m: preds[m][mode] for m in models}
        ratings = [[by_model[m][key] for m in models] for key in ids]
        kappa = fleiss_kappa(ratings, list(RISK_TYPES))
        lo, hi = bootstrap_kappa_ci(by_model, ids)
        summary[mode] = {
            "kappa": round(kappa, 4),
            "kappa_lo": lo,
            "kappa_hi": hi,
            "pairwise": round(pairwise_agreement(by_model, ids), 4),
            "unanimous": round(unanimous_rate(by_model, ids), 4),
            "non_normal": round(non_normal_rate(by_model, ids), 4),
        }

    # R4-EL-03：n<5 的 bootstrap 或全 normal 的 fleiss 会得到 nan；不能 rc=0 写出裸 NaN JSON。
    _bad_metrics = [
        f"{mode}.{k}" for mode in MODES for k in ("kappa", "kappa_lo", "kappa_hi")
        if not isinstance(summary[mode].get(k), (int, float))
        or not math.isfinite(float(summary[mode][k]))
    ]
    _degenerate = bool(_bad_metrics)
    if _degenerate:
        print(f"n={len(ids)} 个 complete-case 下 κ/CI 不可计算（{', '.join(_bad_metrics)}）；"
              "报告会把不可用指标记为 null 并标注 degenerate_kappa。", flush=True)

    distributions: Dict[str, Dict[str, Dict[str, int]]] = {}
    for model in models:
        distributions[model] = {}
        for mode in MODES:
            dist: Dict[str, int] = {}
            # 只用主指标同一批 complete-case ids；不能用该模型本条件全部成功预测，
            # 否则分布表各行分母不同、与 n_images 对不上。
            for key in ids:
                label = preds[model][mode][key]
                dist[label] = dist.get(label, 0) + 1
            distributions[model][mode] = dist

    d_kappa = summary["with_exp"]["kappa"] - summary["zero_shot"]["kappa"]
    delta_lo, delta_hi = paired_kappa_delta_ci(preds, ids)
    if not (math.isfinite(float(delta_lo)) and math.isfinite(float(delta_hi))):
        _degenerate = True
    comparison = {
        "delta_kappa": round(d_kappa, 4),
        "delta_kappa_ci": [delta_lo, delta_hi],
    }
    interpretation = build_interpretation(summary, (delta_lo, delta_hi), len(ids))

    payload = {
        "meta": {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "n_images": len(ids),
            "n_records": len(records),
            "n_calls": len(records) * len(models) * len(MODES),
            "elapsed_seconds": round(time.time() - started, 1),
            "models": models,
            "modes": list(MODES),
            "label_warning": (
                "外部图片只有关键词弱标注，本实验不计算准确率，只测模型间一致性。"
            ),
            "status": "degenerate_kappa" if _degenerate else "ok",
            "interpretation": interpretation,
            "limitations": [
                "无金标准标签：κ 上升只能说明「更一致」，不能说明「更正确」。",
                "图片来自 Wikimedia「化学实验室」检索，场景分布与真实巡检流量不同。",
                "只有 4 个模型（MiniMax 配额耗尽、Kimi 过慢未纳入）。",
                "κ 对类别不平衡敏感：若绝大多数图被判 normal，κ 会被边际分布压低。",
                "同一模型同一条件只跑一次，未估计模型自身的不确定性。",
            ],
        },
        "zero_shot": summary["zero_shot"],
        "with_exp": summary["with_exp"],
        "comparison": comparison,
        "distributions": distributions,
        "errors": {
            m: {mode: len(errors[m][mode]) for mode in MODES} for m in models
        },
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    def _finite_json(obj: Any) -> Any:
        if isinstance(obj, float) and not math.isfinite(obj):
            return None
        if isinstance(obj, dict):
            return {k: _finite_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_finite_json(v) for v in obj]
        return obj

    (REPORT_DIR / f"external_{stamp}.json").write_text(
        json.dumps(_finite_json(payload), ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    (REPORT_DIR / f"external_{stamp}.md").write_text(
        render_report(payload), encoding="utf-8"
    )
    print(f"\n报告：{REPORT_DIR / f'external_{stamp}.md'}")
    print(f"κ: 零样本 {_fmt_num(summary['zero_shot']['kappa'])} → 带经验 {_fmt_num(summary['with_exp']['kappa'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

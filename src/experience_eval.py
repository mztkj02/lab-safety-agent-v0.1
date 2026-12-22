"""跨模型经验继承评测：同一个经验包，换模型还灵不灵。

要回答的问题只有一个：
    把 `dataset/experience.json` 里的经验包塞进提示词，
    一个**从没见过本项目**的模型，能不能表现得像已经继承了历史纠错？

为此设计成 A/B 对照，两个条件跑同一批 test 图（43 张，全程不进经验包）：

    zero_shot  只有任务说明，没有任何历史经验
    with_exp   任务说明 + 经验包（教训/硬负样本/规则/试剂登记）

三个指标各自回答一个不同的问题：

    accuracy    总体对不对
    macro_f1    六类里最差的那一类有没有被牺牲（acc 会被 normal 的 58% 掩盖）
    fpr         把正常画面误报成风险的比例——现场最烦的正是这个

用法：
    python src/experience_eval.py --models DeepSeek-V4.1-Flash,GLM-5.3-Flash
    python src/experience_eval.py --models all --limit 10 --concurrency 4
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = PROJECT_ROOT / "dataset"
REPORT_DIR = PROJECT_ROOT / "reports" / "experience_eval"

if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from llm import OpenAICompatibleVisionLLM, extract_json  # noqa: E402

#: 网关实测能吃图的模型。GLM-5.3 非多模态，故意不放进来——
#: 它会在 400 里报 "is not a multimodal model"，混进来只会污染报告。
DEFAULT_MODELS = [
    "DeepSeek-V4.1-Flash",
    "GLM-5.3-Flash",
    "Qwen3.8-27B",
    "Qwen3.8-Flash-Next",
    "MiniMax-M3.1-Flash",
    "MiMo-V2.6-Pro",
    "Kimi-K3.1-Pro",
]

MODES = ("zero_shot", "with_exp")

ANSWER_KEYS = ("risk_type", "severity", "evidence", "location")

#: 各模型对 max_tokens / reasoning_effort 的脾气不一样（实测）：
#: DeepSeek 与 Qwen3.8-27B 默认会思考，不关思维链时 content 会被挤成 null。
MODEL_TUNING: Dict[str, Dict[str, Any]] = {
    "DeepSeek-V4.1-Flash": {"reasoning_effort": "none", "max_tokens": 2048},
    "Qwen3.8-27B": {"reasoning_effort": "none", "max_tokens": 2048},
    "Kimi-K3.1-Pro": {"reasoning_effort": "none", "max_tokens": 2048},
    "GLM-5.3-Flash": {"reasoning_effort": "", "max_tokens": 2048},
    "Qwen3.8-Flash-Next": {"reasoning_effort": "", "max_tokens": 2048},
    "MiniMax-M3.1-Flash": {"reasoning_effort": "", "max_tokens": 2048},
    "MiMo-V2.6-Pro": {"reasoning_effort": "", "max_tokens": 2048},
}


# ---------------------------------------------------------------- 数据与提示词

def stratified_limit(records: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    """按类别分层抽样，而不是直接取前 N 条。

    eval_test.jsonl 是按 risk_type 排序写出的（normal 全在前 22 条），
    直接切片会让 --limit 冒烟测试只看到 normal，完全测不到风险判定能力。
    按类别配额抽样，总数恰好是 min(limit, len(records))：
    - limit >= 类别数：每类至少 1 条，余量按类别大小（最大除数法）分；
    - limit < 类别数：取最大的 limit 个类各 1 条（类别数不够，无法覆盖全部）。
    """
    if limit <= 0 or limit >= len(records):
        return records
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        buckets[record["gold"]["risk_type"]].append(record)

    k = min(limit, len(records))
    labels = list(buckets)
    quotas = {label: 0 for label in labels}
    if k <= len(labels):
        for label in sorted(labels, key=lambda l: -len(buckets[l]))[:k]:
            quotas[label] = 1
    else:
        for label in labels:
            quotas[label] = 1
        remaining = k - len(labels)
        while remaining > 0:
            candidates = [l for l in labels if quotas[l] < len(buckets[l])]
            if not candidates:
                break
            label = max(candidates, key=lambda l: (
                len(buckets[l]) / (quotas[l] + 1), len(buckets[l])))
            quotas[label] += 1
            remaining -= 1
    picked: List[Dict[str, Any]] = []
    for label, items in buckets.items():
        picked.extend(items[: quotas[label]])
    picked.sort(key=lambda r: r["id"])
    return picked[:k]


def load_eval_records() -> List[Dict[str, Any]]:
    path = DATASET_DIR / "eval_test.jsonl"
    if not path.exists():
        raise SystemExit(
            f"缺少 {path}，先跑：python src/experience_dataset.py"
        )
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_experience() -> Dict[str, Any]:
    path = DATASET_DIR / "experience.json"
    if not path.exists():
        raise SystemExit(f"缺少 {path}，先跑：python src/experience_dataset.py")
    return json.loads(path.read_text(encoding="utf-8"))


def build_system_prompt(record: Dict[str, Any], mode: str, experience: Dict[str, Any]) -> str:
    base = record["messages"][0]["content"]
    if mode == "zero_shot":
        return base
    if mode != "with_exp":
        raise ValueError(f"未知模式：{mode}")
    # R3-EXP-01：与 ablation 的 full 同一份完整经验包（W3-EXP-04 修复后 ablation 用 full）。
    block = experience.get("prompt_block_full") or experience["prompt_block"]
    return base + "\n\n" + block


def build_user_prompt(record: Dict[str, Any]) -> str:
    return record["messages"][1]["content"]


# ------------------------------------------------------------------ 单次调用

def _normalize_answer(raw: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for key in ANSWER_KEYS:
        value = raw.get(key, "")
        out[key] = str(value).strip() if value is not None else ""
    return out


def call_model(
    llm: OpenAICompatibleVisionLLM,
    system_prompt: str,
    user_prompt: str,
    image_path: Path,
) -> Dict[str, Any]:
    """把 system/user 拼成一条 user 消息——视觉模型对 system+image 支持不一，
    统一走单轮 user，兼容性最好。返回 {ok, answer, error, seconds, raw}。"""
    prompt = f"{system_prompt}\n\n{user_prompt}"
    started = time.time()
    try:
        raw = llm.analyze_image(prompt, image_path, task="experience_eval")
        elapsed = round(time.time() - started, 2)
        if not isinstance(raw, dict) or not str(raw.get("risk_type") or "").strip():
            return {"ok": False, "error": f"返回缺少 risk_type：{str(raw)[:160]}",
                    "answer": {}, "seconds": elapsed}
        return {"ok": True, "answer": _normalize_answer(raw), "error": "",
                "seconds": elapsed, "raw": raw}
    except Exception as err:  # noqa: BLE001 - 单个样本失败不该炸掉整轮评测
        return {"ok": False, "error": str(err)[:300], "answer": {},
                "seconds": round(time.time() - started, 2)}


def make_llm(model: str) -> OpenAICompatibleVisionLLM:
    llm = OpenAICompatibleVisionLLM(model=model)
    tuning = MODEL_TUNING.get(model, {})
    if "max_tokens" in tuning:
        llm.max_tokens = tuning["max_tokens"]
    if "reasoning_effort" in tuning:
        llm.reasoning_effort = tuning["reasoning_effort"]
    return llm


# -------------------------------------------------------------------- 指标

def _prf(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def score(rows: Iterable[Dict[str, Any]], labels: List[str]) -> Dict[str, Any]:
    """算指标。

    关键决定：**调用失败的样本算「答错」，不算「没参加考试」**。
    直接 `rows = [r for r in rows if r.get("ok")]` 会把答不出的题从分母里删掉，
    准确率虚高；更糟的是失败率不同的两个条件没法比。
    """
    rows = list(rows)
    total = len(rows)
    correct = sum(1 for r in rows if r.get("ok") and r["pred"] == r["gold"])
    accuracy = correct / total if total else 0.0
    failed = sum(1 for r in rows if not r.get("ok"))

    per_class: Dict[str, Dict[str, Any]] = {}
    f1_scores: List[float] = []
    for label in labels:
        tp = sum(1 for r in rows if r["gold"] == label and r["pred"] == label)
        fp = sum(1 for r in rows if r["gold"] != label and r["pred"] == label)
        fn = sum(1 for r in rows if r["gold"] == label and r["pred"] != label)
        support = sum(1 for r in rows if r["gold"] == label)
        precision, recall, f1 = _prf(tp, fp, fn)
        per_class[label] = {
            "support": support, "tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
        # 只对测试集里真出现过的类求平均：没样本的类 F1 恒为 0，会把 macro 拖成噪声
        if support:
            f1_scores.append(f1)

    macro_f1 = sum(f1_scores) / len(f1_scores) if f1_scores else 0.0

    normal_rows = [r for r in rows if r["gold"] == "normal"]
    false_positives = [r for r in normal_rows if r["pred"] != "normal"]
    fpr = len(false_positives) / len(normal_rows) if normal_rows else 0.0

    risk_rows = [r for r in rows if r["gold"] != "normal"]
    # 失败调用 pred 为空：与 accuracy/per_class recall 一致，必须算漏报
    missed = [r for r in risk_rows if (not r.get("ok")) or r["pred"] == "normal"]
    miss_rate = len(missed) / len(risk_rows) if risk_rows else 0.0

    confusion = Counter((r["gold"], r["pred"]) for r in rows)

    return {
        "total": total,
        "correct": correct,
        "failed": failed,
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "fpr": round(fpr, 4),
        "miss_rate": round(miss_rate, 4),
        "false_positive_ids": [r["id"] for r in false_positives],
        "missed_ids": [r["id"] for r in missed],
        "per_class": per_class,
        "confusion": {f"{g}->{p}": n for (g, p), n in confusion.most_common()},
    }


# ------------------------------------------------------------------ 跑一个模型

def run_model(
    model: str,
    records: List[Dict[str, Any]],
    experience: Dict[str, Any],
    modes: Iterable[str] = MODES,
    concurrency: int = 4,
    sleep: float = 0.0,
    progress: bool = True,
) -> Dict[str, Any]:
    llm = make_llm(model)
    results: Dict[str, Any] = {"model": model, "modes": {}, "errors": []}
    lock = threading.Lock()

    for mode in modes:
        rows: List[Dict[str, Any]] = []
        done = 0

        def work(record: Dict[str, Any]) -> Dict[str, Any]:
            nonlocal done
            image_path = PROJECT_ROOT / record["image"]
            outcome = call_model(
                llm,
                build_system_prompt(record, mode, experience),
                build_user_prompt(record),
                image_path,
            )
            if sleep:
                time.sleep(sleep)
            row = {
                "id": record["id"],
                "sample_id": record.get("sample_id") or record["id"],
                "gold": record["gold"]["risk_type"],
                "confusable": record.get("confusable", False),
                "ok": outcome["ok"],
                "seconds": outcome["seconds"],
                "error": outcome["error"],
                "pred": outcome["answer"].get("risk_type", ""),
                "pred_severity": outcome["answer"].get("severity", ""),
                "pred_evidence": outcome["answer"].get("evidence", ""),
                "gold_evidence": record["gold"].get("evidence", ""),
            }
            with lock:
                done += 1
                if progress:
                    # R3-EXP-02：中文 Windows 重定向 stdout（cp936）时 ✓/✗ 会 UnicodeEncodeError。
                    flag = "OK" if row["ok"] else "FAIL"
                    print(f"  [{model}][{mode}] {done}/{len(records)} {flag} "
                          f"{row['gold']} -> {row['pred'] or row['error'][:60]}",
                          flush=True)
            return row

        with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
            futures = [pool.submit(work, r) for r in records]
            for fut in as_completed(futures):
                rows.append(fut.result())

        rows.sort(key=lambda r: r["id"])
        # 注意：records 是原始 eval 记录，record["gold"] 是 dict，不能直接拿去当标签用
        labels = list(dict.fromkeys(r["gold"]["risk_type"] for r in records))
        metrics = score(rows, labels)
        errors = [{"id": r["id"], "error": r["error"]} for r in rows if not r["ok"]]
        # R3-EXP-04：对全部 rows 求均值（失败/超时行也计时；只算 ok 会系统性低估）
        avg_seconds = round(sum(r["seconds"] for r in rows) / len(rows), 2) if rows else 0.0
        results["modes"][mode] = {
            "metrics": metrics,
            "rows": rows,
            "errors": errors,
            "avg_seconds": avg_seconds,
        }
        results["errors"].extend({"mode": mode, **e} for e in errors)

    return results


# ------------------------------------------------------------------ 报告输出

def _delta(with_exp: float, zero: float) -> str:
    diff = with_exp - zero
    if abs(diff) < 0.0005:
        return "±0"
    return f"{diff:+.3f}"


def render_markdown(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    meta = payload["meta"]
    lines.append("# 跨模型经验继承评测")
    lines.append("")
    lines.append(f"- 生成时间：{meta['generated_at']}")
    lines.append(f"- 测试集：`{meta['eval_file']}`（{meta['total_records']} 张，全部未进入经验包）")
    if meta.get("subset"):
        lines.append(f"- ⚠ 本报告为 --limit {meta.get('limit')} 的分层抽样**子集**（评测 {meta.get('evaluated_records', meta['total_records'])} 张 / 全量 {meta['total_records']} 张，非全量评测）。")
    lines.append(f"- 经验包：教训 {meta['lessons']} 条 / 硬负样本 {meta['hard_negatives']} 条 / "
                 f"规则 {meta['rules']} 条 / 提示块 {meta['prompt_chars']} 字符")
    lines.append(f"- 模型：{', '.join(r['model'] for r in payload['results'])}")
    lines.append("")
    _totals = set()
    _classes = set()
    for _result in payload["results"]:
        for _mode in MODES:
            _block = _result["modes"].get(_mode)
            if not _block:
                continue
            _m = _block.get("metrics") or {}
            _totals.add(int(_m.get("total") or 0))
            _classes.update(k for k, v in (_m.get("per_class") or {}).items()
                            if v.get("support"))
            break
    _total = next(iter(_totals)) if len(_totals) == 1 else 0
    lines.append("指标说明：**fpr** = 正常画面被误报成风险的比例；"
                 "**miss_rate** = 真风险未被正确识别（判 normal 或调用失败）的比例；"
                 f"**macro_f1** 对 {len(_classes)} 个有金标准样本的类别求平均（无类别被排除）。")
    lines.append("")
    if _total:
        lines.append(f"> 失败调用按**答错**计入分母，分母恒为 {_total}，因此各行 acc 可直接比较。")
    else:
        lines.append("> 失败调用按**答错**计入分母；各条件分母见总表。")
    lines.append("")

    lines.append("## 总表")
    lines.append("")
    lines.append("| 模型 | 条件 | acc | macro-F1 | fpr | miss_rate | 平均耗时 | 失败 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block:
                continue
            m = block["metrics"]
            lines.append(
                f"| {result['model']} | {mode} | {m['accuracy']:.3f} | {m['macro_f1']:.3f} | "
                f"{m['fpr']:.3f} | {m['miss_rate']:.3f} | {block['avg_seconds']}s | "
                f"{len(block['errors'])} |"
            )
    lines.append("")
    lines.append("> 调用失败的样本按**答错**计入分母。把它们从分母里删掉会让准确率虚高，"
                 "而且失败率不同的两个条件就没法比了。")
    lines.append("")

    lines.append("## 经验包带来的变化（with_exp - zero_shot）")
    lines.append("")
    lines.append("| 模型 | Δacc | 95% CI（acc） | McNemar p | Δmacro-F1 | Δfpr | Δmiss_rate | 结论 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    acc_deltas: List[float] = []
    for result in payload["results"]:
        zero = result["modes"].get("zero_shot")
        exp = result["modes"].get("with_exp")
        if not zero or not exp:
            continue
        z, e = zero["metrics"], exp["metrics"]
        d_acc = e["accuracy"] - z["accuracy"]
        d_f1 = e["macro_f1"] - z["macro_f1"]
        d_fpr = e["fpr"] - z["fpr"]
        d_miss = e["miss_rate"] - z["miss_rate"]
        n_total = z["total"]
        n_normal = z["per_class"].get("normal", {}).get("support", 0) or 1
        n_risk = max(1, n_total - (z["per_class"].get("normal", {}).get("support", 0) or 0))
        # 配对 bootstrap：不配对会高估方差，两个条件跑的是同一批图
        observed, lo, hi = bootstrap_ci(zero["rows"], exp["rows"], "accuracy")
        mc = mcnemar(zero["rows"], exp["rows"])
        verdict = _verdict(d_acc, d_f1, d_fpr, n_total, n_normal, n_risk, lo, hi, d_miss,
                           mc_p=mc["p_value"])
        acc_deltas.append(d_acc)
        ci = f"[{lo:+.3f}, {hi:+.3f}]" + (" ✱" if lo > 0 or hi < 0 else "")
        p_txt = f"{mc['p_value']:.3f}" + (" ✱" if mc["significant"] else "")
        lines.append(
            f"| {result['model']} | {_delta(e['accuracy'], z['accuracy'])} | {ci} | {p_txt} | "
            f"{_delta(e['macro_f1'], z['macro_f1'])} | "
            f"{_delta(e['fpr'], z['fpr'])} | "
            f"{_delta(e['miss_rate'], z['miss_rate'])} | {verdict} |"
        )
    lines.append("")
    lines.append("> `✱` 表示统计上站得住（CI 不含 0，或 McNemar p<0.05）。"
                 + (f"{_total} 张图里多对 2 张就是 {2 / _total:+.3f}，看起来像提升，"
                    "但重采样时这 2 张很可能不在样本里。" if _total else ""))
    lines.append("")

    # 跨模型符号检验：单个模型的 +2 张可能是运气，但方向一致性本身是证据
    if len(acc_deltas) >= 3:
        sign = sign_test_across_models(acc_deltas)
        lines.append("### 跨模型一致性检验")
        lines.append("")
        lines.append(
            f"{sign['n_models']} 个模型中：**{sign['improved']} 个变好**、"
            f"{sign['worsened']} 个变差、{sign['tied']} 个持平；"
            f"符号检验 p = {sign['p_value']:.4f}"
            + ("（显著）" if sign["significant"] else "（不显著）")
        )
        lines.append("")
        lines.append(
            "> 单个模型多对 2 张可能只是运气。但不同厂商、不同架构的模型"
            "**犯同样的错、又被同一份经验包同样地纠正**，这个方向一致性本身"
            "就是「经验包抓住了模型共性盲点」的证据——这比单模型的 CI 更有说服力。"
        )
        lines.append("")

    lines.append("### 逐条翻转明细（McNemar 用）")
    lines.append("")
    lines.append("| 模型 | 改对 | 改错 | 净增 | p |")
    lines.append("|---|---|---|---|---|")
    for result in payload["results"]:
        zero = result["modes"].get("zero_shot")
        exp = result["modes"].get("with_exp")
        if not zero or not exp:
            continue
        mc = mcnemar(zero["rows"], exp["rows"])
        lines.append(
            f"| {result['model']} | {mc['b']} | {mc['c']} | {mc['b'] - mc['c']:+d} | "
            f"{mc['p_value']:.3f} |"
        )
    lines.append("")

    lines.append("## 逐类 F1（with_exp）")
    lines.append("")
    labels = list(payload["meta"]["labels"])
    header = "| 模型 | " + " | ".join(labels) + " |"
    lines.append(header)
    lines.append("|" + "---|" * (len(labels) + 1))
    for result in payload["results"]:
        exp = result["modes"].get("with_exp")
        if not exp:
            continue
        cells = [f"{exp['metrics']['per_class'][l]['f1']:.2f}" for l in labels]
        lines.append(f"| {result['model']} | " + " | ".join(cells) + " |")
    lines.append("")

    lines.append("## 误报最集中的样本（with_exp，被 ≥2 个模型误报）")
    lines.append("")
    counter: Counter = Counter()
    for result in payload["results"]:
        exp = result["modes"].get("with_exp")
        if not exp:
            continue
        for row in exp["rows"]:
            if row["ok"] and row["gold"] == "normal" and row["pred"] != "normal":
                counter[(row["id"], row["gold_evidence"][:80])] += 1
    hard = [(k, n) for k, n in counter.most_common() if n >= 2]
    if hard:
        lines.append("| 样本 | 误报模型数 | 人工标注依据 |")
        lines.append("|---|---|---|")
        for (rid, ev), n in hard:
            lines.append(f"| {rid} | {n} | {ev} |")
    else:
        lines.append("无（没有样本被两个以上模型同时误报）")
    lines.append("")

    lines.append("## 失败调用")
    lines.append("")
    any_error = False
    for result in payload["results"]:
        # R3-EXP-03：整模型失败（run_model 抛错 → modes 为空）必须写进报告，不能只列模型名。
        top_errors = result.get("errors") or []
        if top_errors and not result.get("modes"):
            any_error = True
            lines.append(f"### {result.get('model', '?')}（整模型失败）")
            lines.append("")
            for err in top_errors[:10]:
                lines.append(f"- {err.get('error') if isinstance(err, dict) else err}")
            lines.append("")
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block or not block["errors"]:
                continue
            any_error = True
            lines.append(f"### {result['model']} / {mode}（{len(block['errors'])} 条）")
            lines.append("")
            for err in block["errors"][:10]:
                lines.append(f"- `{err['id']}`：{err['error']}")
            lines.append("")
    if not any_error:
        lines.append("无")
        lines.append("")

    return "\n".join(lines)


def _verdict(d_acc: float, d_f1: float, d_fpr: float,
             n_total: int = 43, n_normal: int = 25, n_risk: int = 18,
             ci_lo: Optional[float] = None, ci_hi: Optional[float] = None,
             d_miss: Optional[float] = None,
             mc_p: Optional[float] = None, alpha: float = 0.05) -> str:
    """给非技术读者的一句话结论。

    判据的第一关是**统计显著性**，不是「涨了多少」。
    43 张图里多对 2 张就是 +0.046 acc，看起来像提升，但 bootstrap 区间
    通常跨过 0——这种差异不能当结论，只能当观察。先过 CI 这一关，
    再看方向，才不会被噪声牵着走。

    第二关是阈值必须随样本量缩放：normal 只有 25 张时，1 张图误报就让
    fpr 动 0.04，用固定的 0.02 阈值等于「任何一次抖动都判有害」。

    第三关是**漏报的权重高于误报**。这是安全场景的代价结构决定的：
    误报的代价是一次人工复核（几十秒，且系统本就该有复核环节），
    漏报的代价是隐患没被发现，可能直接导致人身伤害且不可逆。
    旧版判据对 fpr 恶化 1 张图就一票否决、对 miss_rate 恶化完全不罚，
    结果把「少 1 张漏报」的模型判成有害、「多 1 张漏报」的模型判成受益，
    方向是反的。现在漏报恶化会直接压过任何误报改善。
    """
    # 1 张图在各自分母上造成的指标变化量
    fpr_step = 1.0 / max(1, n_normal)
    acc_step = 1.0 / max(1, n_total)
    miss_step = 1.0 / max(1, n_risk)
    # 门槛取 1.5 张，给「同一张图换个说法」留一点余量
    fpr_noise = 1.5 * fpr_step
    acc_noise = 1.5 * acc_step
    miss_noise = 1.5 * miss_step

    # 安全优先（在任何显著性门槛之前）：漏报实质变多直接判差，
    # 不能因为 accuracy CI 跨 0 就被「差异在噪声内」吞掉。
    if d_miss is not None and d_miss > miss_noise:
        extra = d_miss / miss_step
        return f"⚠ 漏报变多（+{extra:.0f} 张真风险被判正常），安全代价高于误报改善"

    # 统计显著性：accuracy CI 不含 0，或 McNemar 精确检验 p<alpha。
    ci_significant = (
        ci_lo is not None and ci_hi is not None and (ci_lo > 0 or ci_hi < 0)
    )
    mc_significant = mc_p is not None and mc_p < alpha
    significant = ci_significant or mc_significant
    if not significant:
        if ci_lo is None and mc_p is None:
            return "— 无置信区间，不下结论"
        return "— 差异在噪声内（CI 跨 0）"

    # 过了显著性检验，再看方向和幅度
    if d_fpr > fpr_noise and d_acc < acc_noise:
        return f"⚠ 误报变多（+{d_fpr / fpr_step:.0f} 张），且准确率未升"
    # R2-EXP-01：准确率显著下降必须优先于任何 F1 单项收益——不能被 OR 的 d_f1 分支压过。
    if d_acc <= -2 * acc_step:
        return f"❌ 变差（{d_acc / acc_step:+.0f} 张，统计显著）"
    if d_acc >= 3 * acc_step and d_f1 >= 0.03:
        return f"✅ 明显受益（+{d_acc / acc_step:.0f} 张，统计显著）"
    if d_acc >= 2 * acc_step or (d_acc >= 0 and d_f1 >= 0.02):
        return f"✅ 小幅受益（+{d_acc / acc_step:.0f} 张，统计显著）"
    return "— 有显著差异但幅度很小"


def _metric_value(
    by_id: Dict[str, Dict[str, Any]],
    ids: List[str],
    metric: str,
) -> float:
    """按 `score()` 的口径算一个指标，供 bootstrap 重采样调用。

    必须与 `score()` 完全一致，否则区间是围绕另一个统计量算的，
    「CI 是否跨 0」这个判定就跟报告表格里的数字对不上。
    特别是 accuracy：调用失败（`ok=False`）算答错，不能算对。
    """
    if metric == "accuracy":
        return sum(
            1 for i in ids if by_id[i].get("ok") and by_id[i]["pred"] == by_id[i]["gold"]
        ) / len(ids)
    if metric == "fpr":
        normal = [i for i in ids if by_id[i]["gold"] == "normal"]
        if not normal:
            return 0.0
        return sum(1 for i in normal if by_id[i]["pred"] != "normal") / len(normal)
    raise ValueError(f"未支持的指标：{metric}")


def bootstrap_ci(
    rows_zero: List[Dict[str, Any]],
    rows_exp: List[Dict[str, Any]],
    metric: str = "accuracy",
    n_boot: int = 10000,
    seed: int = 20261204,
) -> Tuple[float, float, float]:
    """配对 bootstrap：Δ(metric) 的 95% 置信区间。

    为什么必须做这个：43 张图里多对 2 张就是 +0.046 acc，
    看起来像「受益」，但重采样时这 2 张很可能不在样本里，区间会跨过 0。
    没有区间，任何「涨了多少」的说法都是不可证的。

    配对重采样（同一批索引同时取两个条件的结果），因为两个条件跑的是同一批图，
    不配对会高估方差。
    """
    import random

    by_id_zero = {r["id"]: r for r in rows_zero}
    by_id_exp = {r["id"]: r for r in rows_exp}
    common = [i for i in by_id_zero if i in by_id_exp]
    if not common:
        return (0.0, 0.0, 0.0)

    def value(ids: List[str]) -> float:
        return _metric_value(by_id_zero, ids, metric)

    def value_exp(ids: List[str]) -> float:
        return _metric_value(by_id_exp, ids, metric)

    observed = value_exp(common) - value(common)
    rng = random.Random(seed)
    deltas: List[float] = []
    n = len(common)
    for _ in range(n_boot):
        sample = [common[rng.randrange(n)] for _ in range(n)]
        deltas.append(value_exp(sample) - value(sample))
    deltas.sort()
    lo = deltas[int(0.025 * n_boot)]
    hi = deltas[int(0.975 * n_boot) - 1]
    return (round(observed, 4), round(lo, 4), round(hi, 4))


def mcnemar(
    rows_zero: List[Dict[str, Any]],
    rows_exp: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """McNemar 配对检验：经验包让「原本答错、现在答对」的图，显著多于反过来吗？

    为什么单看 bootstrap CI 不够：CI 在 n=43 时很宽，会漏掉「方向一致但幅度小」
    的真实效应。McNemar 只看**不一致的那几对**（一正一反），检验力比 CI 高，
    因为它把「两个条件都对/都错」的图排除掉了，那些图不携带差异信息。

    用精确二项检验而不是卡方近似：不一致对数通常只有个位数，
    卡方近似在这种小样本下会严重高估显著性。
    """
    from math import comb

    by_id_zero = {r["id"]: r for r in rows_zero}
    by_id_exp = {r["id"]: r for r in rows_exp}
    common = [i for i in by_id_zero if i in by_id_exp]

    # b: 零样本错、经验包对；c: 零样本对、经验包错
    b = c = 0
    flipped_up: List[str] = []
    flipped_down: List[str] = []
    for i in common:
        zero_ok = by_id_zero[i].get("ok") and by_id_zero[i]["pred"] == by_id_zero[i]["gold"]
        exp_ok = by_id_exp[i].get("ok") and by_id_exp[i]["pred"] == by_id_exp[i]["gold"]
        if not zero_ok and exp_ok:
            b += 1
            flipped_up.append(i)
        elif zero_ok and not exp_ok:
            c += 1
            flipped_down.append(i)

    n = b + c
    if n == 0:
        return {
            "b": 0, "c": 0, "n_discordant": 0,
            "p_value": 1.0, "significant": False,
            "flipped_up": [], "flipped_down": [],
            "note": "两个条件完全一致，没有不一致对",
        }

    # 精确二项检验（双侧）：P(X <= min(b,c)) * 2，X ~ Binomial(n, 0.5)
    k = min(b, c)
    tail = sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    p_value = min(1.0, 2 * tail)
    return {
        "b": b, "c": c, "n_discordant": n,
        "p_value": round(p_value, 4),
        "significant": p_value < 0.05,
        "flipped_up": flipped_up,
        "flipped_down": flipped_down,
        "note": (
            f"净增 {b - c} 张（改对 {b}、改错 {c}）"
            + ("，显著" if p_value < 0.05 else "，不显著")
        ),
    }


def sign_test_across_models(deltas: List[float]) -> Dict[str, Any]:
    """跨模型符号检验：经验包让大多数模型变好了吗？

    单看一个模型的 +2 张可能是运气，但 7 个模型里有 5 个方向一致，
    这个「一致性」本身就是证据——不同厂商、不同架构的模型犯同样的错、
    又同样被经验包纠正，说明经验包确实抓住了这些模型的共性盲点。

    零假设：经验包对模型没有方向性影响（好/坏各半）。
    """
    from math import comb

    improved = sum(1 for d in deltas if d > 0)
    worsened = sum(1 for d in deltas if d < 0)
    tied = sum(1 for d in deltas if d == 0)
    n = improved + worsened
    if n == 0:
        return {"improved": 0, "worsened": 0, "tied": tied,
                "p_value": 1.0, "significant": False}

    k = min(improved, worsened)
    tail = sum(comb(n, i) for i in range(k + 1)) / (2 ** n)
    p_value = min(1.0, 2 * tail)
    return {
        "improved": improved, "worsened": worsened, "tied": tied,
        "n_models": len(deltas),
        "p_value": round(p_value, 4),
        "significant": p_value < 0.05,
    }


# ---------------------------------------------------------------------- 主流程

def recompute(json_path: Path) -> int:
    """从已有评测 JSON 重算指标并重出报告，不重新调模型。

    为什么需要这个：改了 `score()` 的口径（比如失败样本计入分母）或
    `_verdict()` 的阈值之后，重跑 600 次模型调用是浪费钱和时间。
    原始逐条预测都在 JSON 里，直接重算即可，还保证了两次报告可比。
    """
    json_path = Path(json_path)
    if not json_path.exists():
        raise SystemExit(f"找不到 {json_path}")
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    # 用原始 rows 重算每个条件的指标；labels 从数据里推，保持与原来一致
    all_golds = []
    for result in payload.get("results", []):
        for block in result.get("modes", {}).values():
            all_golds.extend(r["gold"] for r in block.get("rows", []))
    labels = list(dict.fromkeys(all_golds))
    payload["meta"]["labels"] = labels

    for result in payload.get("results", []):
        for mode, block in result.get("modes", {}).items():
            rows = block.get("rows", [])
            if not rows:
                continue
            block["metrics"] = score(rows, labels)
            block["errors"] = [{"id": r["id"], "error": r["error"]} for r in rows if not r.get("ok")]

    payload["meta"]["recomputed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    payload["meta"]["recompute_note"] = (
        "指标已用当前 score() 口径重算（失败样本计入分母）；"
        "预测结果本身来自原始运行，未重新调用模型。"
    )

    out_json = json_path.with_name(json_path.stem + "_recomputed.json")
    out_md = json_path.with_name(json_path.stem + "_recomputed.md")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text(render_markdown(payload), encoding="utf-8")

    print(render_markdown(payload))
    print(f"\n已写入：{out_json}")
    print(f"已写入：{out_md}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")  # R3-EXP-02：cp936 重定向不得崩
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="跨模型经验继承评测")
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS),
                        help="逗号分隔；all 表示全部默认模型")
    parser.add_argument("--modes", default=",".join(MODES),
                        help="zero_shot,with_exp 的任意组合")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 条（冒烟测试）")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--sleep", type=float, default=0.0, help="每次调用后额外等待秒数")
    parser.add_argument("--out", default="", help="报告输出目录，默认 reports/experience_eval")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument(
        "--recompute", default="",
        help="不调模型，从已有 eval_*.json 重算指标并重出报告（改了 score/_verdict 后用这个）",
    )
    args = parser.parse_args(argv)

    if args.recompute:
        return recompute(Path(args.recompute))

    models = DEFAULT_MODELS if args.models.strip() == "all" else [
        m.strip() for m in args.models.split(",") if m.strip()
    ]
    modes = tuple(m.strip() for m in args.modes.split(",") if m.strip())
    for mode in modes:
        if mode not in MODES:
            raise SystemExit(f"未知模式 {mode}，可选 {MODES}")

    records = load_eval_records()
    _total_available = len(records)  # R9-C-03：subset 要在切片之前判
    if args.limit:
        records = stratified_limit(records, args.limit)
    experience = load_experience()
    labels = list(dict.fromkeys(r["gold"]["risk_type"] for r in records))

    started = time.time()
    results = []
    for model in models:
        print(f"\n===== {model} =====", flush=True)
        try:
            results.append(run_model(
                model, records, experience, modes=modes,
                concurrency=args.concurrency, sleep=args.sleep,
                progress=not args.quiet,
            ))
        except Exception as err:  # noqa: BLE001 - 一个模型挂了不影响其他模型
            print(f"  模型 {model} 整体失败：{err}", flush=True)
            results.append({"model": model, "modes": {}, "errors": [{"error": str(err)}]})

    payload = {
        "meta": {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "eval_file": "dataset/eval_test.jsonl",
            "total_records": _total_available,  # R10-B-04：全量总数（不是 --limit 切片后）
            "evaluated_records": len(records),
            # R3-EXP-07：--limit 抽样要能看出来（否则 10 条冒烟写成全量）
            "limit": int(args.limit or 0),
            "subset": bool(args.limit and args.limit > 0 and args.limit < _total_available),
            "record_ids": [r.get("id") for r in records],
            "lessons": len(experience.get("confusion_lessons", [])),
            "hard_negatives": len(experience.get("hard_negatives", [])),
            "rules": len(experience.get("rules", [])),
            "prompt_chars": len(experience.get("prompt_block_full") or experience.get("prompt_block", "")),
            "labels": labels,
            "elapsed_seconds": round(time.time() - started, 1),
        },
        "results": results,
    }

    out_dir = Path(args.out) if args.out else REPORT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    json_path = out_dir / f"eval_{stamp}.json"
    md_path = out_dir / f"eval_{stamp}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(payload), encoding="utf-8")

    print("\n" + render_markdown(payload))
    print(f"\n已写入：{json_path}")
    print(f"已写入：{md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

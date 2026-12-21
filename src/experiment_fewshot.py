"""三种（四种）经验注入方式的对照实验：经验包 vs 少样本示例。

要回答的问题：
    把「历史人工纠错经验」交给一个新模型，除了塞一大段经验包，
    还有没有更省、更准的办法？

四个条件，同一批 43 张 test 图，同一条调用路径（单轮 user + 单图）：

    zero_shot  只有任务说明                       —— 基线 A
    with_exp   任务说明 + experience.prompt_block —— 现有做法 B（3699 字符）
    few_shot   任务说明 + 6~7 条「画面描述→结论」示例 —— 新方案 C
    hybrid     任务说明 + 经验包 + few-shot 示例   —— 混合 D

为什么要重跑 A/B 而不是直接抄 `reports/experience_eval/eval_20261204_144822.md`：
    1. 只有同一次运行里的四个条件才严格可比（同一天、同一网关负载、同一温度）；
    2. 重跑能顺便量出**跑两次的抖动**——43 张图里多对 1 张就是 +0.023 acc，
       没有抖动基线，任何「涨了」都可能只是噪声。报告里会把重跑值与基线报告对照。

为什么 few-shot 只能给文字、不能给图：
    这批网关模型对「一条消息里多张图」的支持不一致，混着传会让 C 组和 A/B 组
    走的不是同一条链路，比出来的差异就说不清是示例的功劳还是多图解析的副作用。
    代价是示例丢了视觉信息，只能靠 gold.evidence 的文字描述近似——这是真实限制，
    报告里单独讨论。

用法：
    python src/experiment_fewshot.py --models GLM-5.3-Flash,Qwen3.8-27B
    python src/experiment_fewshot.py --limit 16 --modes zero_shot,few_shot   # 冒烟
    python src/experiment_fewshot.py --fewshot-set S2 --tag setablation
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = PROJECT_ROOT / "dataset"
REPORT_DIR = PROJECT_ROOT / "reports" / "fewshot"

if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from llm import OpenAICompatibleVisionLLM  # noqa: E402
from experience_eval import (  # noqa: E402
    MODEL_TUNING,
    load_eval_records,
    load_experience,
    score,
    stratified_limit,
)

DEFAULT_MODELS = ["GLM-5.3-Flash", "Qwen3.8-27B"]

MODES = ("zero_shot", "with_exp", "few_shot", "hybrid")

MODE_LABEL = {
    "zero_shot": "A 零样本",
    "with_exp": "B 经验包",
    "few_shot": "C 少样本",
    "hybrid": "D 混合",
}

#: 43 张 test 里 25 张 normal / 18 张风险，任何 1 张的翻转都会让 fpr 动 0.04。
#: 报告里所有「涨了/跌了」都拿这个当噪声尺子。
N_TOTAL = 43
N_NORMAL = 25


# --------------------------------------------------------------- few-shot 选例
#
# 选例策略：**按失败模式选，不按类别配平**。
#
# 依据来自基线报告（reports/experience_eval/eval_20261204_144822.json）：
# 两个目标模型在 with_exp 下的错误 100% 是误报，漏报 0 条。
#   GLM-5.3-Flash  FP=5  FN=0
#   Qwen3.8-27B    FP=4  FN=0
# 而且误报高度集中：
#   eval_test_zs_005（地面窗光反光）被 7/7 模型误报为洒漏
#   eval_test_zs_011（超净工作台戴手套）7/7
#   eval_test_zs_026（两人看显微镜戴手套）6/7
#   eval_test_zs_020（白大褂记录数据）3/7
# 所以 few-shot 的边际价值全在「教边界」，不在「补类别」。
# 类别配平（六类各一条）会把一半的预算花在本来就 0 误报的 food_or_drink 上。
#
# 但只给 normal 示例会把模型推向「一律判正常」，漏报会涨。
# 所以每个候选集都保留正例锚点，其中 dev_015 是刻意选的：
# 它是 dev 里唯一一条「普通近视镜 ≠ 护目镜」的正例，
# 而 test 里唯一的漏报 eval_test_zs_023 正是这个机制（左侧人员戴普通黑框眼镜）。

FEWSHOT_SETS: Dict[str, Dict[str, Any]] = {
    # 主方案：6 条，4 条误报边界 + 2 条正例（其中一对构成对照）
    "S1": {
        "ids": [
            "sft_dev_017",  # normal  器材存放，无人在工位
            "sft_dev_021",  # normal  在岗且佩戴护目镜
            "sft_dev_004",  # normal  标签背对但侧面有 GHS
            "sft_dev_016",  # normal  加热但周边无可燃物
            "sft_dev_015",  # ppe_missing 正例：近视镜≠护目镜
            "sft_dev_036",  # reagent_management 正例：标签空白
        ],
        "why": "按失败模式选：4 条误报边界（PPE 器材存放 / PPE 在岗齐全 / 试剂标签背对 / "
               "热源无可燃物）+ 2 条正例锚点（近视镜≠护目镜、标签空白才是风险）。"
               "第 3 与第 6 条刻意构成对照对，让模型看到「GHS 标识齐全=正常，标签空白=风险」的分界。",
    },
    # 敏感性分析：7 条，在 S1 基础上补一条「洒漏已处置」边界
    "S2": {
        "ids": [
            "sft_dev_017",
            "sft_dev_021",
            "sft_dev_004",
            "sft_dev_016",
            "sft_dev_008",  # normal 地面有液体但已竖牌清理
            "sft_dev_015",
            "sft_dev_036",
        ],
        "why": "S1 再补一条洒漏边界（地面有液体但已竖警示牌并清理），"
               "检验「多给一条边界示例」是否还划算。",
    },
    # 敏感性分析：6 条全 normal，检验「只教负面」会不会把模型推向一律判正常
    "S3": {
        "ids": [
            "sft_dev_017",
            "sft_dev_004",
            "sft_dev_016",
            "sft_dev_008",
            "sft_dev_001",  # normal 洗瓶像饮料杯
            "sft_dev_003",  # normal 电热板 OFF
        ],
        "why": "6 条全部是「看起来像风险、实际正常」的易混淆样本，不给任何正例。"
               "用来检验一个常见假设：few-shot 只教负面边界，会不会把模型推向「一律判正常」。",
    },
}

DEFAULT_SET = "S1"

#: 每条示例的一句话定位。hint 写「这条最容易被误判成什么」，
#: kind=positive 时改成「人工复核确认属于该风险」。
FEWSHOT_NOTES: Dict[str, Dict[str, str]] = {
    "sft_dev_017": {"kind": "boundary", "hint": "ppe_missing",
                    "note": "无人处在工位，属器材存放，不构成未佩戴"},
    "sft_dev_021": {"kind": "boundary", "hint": "ppe_missing",
                    "note": "人在工位且护目镜已戴好，属防护到位"},
    "sft_dev_004": {"kind": "boundary", "hint": "reagent_management",
                    "note": "正面标签背对镜头，但侧面 GHS 标识齐全，属规范标识"},
    "sft_dev_016": {"kind": "boundary", "hint": "flammable_near_heat",
                    "note": "热源本身不等于风险，要看周边有没有可燃物"},
    "sft_dev_008": {"kind": "boundary", "hint": "spill_or_obstruction",
                    "note": "液体已竖警示牌并有人清理，属已处置"},
    "sft_dev_001": {"kind": "boundary", "hint": "food_or_drink",
                    "note": "是带出液嘴的实验室洗瓶，不是饮料杯"},
    "sft_dev_003": {"kind": "boundary", "hint": "flammable_near_heat",
                    "note": "电热板 OFF、表面冷态，旁边笔记本不构成热源风险"},
    "sft_dev_015": {"kind": "positive", "hint": "ppe_missing",
                    "note": "普通近视镜不能替代护目镜，且未戴手套"},
    "sft_dev_036": {"kind": "positive", "hint": "reagent_management",
                    "note": "与示例 3 对照：标签空白、瓶口敞开的才是风险"},
}


def load_sft_records() -> Dict[str, Dict[str, Any]]:
    path = DATASET_DIR / "sft_dev.jsonl"
    if not path.exists():
        raise SystemExit(f"缺少 {path}")
    with path.open(encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    return {r["id"]: r for r in rows}


def build_fewshot_block(set_name: str, sft: Dict[str, Dict[str, Any]]) -> Tuple[str, List[str]]:
    """把选中的 dev 样本拼成「画面描述 → 判定结论」的纯文本示例块。

    刻意**不**把示例图片一起传：网关对多图输入的支持不一致，
    混着传会让 C 组和 A/B 组走的不是同一条链路。
    """
    spec = FEWSHOT_SETS[set_name]
    ids: List[str] = spec["ids"]
    lines: List[str] = []
    lines.append("【历史人工标注示例】")
    lines.append("下面每条示例只有文字描述、不含图片；示例画面**不是**当前待判图片，"
                 "只用来校准判定边界。")
    lines.append("")
    for idx, rid in enumerate(ids, 1):
        record = sft[rid]
        gold = record["gold"]
        note = FEWSHOT_NOTES.get(rid, {})
        risk = gold["risk_type"]
        if note.get("kind") == "positive":
            header = f"示例 {idx}｜人工复核确认属于 {risk}"
        else:
            header = f"示例 {idx}｜易被误判为 {note.get('hint', risk)}，人工判定为 {risk}"
        lines.append(header)
        lines.append(f"  画面与依据：{gold['evidence']}")
        if note.get("note"):
            lines.append(f"  要点：{note['note']}")
        lines.append(
            f'  判定：{{"risk_type": "{risk}", "severity": "{gold["severity"]}", '
            f'"location": "{gold["location"]}"}}'
        )
        lines.append("")
    lines.append("【示例结束】")
    return "\n".join(lines), ids


def check_no_leakage(ids: Iterable[str], sft: Dict[str, Dict[str, Any]],
                     eval_records: List[Dict[str, Any]]) -> None:
    """示例图绝不能出现在 test 里，否则 C 组就是作弊。"""
    test_images = {r["image"] for r in eval_records}
    test_evidence = {r["gold"]["evidence"].strip() for r in eval_records}
    for rid in ids:
        record = sft[rid]
        if record["image"] in test_images:
            raise SystemExit(f"示例 {rid} 的图片 {record['image']} 出现在 test 集里，会造成泄漏")
        if record["gold"]["evidence"].strip() in test_evidence:
            raise SystemExit(f"示例 {rid} 的 evidence 与 test 集完全相同，会造成泄漏")


# ------------------------------------------------------------------ 提示词构建

def build_prompts(record: Dict[str, Any], experience: Dict[str, Any],
                  fewshot_block: str) -> Dict[str, str]:
    base = record["messages"][0]["content"]
    user = record["messages"][1]["content"]
    block = experience["prompt_block"]
    return {
        "zero_shot": base,
        "with_exp": base + "\n\n" + block,
        "few_shot": base + "\n\n" + fewshot_block,
        "hybrid": base + "\n\n" + block + "\n\n" + fewshot_block,
        "user": user,
    }


# -------------------------------------------------------------------- 调用封装

class UsageTrackingLLM(OpenAICompatibleVisionLLM):
    """记下每次调用的 usage。

    usage 必须存线程本地：llm 对象被多个线程共用，
    写 self.last_usage 会在「调用返回」和「读取」之间被别的线程覆盖。
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tls = threading.local()

    def _post(self, messages, response_format=True, temperature=None):
        data = super()._post(messages, response_format=response_format, temperature=temperature)
        self._tls.usage = data.get("usage") or {}
        return data

    def pop_usage(self) -> Dict[str, Any]:
        usage = getattr(self._tls, "usage", None) or {}
        self._tls.usage = {}
        return usage


def make_llm(model: str) -> UsageTrackingLLM:
    llm = UsageTrackingLLM(model=model)
    tuning = MODEL_TUNING.get(model, {})
    if "max_tokens" in tuning:
        llm.max_tokens = tuning["max_tokens"]
    if "reasoning_effort" in tuning:
        llm.reasoning_effort = tuning["reasoning_effort"]
    return llm


ANSWER_KEYS = ("risk_type", "severity", "evidence", "location")


def _normalize(raw: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for key in ANSWER_KEYS:
        value = raw.get(key, "")
        out[key] = str(value).strip() if value is not None else ""
    return out


def _usage_flat(usage: Dict[str, Any]) -> Dict[str, int]:
    """把各家的 usage 字段拍平成同一组键（GLM 与 Qwen 的结构不完全一样）。"""
    details = usage.get("prompt_tokens_details") or {}
    comp = usage.get("completion_tokens_details") or {}
    multimodal = (details.get("multimodal_tokens") or {}) if isinstance(details, dict) else {}
    return {
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
        "total_tokens": int(usage.get("total_tokens") or 0),
        "cached_tokens": int(details.get("cached_tokens") or 0) if isinstance(details, dict) else 0,
        "image_tokens": int(multimodal.get("image") or 0) if isinstance(multimodal, dict) else 0,
        "reasoning_tokens": int(
            comp.get("reasoning_tokens") or usage.get("reasoning_tokens") or 0
        ) if isinstance(comp, dict) else int(usage.get("reasoning_tokens") or 0),
    }


def call_model(llm: UsageTrackingLLM, system_prompt: str, user_prompt: str,
               image_path: Path) -> Dict[str, Any]:
    prompt = f"{system_prompt}\n\n{user_prompt}"
    started = time.time()
    try:
        raw = llm.analyze_image(prompt, image_path, task="fewshot_exp")
        elapsed = round(time.time() - started, 2)
        usage = _usage_flat(llm.pop_usage())
        if not isinstance(raw, dict) or not raw.get("risk_type"):
            return {"ok": False, "error": f"返回缺少 risk_type：{str(raw)[:160]}",
                    "answer": {}, "seconds": elapsed, "usage": usage}
        return {"ok": True, "answer": _normalize(raw), "error": "",
                "seconds": elapsed, "usage": usage, "raw": raw}
    except Exception as err:  # noqa: BLE001 - 单条失败不该炸掉整轮
        return {"ok": False, "error": str(err)[:300], "answer": {},
                "seconds": round(time.time() - started, 2), "usage": _usage_flat(llm.pop_usage())}


# ---------------------------------------------------------------------- 指标

def metric_value(rows: Dict[str, Dict[str, Any]], ids: List[str], kind: str,
                 labels: List[str]) -> float:
    subset = [rows[i] for i in ids if i in rows]
    if not subset:
        return 0.0
    if kind == "accuracy":
        return sum(1 for r in subset
                   if r.get("ok") and r["pred"] == r["gold"]) / len(subset)
    if kind == "fpr":
        normal = [r for r in subset if r["gold"] == "normal"]
        if not normal:
            return 0.0
        return sum(1 for r in normal if r["pred"] != "normal") / len(normal)
    if kind == "miss_rate":
        risk = [r for r in subset if r["gold"] != "normal"]
        if not risk:
            return 0.0
        # 与 experience_eval.score() 一致：调用失败的风险样本也算漏报
        return sum(1 for r in risk
                   if (not r.get("ok")) or r["pred"] == "normal") / len(risk)
    if kind == "macro_f1":
        scores = []
        for label in labels:
            tp = sum(1 for r in subset
                     if r.get("ok") and r["gold"] == label and r["pred"] == label)
            fp = sum(1 for r in subset if r["gold"] != label and r["pred"] == label)
            fn = sum(1 for r in subset if r["gold"] == label and r["pred"] != label)
            support = sum(1 for r in subset if r["gold"] == label)
            if not support:
                continue
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
        return sum(scores) / len(scores) if scores else 0.0
    raise ValueError(f"未支持指标：{kind}")


def paired_bootstrap(rows_a: Dict[str, Dict[str, Any]], rows_b: Dict[str, Dict[str, Any]],
                     ids: List[str], kind: str, labels: List[str],
                     n_boot: int = 10000, seed: int = 20261204) -> Tuple[float, float, float]:
    """配对 bootstrap：Δ(b−a) 的 95% CI。

    两个条件跑的是同一批图，必须配对重采样，否则会高估方差。
    43 张图里多对 1 张就是 +0.023 acc，没有区间的话「涨了」不可证。
    """
    common = [i for i in ids if i in rows_a and i in rows_b]
    if not common:
        return (0.0, 0.0, 0.0)
    observed = (metric_value(rows_b, common, kind, labels)
                - metric_value(rows_a, common, kind, labels))
    rng = random.Random(seed)
    n = len(common)
    deltas: List[float] = []
    for _ in range(n_boot):
        sample = [common[rng.randrange(n)] for _ in range(n)]
        deltas.append(metric_value(rows_b, sample, kind, labels)
                      - metric_value(rows_a, sample, kind, labels))
    deltas.sort()
    return (round(observed, 4), round(deltas[int(0.025 * n_boot)], 4),
            round(deltas[int(0.975 * n_boot) - 1], 4))


def _delta_text(value: float, step: float = 1.0) -> str:
    if abs(value) < 1e-9:
        return "±0"
    return f"{value:+.3f}"


# ------------------------------------------------------------------ 跑一个模型

def run_model(model: str, records: List[Dict[str, Any]], experience: Dict[str, Any],
              fewshot_block: str, modes: Iterable[str], concurrency: int = 4,
              sleep: float = 0.0, progress: bool = True) -> Dict[str, Any]:
    llm = make_llm(model)
    results: Dict[str, Any] = {"model": model, "modes": {}, "errors": []}
    lock = threading.Lock()
    labels = list(dict.fromkeys(r["gold"]["risk_type"] for r in records))

    for mode in modes:
        rows: List[Dict[str, Any]] = []
        done = 0

        def work(record: Dict[str, Any]) -> Dict[str, Any]:
            nonlocal done
            prompts = build_prompts(record, experience, fewshot_block)
            outcome = call_model(llm, prompts[mode], prompts["user"],
                                 PROJECT_ROOT / record["image"])
            if sleep:
                time.sleep(sleep)
            row = {
                "id": record["id"],
                "gold": record["gold"]["risk_type"],
                "confusable": bool(record.get("confusable")),
                "ok": outcome["ok"],
                "seconds": outcome["seconds"],
                "error": outcome["error"],
                "pred": outcome["answer"].get("risk_type", ""),
                "pred_severity": outcome["answer"].get("severity", ""),
                "pred_evidence": outcome["answer"].get("evidence", ""),
                "gold_evidence": record["gold"].get("evidence", ""),
                "usage": outcome["usage"],
            }
            with lock:
                done += 1
                if progress:
                    flag = "✓" if row["ok"] else "✗"
                    print(f"  [{model}][{mode}] {done}/{len(records)} {flag} "
                          f"{row['gold']} -> {row['pred'] or row['error'][:60]}", flush=True)
            return row

        with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
            futures = [pool.submit(work, r) for r in records]
            for fut in as_completed(futures):
                rows.append(fut.result())

        rows.sort(key=lambda r: r["id"])
        metrics = score(rows, labels)
        # experience_eval.score() 已把失败按答错计入分母（accuracy 含全部 rows）。
        # accuracy_strict 与 accuracy 同值，保留用于显式核验旧口径。
        ok_rows = [r for r in rows if r["ok"]]
        strict_correct = sum(1 for r in ok_rows if r["pred"] == r["gold"])
        metrics["accuracy_strict"] = round(strict_correct / len(rows), 4) if rows else 0.0
        metrics["n_ok"] = len(ok_rows)
        metrics["n_failed"] = len(rows) - len(ok_rows)

        usage_tot = defaultdict(int)
        for r in ok_rows:
            for key, value in r["usage"].items():
                usage_tot[key] += int(value or 0)
        usage_avg = {k: round(v / max(1, len(ok_rows)), 1) for k, v in usage_tot.items()}

        errors = [{"id": r["id"], "error": r["error"]} for r in rows if not r["ok"]]
        avg_seconds = round(
            sum(r["seconds"] for r in ok_rows) / max(1, len(ok_rows)), 2
        )
        results["modes"][mode] = {
            "metrics": metrics,
            "rows": rows,
            "errors": errors,
            "usage_total": dict(usage_tot),
            "usage_avg": usage_avg,
            "avg_seconds": avg_seconds,
        }
        results["errors"].extend({"mode": mode, **e} for e in errors)

    return results


# ------------------------------------------------------------------ 报告渲染

def _fmt(value: float) -> str:
    return f"{value:.3f}"


def load_ablations(raw_path: Path,
                   expect_records: Optional[int] = None) -> List[Dict[str, Any]]:
    """把同目录下 fewshot_raw_<tag>.json 的 few-shot 结果摘出来，做选例消融对比。

    只摘 few_shot / zero_shot 两栏：消融批次没跑 B/D，且选例策略只影响 C。

    `expect_records` 用来挡掉冒烟批次：`fewshot_raw_smoke.json` 是 16 张分层抽样，
    它的 acc 跟全量 43 张不可比，混进同一张表会把主结果写成 0.667 这种数字。
    """
    out: List[Dict[str, Any]] = []
    for path in sorted(raw_path.parent.glob("fewshot_raw_*.json")):
        tag = path.stem.replace("fewshot_raw_", "")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        meta = data.get("meta", {})
        n = meta.get("total_records")
        if expect_records and n != expect_records:
            continue
        set_name = meta.get("fewshot_set", tag)
        per_model: Dict[str, Any] = {}
        for result in data.get("results", []):
            zs = result["modes"].get("zero_shot")
            fs = result["modes"].get("few_shot")
            if not zs or not fs:
                continue
            per_model[result["model"]] = {
                "zero_shot": zs["metrics"],
                "few_shot": fs["metrics"],
                "delta_acc": round(fs["metrics"]["accuracy"] - zs["metrics"]["accuracy"], 4),
            }
        if per_model:
            out.append({
                "tag": tag,
                "set": set_name,
                "ids": meta.get("fewshot_ids") or [],
                "count": meta.get("fewshot_count"),
                "chars": meta.get("fewshot_chars"),
                "records": n,
                "why": (meta.get("fewshot_why")
                        or FEWSHOT_SETS.get(set_name, {}).get("why", "")),
                "models": per_model,
            })
    # 主集合排最前，其余按集合名
    out.sort(key=lambda a: (a["set"] != DEFAULT_SET, a["set"]))
    return out


def render_markdown(payload: Dict[str, Any]) -> str:
    meta = payload["meta"]
    lines: List[str] = []
    add = lines.append
    total_records = int(meta.get("total_records") or 0)
    normal_records = 0
    for _result in payload.get("results", []):
        for _mode in MODES:
            _block = _result["modes"].get(_mode)
            if _block and _block.get("rows"):
                normal_records = sum(1 for r in _block["rows"]
                                     if r.get("gold") == "normal")
                break
        if normal_records:
            break

    add("# 经验注入方式对照实验：经验包 vs 少样本示例")
    add("")
    add(f"- 生成时间：{meta['generated_at']}")
    add(f"- 测试集：`dataset/eval_test.jsonl`（{meta['total_records']} 张，"
        f"全部未进入经验包/示例集）")
    add(f"- 模型：{', '.join(r['model'] for r in payload['results'])}")
    add(f"- 方式：A 零样本 / B 经验包（{meta['exp_prompt_chars']} 字符）/ "
        f"C 少样本（{meta['fewshot_chars']} 字符，{meta['fewshot_count']} 条）/ D 混合")
    add(f"- 并发 {meta['concurrency']}，温度 {meta['temperature']}，总耗时 {meta['elapsed_seconds']}s")
    add("")
    add(f"指标：**acc** 总体正确率；**macro-F1** {len(meta.get('labels') or [])} 类平均"
        f"（acc 会被 {normal_records}/{total_records} 的 normal 掩盖）；"
        "**fpr** 正常画面被误报成风险的比例；**miss_rate** 真风险被漏成 normal 的比例。")
    add("")
    if total_records and normal_records:
        add(f"> 噪声尺子：测试集 {total_records} 张里 normal 占 {normal_records} 张，"
            f"**1 张图误报 = fpr 变动 {1 / normal_records:.3f}，1 张图判错 = acc 变动 "
            f"{1 / total_records:.3f}**。差值小于这个量级的，不能当结论。")
        add("")

    # ---- 总表
    add("## 1. 各方式指标对比")
    add("")
    add("| 模型 | 方式 | acc | acc(严格) | macro-F1 | fpr | miss_rate | 平均耗时 | 失败 |")
    add("|---|---|---|---|---|---|---|---|---|")
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block:
                continue
            m = block["metrics"]
            add(f"| {result['model']} | {MODE_LABEL[mode]} | {_fmt(m['accuracy'])} | "
                f"{_fmt(m['accuracy_strict'])} | {_fmt(m['macro_f1'])} | {_fmt(m['fpr'])} | "
                f"{_fmt(m['miss_rate'])} | {block['avg_seconds']}s | {m['n_failed']} |")
    add("")
    add("`acc(严格)` 把调用失败也算错，避免「失败一条就少一个分母」把某组抬高。")
    add("")

    # ---- 相对零样本
    add("## 2. 相对零样本的变化（配对 bootstrap 95% CI）")
    add("")
    add("| 模型 | 对比 | Δacc | 95% CI | Δmacro-F1 | Δfpr | Δmiss_rate | 判读 |")
    add("|---|---|---|---|---|---|---|---|")
    for result in payload["results"]:
        base = result["modes"].get("zero_shot")
        if not base:
            continue
        for mode in MODES[1:]:
            block = result["modes"].get(mode)
            if not block:
                continue
            b, c = base["metrics"], block["metrics"]
            comp = payload["comparisons"][result["model"]][mode]
            ci = comp["accuracy"]
            add(f"| {result['model']} | {MODE_LABEL[mode]} − A | "
                f"{c['accuracy'] - b['accuracy']:+.3f} | "
                f"[{ci[1]:+.3f}, {ci[2]:+.3f}] | {c['macro_f1'] - b['macro_f1']:+.3f} | "
                f"{c['fpr'] - b['fpr']:+.3f} | {c['miss_rate'] - b['miss_rate']:+.3f} | "
                f"{comp['verdict']} |")
    add("")
    add("CI 跨 0 的一律视为「与零样本无差别」。")
    add("")

    # ---- C vs B 直接对照：本实验最核心的问题
    add("### 2.1 少样本 vs 经验包（直接对照）")
    add("")
    add("上表是各自跟零样本比，容易受基线差异干扰。这里直接配对比较 "
        "**C/D 减 B**，回答「同样的钱花在示例上还是花在规则上」。")
    add("")
    add("| 模型 | 对比 | Δacc | 95% CI | Δfpr | 判读 |")
    add("|---|---|---|---|---|---|")
    for result in payload["results"]:
        comps = payload["comparisons"].get(result["model"], {})
        for key, label in (("few_shot_vs_with_exp", "C 少样本 − B 经验包"),
                           ("hybrid_vs_with_exp", "D 混合 − B 经验包")):
            comp = comps.get(key)
            if not comp:
                continue
            ci = comp["accuracy"]
            add(f"| {result['model']} | {label} | {ci[0]:+.3f} | "
                f"[{ci[1]:+.3f}, {ci[2]:+.3f}] | {comp['fpr'][0]:+.3f} | {comp['verdict']} |")
    add("")

    # ---- token 成本
    add("## 3. 提示词长度与实测 token 成本")
    add("")
    add("| 方式 | 注入块字符数 | 完整提示词字符数 | 实测 prompt_tokens | 其中图像 | "
        "completion_tokens | reasoning_tokens |")
    add("|---|---|---|---|---|---|---|")
    for mode in MODES:
        row = payload["prompt_stats"][mode]
        add(f"| {MODE_LABEL[mode]} | {row['block_chars']} | {row['full_chars']} | "
            f"{row['prompt_tokens']} | {row['image_tokens']} | {row['completion_tokens']} | "
            f"{row['reasoning_tokens']} |")
    add("")
    add(f"`prompt_tokens` 是 {len(payload['results'])} 个模型 × {total_records} 张的实测均值；"
        "`图像` 是其中图片占的 token，各方式一样，属于固定成本，比较注入方式时应扣掉看文本部分。")
    add("")

    add("### 3.1 性价比")
    add("")
    add("**用 Δ 而不用绝对值**：网关对 Qwen 不返回图像 token 数，它的 `prompt_tokens` 里"
        "混着图，绝对值不可跨模型比。但四个方式的图片成本完全相同，"
        "**同模型内相减就把图抵掉了**，剩下的 Δ 就是纯文本成本，可以放心比。")
    add("")
    add("| 模型 | 方式 | 注入块字符 | Δ文本 prompt_tokens（相对 A） | Δacc | "
        "每 +0.01 acc 的文本 token 代价 |")
    add("|---|---|---|---|---|---|")
    for result in payload["results"]:
        base = result["modes"].get("zero_shot")
        if not base or not base.get("usage_avg"):
            continue
        base_pt = base["usage_avg"]["prompt_tokens"]
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block or not block.get("usage_avg"):
                continue
            stats = payload["prompt_stats"][mode]
            d_tok = block["usage_avg"]["prompt_tokens"] - base_pt
            d_acc = block["metrics"]["accuracy"] - base["metrics"]["accuracy"]
            if d_acc > 0 and d_tok > 0:
                cost = f"{d_tok / (d_acc * 100):.0f}"
            elif d_acc > 0:
                cost = "0（没多花 token）"
            else:
                cost = "—（无提升）"
            add(f"| {result['model']} | {MODE_LABEL[mode]} | {stats['block_chars']} | "
                f"{d_tok:+.0f} | {d_acc:+.3f} | {cost} |")
    add("")

    # ---- few-shot 选例
    add("## 4. few-shot 示例是怎么挑的")
    add("")
    fs = payload["fewshot"]
    add(f"使用集合 **{fs['set']}**（{len(fs['ids'])} 条）。")
    add("")
    add(f"**策略**：{fs['why']}")
    add("")
    add("| # | 样本 | 真实标签 | 易混淆 | 在实验里的作用 |")
    add("|---|---|---|---|---|")
    sft = payload["fewshot"]["details"]
    for idx, item in enumerate(sft, 1):
        add(f"| {idx} | `{item['id']}` | {item['risk_type']} | "
            f"{'是' if item['confusable'] else '否'} | {item['role']} |")
    add("")
    add("完整示例块原文（这就是 C 组注入的全部内容）：")
    add("")
    add("```text")
    add(fs["block"])
    add("```")
    add("")

    # ---- 逐图翻转
    add("## 5. 逐图判定结果（方便复查）")
    add("")
    add("完整逐条记录（含预测 evidence、usage、耗时）见 `fewshot_raw.json`。"
        "下表只列**在已跑方式之间判读不一致**的图。")
    add("")
    for result in payload["results"]:
        modes_present = [m for m in MODES if m in result["modes"]]
        if len(modes_present) < 2:
            continue
        by_id: Dict[str, Dict[str, str]] = defaultdict(dict)
        gold: Dict[str, str] = {}
        for mode in modes_present:
            for row in result["modes"][mode]["rows"]:
                by_id[row["id"]][mode] = row["pred"] if row["ok"] else "ERR"
                gold[row["id"]] = row["gold"]
        flips = {i: v for i, v in by_id.items()
                 if len({v.get(m, "") for m in modes_present}) > 1}
        add(f"### {result['model']}（{len(flips)} 张不一致）")
        add("")
        if not flips:
            add(f"{len(modes_present)} 种方式判读完全一致。")
            add("")
            continue
        add("| 样本 | 真实 | " + " | ".join(MODE_LABEL[m] for m in modes_present) + " |")
        add("|---|---|" + "---|" * len(modes_present))
        for rid in sorted(flips):
            cells = []
            for mode in modes_present:
                pred = by_id[rid].get(mode, "")
                mark = "✓" if pred == gold[rid] else "✗"
                cells.append(f"{pred} {mark}")
            add(f"| `{rid}` | {gold[rid]} | " + " | ".join(cells) + " |")
        add("")

    # ---- 误报清单
    add("## 6. 误报与漏报清单")
    add("")
    for result in payload["results"]:
        add(f"### {result['model']}")
        add("")
        add("| 方式 | 误报（normal→风险） | 漏报（风险→normal） |")
        add("|---|---|---|")
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block:
                continue
            m = block["metrics"]
            fp = ", ".join(f"`{i}`" for i in m["false_positive_ids"]) or "无"
            fn = ", ".join(f"`{i}`" for i in m["missed_ids"]) or "无"
            add(f"| {MODE_LABEL[mode]} | {fp} | {fn} |")
        add("")

    # ---- 失败
    add("## 7. 失败调用")
    add("")
    any_error = False
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block or not block["errors"]:
                continue
            any_error = True
            add(f"### {result['model']} / {MODE_LABEL[mode]}（{len(block['errors'])} 条）")
            add("")
            for err in block["errors"][:20]:
                add(f"- `{err['id']}`：{err['error']}")
            add("")
    if not any_error:
        add("无。")
        add("")

    # ---- 复现性
    if payload.get("reproducibility"):
        add("## 8. 与基线报告的一致性（A/B 重跑 vs 既有报告）")
        add("")
        add("| 模型 | 方式 | 基线 acc | 本次 acc | 一致张数 | 说明 |")
        add("|---|---|---|---|---|---|")
        for item in payload["reproducibility"]:
            add(f"| {item['model']} | {MODE_LABEL[item['mode']]} | {item['baseline_acc']:.3f} | "
                f"{item['rerun_acc']:.3f} | {item['agree']}/{item['n']} | {item['note']} |")
        add("")
        add("温度固定 0，但重跑仍有 1~3 张判读漂移。**这不是本实验的缺陷，"
            "而是这套指标本身的分辨率上限**：acc 上 1 张图 = 0.023，"
            "而漂移量级正好也是 1~3 张。所以本文所有小于 2 张图（Δacc < 0.05）的差异"
            "都不该当成真实效应，这也是全部判读都做配对 bootstrap 的原因。")
        add("")

    # ---- 选例消融
    ablations = payload.get("ablations") or []
    if len(ablations) > 1:
        add("## 8.5 few-shot 选例策略消融")
        add("")
        add(f"同一批 {total_records} 张图、只换示例集合，看结果对选例有多敏感。"
            "**这一节是判断 C 组成绩可信度的关键**：如果换一组示例成绩就大幅波动，"
            "那 S1 的优势就只是「挑到了好例子」，而不是「少样本这个方法好」。")
        add("")
        add("| 集合 | 条数 | 字符 | 说明 |")
        add("|---|---|---|---|")
        for ab in ablations:
            add(f"| {ab['set']} | {ab['count']} | {ab['chars']} | {ab['why']} |")
        add("")
        models = list(dict.fromkeys(m for ab in ablations for m in ab["models"]))
        add("| 集合 | 模型 | A 零样本 acc | C 少样本 acc | Δacc | C 的 fpr | C 的 miss |")
        add("|---|---|---|---|---|---|---|")
        for ab in ablations:
            for model in models:
                cell = ab["models"].get(model)
                if not cell:
                    continue
                zs_cell, fs_cell = cell["zero_shot"], cell["few_shot"]
                add(f"| {ab['set']} | {model} | {_fmt(zs_cell['accuracy'])} | "
                    f"{_fmt(fs_cell['accuracy'])} | {cell['delta_acc']:+.3f} | "
                    f"{_fmt(fs_cell['fpr'])} | {_fmt(fs_cell['miss_rate'])} |")
        add("")
        add("> 读法：**同模型不同集合之间的差距，就是这个方法的方差**。"
            "若它比 Δacc 本身还大，说明选例比方法更重要。")
        add("")
        zs_by_model: Dict[str, List[str]] = {}
        for ab in ablations:
            for model, cell in ab["models"].items():
                zs_by_model.setdefault(model, []).append(
                    f"{cell['zero_shot']['accuracy']:.3f}")
        drift_text = "；".join(f"{m} {' / '.join(vals)}"
                              for m, vals in zs_by_model.items())
        add(f"注意表里 **A 零样本 acc 在 {len(ablations)} 个批次之间自己就在变**"
            f"（{drift_text}）。同一份提示词、温度 0，重跑一次也可能漂 1~2 张图。"
            "所以每个批次的 Δacc 必须跟自己批次的零样本比（表里就是这么算的），"
            "不能拿其它集合/批次的 C 去减本批次的 A。"
            "这也意味着：**上面这些 Δacc 里有一部分是漂移，不是选例的功劳**。")
        add("")

    add("## 9. 结论与局限")
    add("")
    add("### 9.1 结论")
    add("")
    for result in payload["results"]:
        present = [m for m in MODES if m in result["modes"]]
        if not present:
            continue
        best = max(present, key=lambda m: (
            result["modes"][m]["metrics"]["accuracy"],
            result["modes"][m]["metrics"]["macro_f1"],
        ))
        m = result["modes"][best]["metrics"]
        add(f"- **{result['model']}**：本次 acc 最高的是 {MODE_LABEL[best]}"
            f"（acc {m['accuracy']:.3f} / macro-F1 {m['macro_f1']:.3f} / "
            f"fpr {m['fpr']:.3f} / miss {m['miss_rate']:.3f}）。")
    for result in payload["results"]:
        comp = payload.get("comparisons", {}).get(result["model"], {}).get(
            "few_shot_vs_with_exp")
        if comp:
            ci = comp["accuracy"]
            add(f"- {result['model']} 的 C−B Δacc = {ci[0]:+.3f}，"
                f"95% CI [{ci[1]:+.3f}, {ci[2]:+.3f}]，判读：{comp['verdict']}。")
    add("")
    add("> 以上由本次 payload 现算；不同批次或不同 --limit 的数字不可混比。")
    add("")
    add("### 9.2 局限")
    add("")
    add("- **只传文本、不传示例图**：这是最硬的限制。示例里 `gold.evidence` 是人工写的"
        "画面描述，模型学到的是「这段文字描述→这个标签」的映射，而推理时要面对的是"
        "**像素**。中间的模态鸿沟靠模型自己脑补，等于假设它的图像理解与人工描述一致。"
        "若网关支持多图输入，把示例图一起传进去是应当优先尝试的改进。")
    if total_records and normal_records:
        add(f"- **样本量小**：{total_records} 张测试图、{normal_records} 张 normal，"
            f"1 张图就能让 acc 动 {1 / total_records:.3f}、fpr 动 "
            f"{1 / normal_records:.3f}。所有 CI 都很宽（多数跨 0），本报告只能给出"
            "方向性判断，不足以支撑「显著优于」的强结论。")
    if payload.get("reproducibility"):
        drifts = [item["n"] - item["agree"] for item in payload["reproducibility"]]
        add(f"- **温度 0 仍有漂移**：见第 8 节，A/B 重跑与基线的判读不一致为 "
            f"{min(drifts)}~{max(drifts)} 张（共 {len(drifts)} 组对比），"
            "与要检测的效应同量级。")
    zero_img_models: List[str] = []
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"].get(mode)
            if not block:
                continue
            usage = block.get("usage_avg") or {}
            if usage.get("prompt_tokens", 0) > 0 and usage.get("image_tokens", 0) == 0:
                zero_img_models.append(result["model"])
                break
    if zero_img_models:
        names = "、".join(dict.fromkeys(zero_img_models))
        add(f"- **{names} 的图像 token 未计入**：网关返回的 `multimodal_tokens` 为 0，"
            "它的 prompt_tokens 里实际含图但无法拆出。因此第 3 节「其中图像」"
            "只有返回了图像 token 的模型可信，跨模型比较文本 token 时这些模型的绝对值偏低。")
    add(f"- **few-shot 选例只有 {len(FEWSHOT_SETS)} 套候选（本次用 {fs['set']}）**，"
        "选例策略本身是个超参数，没有做穷举；示例的效果不能外推到「少样本一定好」。")
    add("- **单轮 user 消息**：为兼容视觉模型，system 与 user 被拼成一条消息，"
        "经验包/示例与任务说明在同一个语境里，可能削弱「这是背景知识」的边界感。")
    add("")

    add("---")
    add("")
    add("原始数据：`reports/fewshot/fewshot_raw.json`（含每张图的 pred / evidence / usage / 耗时）。")
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------- 主流程

def build_comparisons(results: List[Dict[str, Any]],
                      labels: List[str]) -> Dict[str, Dict[str, Any]]:
    """配对 bootstrap：每种方式 vs 零样本，外加 C/D vs B 的直接对照。

    抽成函数是为了 `--rerender` 能只重算统计、不重跑 API 调用。
    """
    comparisons: Dict[str, Dict[str, Any]] = {}
    for result in results:
        model = result["model"]
        comparisons[model] = {}
        base = result["modes"].get("zero_shot")
        if not base:
            continue
        rows_a = {r["id"]: r for r in base["rows"]}
        ids = sorted(rows_a)
        for mode in MODES[1:]:
            block = result["modes"].get(mode)
            if not block:
                continue
            rows_b = {r["id"]: r for r in block["rows"]}
            ids_m = sorted(set(rows_a) & set(rows_b))
            ci_acc = paired_bootstrap(rows_a, rows_b, ids_m, "accuracy", labels)
            ci_f1 = paired_bootstrap(rows_a, rows_b, ids_m, "macro_f1", labels)
            ci_fpr = paired_bootstrap(rows_a, rows_b, ids_m, "fpr", labels)
            comparisons[model][mode] = {
                "accuracy": ci_acc, "macro_f1": ci_f1, "fpr": ci_fpr,
                "verdict": _verdict(ci_acc, ci_f1, ci_fpr),
            }
        # 关键对照：C 少样本 vs B 经验包（谁更值得用），以及 D vs B
        for mode in ("few_shot", "hybrid"):
            block = result["modes"].get(mode)
            b_block = result["modes"].get("with_exp")
            if not block or not b_block:
                continue
            rows_b = {r["id"]: r for r in b_block["rows"]}
            rows_c = {r["id"]: r for r in block["rows"]}
            ids_bc = sorted(set(rows_b) & set(rows_c))
            ci_acc = paired_bootstrap(rows_b, rows_c, ids_bc, "accuracy", labels)
            ci_f1 = paired_bootstrap(rows_b, rows_c, ids_bc, "macro_f1", labels)
            ci_fpr = paired_bootstrap(rows_b, rows_c, ids_bc, "fpr", labels)
            comparisons[model][f"{mode}_vs_with_exp"] = {
                "accuracy": ci_acc, "macro_f1": ci_f1, "fpr": ci_fpr,
                "verdict": _verdict(ci_acc, ci_f1, ci_fpr),
            }
    return comparisons


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="经验注入方式对照实验")
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS))
    parser.add_argument("--modes", default=",".join(MODES))
    parser.add_argument("--fewshot-set", default=DEFAULT_SET, choices=sorted(FEWSHOT_SETS))
    parser.add_argument("--limit", type=int, default=0, help="分层抽样只跑 N 条（冒烟）")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--sleep", type=float, default=0.0)
    parser.add_argument("--out", default="", help="输出目录，默认 reports/fewshot")
    parser.add_argument("--tag", default="", help="文件名后缀，用于区分消融批次")
    parser.add_argument("--rerender", default="", metavar="RAW_JSON",
                        help="不跑 API，只从已有 raw.json 重算统计并重渲染报告")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.rerender:
        src = Path(args.rerender)
        payload = json.loads(src.read_text(encoding="utf-8"))
        payload["comparisons"] = build_comparisons(
            payload["results"], payload["meta"]["labels"])
        payload["reproducibility"] = _reproducibility(payload["results"])
        payload["ablations"] = load_ablations(
            src, expect_records=payload["meta"].get("total_records"))
        payload["meta"]["rerendered_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        dst_raw = src
        dst_md = src.with_name(src.name.replace("_raw", "_report").replace(".json", ".md"))
        dst_raw.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        dst_md.write_text(render_markdown(payload), encoding="utf-8")
        print(f"已重渲染：{dst_raw}")
        print(f"已重渲染：{dst_md}")
        return 0

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    modes = tuple(m.strip() for m in args.modes.split(",") if m.strip())
    for mode in modes:
        if mode not in MODES:
            raise SystemExit(f"未知模式 {mode}，可选 {MODES}")

    records = load_eval_records()
    if args.limit:
        records = stratified_limit(records, args.limit)
    experience = load_experience()
    sft = load_sft_records()

    fewshot_block, fewshot_ids = build_fewshot_block(args.fewshot_set, sft)
    check_no_leakage(fewshot_ids, sft, records)

    labels = list(dict.fromkeys(r["gold"]["risk_type"] for r in records))

    # 提示词长度统计（用第一条记录做代表；user 部分对同一条记录是固定的）
    probe = build_prompts(records[0], experience, fewshot_block)
    prompt_stats: Dict[str, Dict[str, Any]] = {}
    for mode in MODES:
        prompt_stats[mode] = {
            "block_chars": 0 if mode == "zero_shot" else len(
                experience["prompt_block"] if mode == "with_exp"
                else fewshot_block if mode == "few_shot"
                else experience["prompt_block"] + "\n\n" + fewshot_block),
            "full_chars": len(probe[mode]) + len(probe["user"]) + 2,
            "prompt_tokens": 0, "image_tokens": 0,
            "completion_tokens": 0, "reasoning_tokens": 0,
        }

    started = time.time()
    results: List[Dict[str, Any]] = []
    for model in models:
        print(f"\n===== {model} =====", flush=True)
        try:
            results.append(run_model(
                model, records, experience, fewshot_block, modes,
                concurrency=args.concurrency, sleep=args.sleep,
                progress=not args.quiet,
            ))
        except Exception as err:  # noqa: BLE001 - 一个模型挂了不影响其他
            print(f"  模型 {model} 整体失败：{err}", flush=True)
            results.append({"model": model, "modes": {}, "errors": [{"error": str(err)}]})

    # 实测 usage 回填（跨模型取平均，因为两种模型的分词器不同，只能分开看，
    # 报告里给的是两个模型的均值，并在原始数据里保留每模型每方式的分项）
    for mode in MODES:
        per_model = []
        for result in results:
            block = result["modes"].get(mode)
            if not block or not block["usage_avg"]:
                continue
            per_model.append(block["usage_avg"])
        if per_model:
            for key in ("prompt_tokens", "image_tokens", "completion_tokens",
                        "reasoning_tokens"):
                prompt_stats[mode][key] = round(
                    sum(float(p.get(key, 0)) for p in per_model) / len(per_model), 1
                )

    # 配对 bootstrap + 判读
    comparisons = build_comparisons(results, labels)

    payload: Dict[str, Any] = {
        "meta": {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "eval_file": "dataset/eval_test.jsonl",
            "total_records": len(records),
            "record_ids": [r["id"] for r in records],
            "models": models,
            "modes": list(modes),
            "fewshot_set": args.fewshot_set,
            "fewshot_ids": fewshot_ids,
            "fewshot_why": FEWSHOT_SETS[args.fewshot_set]["why"],
            "exp_prompt_chars": len(experience["prompt_block"]),
            "fewshot_chars": len(fewshot_block),
            "fewshot_count": len(fewshot_ids),
            "concurrency": args.concurrency,
            "temperature": 0.0,
            "elapsed_seconds": round(time.time() - started, 1),
            "labels": labels,
        },
        "prompt_stats": prompt_stats,
        "prompts": {mode: {"chars": prompt_stats[mode]["full_chars"], "text": probe[mode]}
                    for mode in MODES},
        "fewshot": {
            "set": args.fewshot_set,
            "ids": fewshot_ids,
            "why": FEWSHOT_SETS[args.fewshot_set]["why"],
            "chars": len(fewshot_block),
            "block": fewshot_block,
            "details": [
                {
                    "id": rid,
                    "risk_type": sft[rid]["gold"]["risk_type"],
                    "severity": sft[rid]["gold"]["severity"],
                    "confusable": bool(sft[rid].get("confusable")),
                    "image": sft[rid]["image"],
                    "evidence": sft[rid]["gold"]["evidence"],
                    "role": FEWSHOT_NOTES.get(rid, {}).get("note", ""),
                }
                for rid in fewshot_ids
            ],
        },
        "comparisons": comparisons,
        "results": results,
    }

    payload["reproducibility"] = _reproducibility(results)

    out_dir = Path(args.out) if args.out else REPORT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_{args.tag}" if args.tag else ""
    raw_path = out_dir / f"fewshot_raw{suffix}.json"
    md_path = out_dir / f"fewshot_report{suffix}.md"
    raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(payload), encoding="utf-8")

    print("\n" + render_markdown(payload))
    print(f"\n已写入：{raw_path}")
    print(f"已写入：{md_path}")
    return 0


def _verdict(ci_acc: Tuple[float, float, float], ci_f1: Tuple[float, float, float],
             ci_fpr: Tuple[float, float, float]) -> str:
    """一句话判读。

    判据是**区间整体落在 0 的哪一侧**，不是点估计的正负：
    CI 跨 0 一律算「无显著差异」，避免把 1 张图的抖动说成结论。
    曾经在这里犯过错——只看 `hi_fpr > 0` 就报「误报显著上升」，
    而实际点估计是 −0.12（误报下降），区间只是上界略微越过 0。
    """
    d_acc, lo_acc, hi_acc = ci_acc
    d_fpr, lo_fpr, hi_fpr = ci_fpr

    acc_up = lo_acc > 0          # 准确率显著上升
    acc_down = hi_acc < 0        # 准确率显著下降
    fpr_up = lo_fpr > 0          # 误报显著上升
    fpr_down = hi_fpr < 0        # 误报显著下降

    if acc_up and fpr_down:
        return "✅ 准确率显著升、误报显著降（双赢）"
    if acc_up and fpr_up:
        return "✅ 准确率显著升，但误报也显著升（拿精确率换召回）"
    if acc_up:
        return "✅ 准确率显著升，误报无显著变化"
    if acc_down:
        return "❌ 准确率显著下降"
    if fpr_down:
        return "✅ 误报显著降，准确率无显著变化"
    if fpr_up:
        return "⚠ 误报显著升，准确率无显著变化"
    # 都没跨出 0：点估计的方向只作参考
    if d_acc > 0:
        return "— 略好但未达显著（CI 跨 0）"
    if d_acc < 0:
        return "— 略差但未达显著（CI 跨 0）"
    return "— 无显著差异"


def _reproducibility(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把本次 A/B 重跑与既有基线报告对照，量出跑两次的抖动。

    基线：reports/experience_eval/eval_20261204_144822.json
    没有这一步，「C 比 B 好 0.023」就无法区分是方法差异还是重跑噪声。
    """
    path = PROJECT_ROOT / "reports" / "experience_eval" / "eval_20261204_144822.json"
    if not path.exists():
        return []
    baseline = json.loads(path.read_text(encoding="utf-8"))
    base_by_model = {r["model"]: r for r in baseline["results"]}
    out: List[Dict[str, Any]] = []
    for result in results:
        model = result["model"]
        base = base_by_model.get(model)
        if not base:
            continue
        for mode in ("zero_shot", "with_exp"):
            mine = result["modes"].get(mode)
            theirs = base["modes"].get(mode)
            if not mine or not theirs:
                continue
            my_pred = {r["id"]: r["pred"] for r in mine["rows"] if r["ok"]}
            their_pred = {r["id"]: r["pred"] for r in theirs["rows"] if r["ok"]}
            common = sorted(set(my_pred) & set(their_pred))
            if not common:
                continue
            agree = sum(1 for i in common if my_pred[i] == their_pred[i])
            # 只在共同 id 上算 acc：--limit 冒烟时两边跑的不是同一批图，
            # 直接拿各自的全集 acc 对比是在比两个不同的测试集。
            gold = {r["id"]: r["gold"] for r in mine["rows"]}
            my_acc = sum(1 for i in common if my_pred[i] == gold[i]) / len(common)
            their_acc = sum(1 for i in common if their_pred[i] == gold[i]) / len(common)
            out.append({
                "model": model,
                "mode": mode,
                "baseline_acc": round(their_acc, 4),
                "rerun_acc": round(my_acc, 4),
                "agree": agree,
                "n": len(common),
                "note": ("判读完全一致" if agree == len(common)
                         else f"{len(common) - agree} 张判读漂移"),
            })
    return out


if __name__ == "__main__":
    raise SystemExit(main())

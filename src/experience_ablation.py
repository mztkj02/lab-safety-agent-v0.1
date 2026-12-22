"""经验包消融实验：到底是哪一部分在帮忙、哪一部分在捣乱。

## 为什么必须做这个

基线评测（`reports/experience_eval/eval_20261204_144822_recomputed.md`）显示经验包
净效果是「改对 21 次、改错 12 次」，但方向一致性检验 p=0.0625，不显著。
把逐条翻转拉出来看，机制其实很清楚：

- **改对**：`reagent_management` 误报 9 次、`spill_or_obstruction` 误报 3 次被纠正
  → 对应经验包里 support=12 和 support=6 的两条 false_positive 教训，证据充足
- **改错**：`normal` 被误报成 `ppe_missing` 7 次
  → 对应经验包里 support=2 和 support=1 的两条 misclassification 教训

假设：**低支持度的 misclassification 教训在教模型过度泛化**。
「应报 ppe_missing 而不是 reagent_management」只见过 2 例，
模型却把它当成「看到护目镜相关画面就报 ppe_missing」的通则。

## 怎么验证

构造几个不同切法的经验包，跑同一批 test 图，看哪个切法最好：

- `full`：完整经验包（基线，等价于 with_exp）
- `no_misclass`：去掉全部 misclassification 教训
- `min_support_3`：只保留 support>=3 的教训（丢掉所有 support=1/2 的噪声）
- `fp_only`：只留 false_positive 教训（最保守：只教「别报」，不教「改报什么」）

用法：
    python src/experience_ablation.py --models GLM-5.3-Flash,Qwen3.8-27B
    python src/experience_ablation.py --models all --limit 0
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import experience_eval as ev  # noqa: E402
from experience_dataset import DATASET_DIR, _write_jsonl  # noqa: E402

REPORT_DIR = PROJECT_ROOT / "reports" / "ablation"

VARIANTS = (
    "ontology_only",
    "plus_negatives",
    "plus_anchors",
    "no_lessons",
    "full",
    "no_misclass",
    "min_support_3",
    "fp_only",
)


def _render_with_lessons(experience: Dict[str, Any], lessons: List[Dict[str, Any]]) -> str:
    """用给定的教训子集重新渲染提示块。

    直接改 `confusion_lessons` 后调 `render_prompt_block`，
    这样切法只影响第四节，其余六节（风险定义/等级/判定口径/硬负样本/登记/相容性）保持不变。
    这一点很重要：如果连风险定义都跟着变，就分不清是教训的功劳还是定义的功劳。
    """
    import experience_dataset as ds

    variant = json.loads(json.dumps(experience))
    variant["confusion_lessons"] = lessons
    return ds.render_prompt_block(variant, compact=False)


def _render_stripped(
    experience: Dict[str, Any],
    keep_lessons: bool = False,
    keep_negatives: bool = False,
    keep_anchors: bool = False,
    keep_inventory: bool = False,
    keep_compat: bool = False,
) -> str:
    """按「保留哪些信息来源」渲染提示块。

    比 `_render_with_lessons` 更彻底：`no_lessons` 只摘掉了第四节，
    但第五/六节（硬负样本、正向锚点）**同样是从 dev 标注里提炼的人工经验**。
    所以只摘第四节测出来的「教训贡献很小」，其实低估了经验的作用——
    真正的零经验对照必须把这三节一起摘掉。
    """
    import experience_dataset as ds

    variant = json.loads(json.dumps(experience))
    if not keep_lessons:
        variant["confusion_lessons"] = []
    if not keep_negatives:
        variant["hard_negatives"] = []
    if not keep_anchors:
        variant["positive_anchors"] = []
    if not keep_inventory:
        variant["inventory"] = []
    if not keep_compat:
        variant["compatibility"] = {}
    return ds.render_prompt_block(variant, compact=False)


def build_variants(experience: Dict[str, Any]) -> Dict[str, str]:
    """各种切法的提示块。

    ## 经验阶梯（回答「经验到底帮了多少」）

    零样本基线的 system 只有 47 个字符，连六类风险的定义都没有。
    所以「加经验包 vs 零样本」这个对比里混了两样东西：**任务说明**和**人工经验**。
    下面这条阶梯每一级只多给一种信息，把两者的贡献拆开：

    - `ontology_only`：只有风险类型/等级/判定口径（这是任务说明书，不是经验）
    - `plus_negatives`：+ 硬负样本（从 dev 的 normal 图提炼的「别报」清单）
    - `plus_anchors`：+ 正向锚点（从 dev 的风险图提炼的「什么才算」清单）
    - `no_lessons`：+ 登记表/相容性（+ 上两级，但**仍无纠错教训**）
    - `full`：+ 16 条纠错教训（完整经验包）

    `ontology_only` 与 `no_lessons` 的差 = 硬负样本+锚点+登记+相容性的贡献；
    `no_lessons` 与 `full` 的差 = 纠错教训的贡献。
    这两段合起来才是「继承人工经验」的净效果。

    ## 教训切法（回答「哪类教训在捣乱」）

    - `no_misclass`：去掉全部 misclassification 教训
    - `min_support_3`：只保留 support>=3 的教训
    - `fp_only`：只留 false_positive 教训
    """
    lessons = experience["confusion_lessons"]
    return {
        "ontology_only": _render_stripped(experience),
        "plus_negatives": _render_stripped(experience, keep_negatives=True),
        "plus_anchors": _render_stripped(
            experience, keep_negatives=True, keep_anchors=True
        ),
        "no_lessons": _render_stripped(
            experience,
            keep_negatives=True,
            keep_anchors=True,
            keep_inventory=True,
            keep_compat=True,
        ),
        "full": experience.get("prompt_block_full") or experience["prompt_block"],
        "no_misclass": _render_with_lessons(
            experience, [l for l in lessons if l["kind"] != "misclassification"]
        ),
        "min_support_3": _render_with_lessons(
            experience, [l for l in lessons if l["support"] >= 3]
        ),
        "fp_only": _render_with_lessons(
            experience, [l for l in lessons if l["kind"] == "false_positive"]
        ),
    }


def run_variant(
    model: str,
    records: List[Dict[str, Any]],
    prompt_block: str,
    concurrency: int = 4,
    progress: bool = True,
) -> Dict[str, Any]:
    """跑一个 (模型, 切法) 组合。复用 experience_eval 的调用逻辑保证可比。"""
    experience = {"prompt_block": prompt_block}
    result = ev.run_model(
        model, records, experience, modes=("with_exp",),
        concurrency=concurrency, progress=progress,
    )
    return result["modes"]["with_exp"]


def render_report(payload: Dict[str, Any]) -> str:
    lines = [
        "# 经验包消融实验：哪一部分在帮忙，哪一部分在捣乱",
        "",
        f"- 生成时间：{payload['meta']['generated_at']}",
        f"- 测试集：{payload['meta']['total_records']} 张（与基线评测同一批）",
        f"- 模型：{', '.join(r['model'] for r in payload['results'])}",
        "",
        "## 八种切法（经验阶梯 + 教训切法）",
        "",
        "| 切法 | 保留的教训 | 说明 |",
        "|---|---|---|",
    ]
    for name, info in payload["meta"]["variants"].items():
        lines.append(f"| `{name}` | {info['lessons']} 条 | {info['desc']} |")
    lines.append("")

    lines.append("## 指标对比")
    lines.append("")
    header = "| 模型 | 切法 | acc | macro-F1 | fpr | miss_rate | 失败 |"
    lines.append(header)
    lines.append("|---|---|---|---|---|---|---|")
    for result in payload["results"]:
        for name in VARIANTS:
            block = result["variants"].get(name)
            if not block or block.get("error"):
                continue
            m = block["metrics"]
            lines.append(
                f"| {result['model']} | {name} | {m['accuracy']:.3f} | "
                f"{m['macro_f1']:.3f} | {m['fpr']:.3f} | {m['miss_rate']:.3f} | "
                f"{len(block['errors'])} |"
            )
    lines.append("")

    lines.append("## 相对 full 的变化")
    lines.append("")
    lines.append("| 模型 | 切法 | Δacc | Δmacro-F1 | Δfpr | Δmiss_rate |")
    lines.append("|---|---|---|---|---|---|")
    for result in payload["results"]:
        full = result["variants"].get("full")
        if not full or full.get("error"):
            # R4-FF-01：full 失败时是 {"error": ...}（truthy），不能拿它当 metrics 用。
            continue
        for name in VARIANTS:
            if name == "full":
                continue
            block = result["variants"].get(name)
            if not block or block.get("error"):
                continue
            f, b = full["metrics"], block["metrics"]
            lines.append(
                f"| {result['model']} | {name} | "
                f"{ev._delta(b['accuracy'], f['accuracy'])} | "
                f"{ev._delta(b['macro_f1'], f['macro_f1'])} | "
                f"{ev._delta(b['fpr'], f['fpr'])} | "
                f"{ev._delta(b['miss_rate'], f['miss_rate'])} |"
            )
    lines.append("")

    # 误报类别分布：验证「低支持度教训导致 ppe_missing 误报」这个假设
    lines.append("## 误报类型分布（关键）")
    lines.append("")
    lines.append("| 模型 | 切法 | 误报总数 | 误报成 ppe_missing | 误报成其他 |")
    lines.append("|---|---|---|---|---|")
    for result in payload["results"]:
        for name in VARIANTS:
            block = result["variants"].get(name)
            if not block or block.get("error"):
                continue
            confusion = block["metrics"]["confusion"]
            fp_total = fp_ppe = 0
            for key, count in confusion.items():
                gold, pred = key.split("->")
                if gold == "normal" and pred != "normal":
                    fp_total += count
                    if pred == "ppe_missing":
                        fp_ppe += count
            lines.append(
                f"| {result['model']} | {name} | {fp_total} | {fp_ppe} | {fp_total - fp_ppe} |"
            )
    lines.append("")

    lines.append("## 失败切法")
    lines.append("")
    _any_failed = False
    for result in payload["results"]:
        for name in VARIANTS:
            block = result["variants"].get(name)
            if isinstance(block, dict) and block.get("error"):
                _any_failed = True
                lines.append(f"- {result['model']} / {name}：{block['error']}")
    if not _any_failed:
        lines.append("无")
    lines.append("")

    lines.append("## 提示块长度")
    lines.append("")
    lines.append("| 切法 | 字符数 | 相对 full |")
    lines.append("|---|---|---|")
    full_chars = payload["meta"]["variants"]["full"]["chars"]
    for name, info in payload["meta"]["variants"].items():
        delta = info["chars"] - full_chars
        lines.append(f"| `{name}` | {info['chars']} | {delta:+d} |")
    lines.append("")

    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="经验包消融实验")
    parser.add_argument("--models", default="GLM-5.3-Flash,Qwen3.8-27B",
                        help="逗号分隔；all 表示基线评测的全部模型")
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 条（分层抽样）")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    models = ev.DEFAULT_MODELS if args.models.strip() == "all" else [
        m.strip() for m in args.models.split(",") if m.strip()
    ]

    records = ev.load_eval_records()
    if args.limit:
        records = ev.stratified_limit(records, args.limit)
    experience = ev.load_experience()
    variants = build_variants(experience)

    lessons = experience["confusion_lessons"]
    meta_variants = {
        "ontology_only": {
            "lessons": 0,
            "chars": len(variants["ontology_only"]),
            "desc": "**基线**：只有风险类型/等级/判定口径，没有任何从 dev 提炼的经验（这是「任务说明书」，不是经验）",
        },
        "plus_negatives": {
            "lessons": 0,
            "chars": len(variants["plus_negatives"]),
            "desc": "+ 硬负样本（从 dev 的 normal 图提炼的「别报」清单）",
        },
        "plus_anchors": {
            "lessons": 0,
            "chars": len(variants["plus_anchors"]),
            "desc": "+ 正向锚点（从 dev 的风险图提炼的「什么才算」清单）",
        },
        "no_lessons": {
            "lessons": 0,
            "chars": len(variants["no_lessons"]),
            "desc": "+ 试剂登记表 / 禁配物质对（仍**无纠错教训**）",
        },
        "full": {
            "lessons": len(lessons),
            "chars": len(variants["full"]),
            "desc": "+ 全部纠错教训 = 完整经验包（基线）",
        },
        "no_misclass": {
            "lessons": sum(1 for l in lessons if l["kind"] != "misclassification"),
            "chars": len(variants["no_misclass"]),
            "desc": "去掉全部 misclassification 教训（只教「别报」，不教「改报什么」）",
        },
        "min_support_3": {
            "lessons": sum(1 for l in lessons if l["support"] >= 3),
            "chars": len(variants["min_support_3"]),
            "desc": "只保留 support>=3 的教训（丢掉 support=1/2 的单例噪声）",
        },
        "fp_only": {
            "lessons": sum(1 for l in lessons if l["kind"] == "false_positive"),
            "chars": len(variants["fp_only"]),
            "desc": "只留 false_positive 教训（最保守）",
        },
    }

    started = time.time()
    results = []
    for model in models:
        print(f"\n===== {model} =====", flush=True)
        entry: Dict[str, Any] = {"model": model, "variants": {}}
        for name in VARIANTS:
            print(f"  --- {name}（{meta_variants[name]['chars']} 字符）---", flush=True)
            try:
                entry["variants"][name] = run_variant(
                    model, records, variants[name],
                    concurrency=args.concurrency, progress=not args.quiet,
                )
            except Exception as err:  # noqa: BLE001
                print(f"  切法 {name} 失败：{err}", flush=True)
                entry["variants"][name] = {"error": f"{type(err).__name__}: {err}"}  # R3-EXP-03
        results.append(entry)

    payload = {
        "meta": {
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total_records": len(records),
            "variants": meta_variants,
            "elapsed_seconds": round(time.time() - started, 1),
        },
        "results": results,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    (REPORT_DIR / f"ablation_{stamp}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md = render_report(payload)
    (REPORT_DIR / f"ablation_{stamp}.md").write_text(md, encoding="utf-8")
    print("\n" + md)
    print(f"\n已写入：{REPORT_DIR / f'ablation_{stamp}.json'}")
    print(f"已写入：{REPORT_DIR / f'ablation_{stamp}.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""对经验阶梯消融结果做统计检验，判断「经验有没有用」是否站得住。

## 为什么需要这个脚本

8 变体消融的报告只列了 acc 数字。但 acc 从 0.884 到 0.954 只差 3 张图（43 张里），
这个差距在 n=43 下到底算不算信号，必须用配对检验回答，不能看数字大小下结论。

## 关键检验

1. **相邻阶梯的配对 McNemar**：`ontology_only` → `plus_negatives` → `plus_anchors`
   → `no_lessons` → `full` 每一步只加一种信息，检验「加了这一种，对不对得上」
2. **单调性检验**：如果经验真的有用，acc 应随信息量单调不减。
   用 Spearman 秩相关检验「信息量」与「acc」是否正相关。
   阶梯长度只有 5 级，秩相关本身功效很低，所以更要看它是否**方向一致**。
3. **最佳变体 vs 无经验基线**：`fp_only`（本轮最高）对 `ontology_only`（无经验）。

## 结论口径

- 若相邻步的 McNemar p 全部 >0.05 → 每一步的增益都在噪声内，阶梯不成立
- 若 Spearman ρ ≤ 0 或不显著 → 信息量增加不带来性能提升，「经验有用」不成立
"""

from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

LADDER = ("ontology_only", "plus_negatives", "plus_anchors", "no_lessons", "full")


def mcnemar_exact_p(b: int, c: int) -> float:
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(m, i) for i in range(k + 1)) / 2 ** m
    return min(1.0, 2 * tail)


def _correct(block: Dict[str, Any]) -> Dict[str, bool]:
    """把 rows 转成 {sample_id: 是否答对}。失败按答错算。"""
    out: Dict[str, bool] = {}
    for row in block.get("rows") or []:
        ok = bool(row.get("ok")) and row.get("pred") == row.get("gold")
        out[row.get("sample_id") or row.get("id") or str(len(out))] = ok
    return out


def paired(before: Dict[str, bool], after: Dict[str, bool]) -> Tuple[int, int]:
    """返回 (改对, 改错)。"""
    up = down = 0
    for key, was in before.items():
        if key not in after:
            continue
        now = after[key]
        if not was and now:
            up += 1
        elif was and not now:
            down += 1
    return up, down


def spearman(xs: List[float], ys: List[float]) -> float:
    """Spearman 秩相关（无并列时等价于秩的 Pearson）。"""
    def rank(values: List[float]) -> List[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        ranks = [0.0] * len(values)
        for position, index in enumerate(order):
            ranks[index] = float(position + 1)
        return ranks

    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    dx = sum((rx[i] - mx) ** 2 for i in range(n)) ** 0.5
    dy = sum((ry[i] - my) ** 2 for i in range(n)) ** 0.5
    return 0.0 if dx * dy == 0 else num / (dx * dy)


def main() -> None:
    reports = sorted((PROJECT_ROOT / "reports" / "ablation").glob("ablation_*.json"))
    if not reports:
        print("没有找到消融报告")
        return
    payload = json.loads(reports[-1].read_text(encoding="utf-8"))
    print(f"报告：{reports[-1].name}")
    print()

    for result in payload["results"]:
        model = result["model"]
        variants = result["variants"]
        print(f"===== {model} =====")

        # 1. 相邻阶梯的配对检验
        print("  相邻阶梯（每一级只多加一种信息）：")
        for a, b in zip(LADDER, LADDER[1:]):
            if a not in variants or b not in variants:
                continue
            ca, cb = _correct(variants[a]), _correct(variants[b])
            up, down = paired(ca, cb)
            p = mcnemar_exact_p(up, down)
            verdict = "显著" if p < 0.05 else "噪声内"
            print(f"    {a:15s} → {b:15s} 改对 {up:2d} / 改错 {down:2d}  p={p:.3f}  {verdict}")

        # 2. 单调性：信息量（字符数）与 acc 的秩相关
        chars: List[float] = []
        accs: List[float] = []
        for name in LADDER:
            block = variants.get(name)
            if not block:
                continue
            chars.append(float(block["metrics"]["total"]))  # 占位，稍后用真实字符数替换
            accs.append(float(block["metrics"]["accuracy"]))
        meta = payload["meta"]["variants"]
        chars = [float(meta[name]["chars"]) for name in LADDER if name in variants]
        rho = spearman(chars, accs)
        print(f"  阶梯单调性（字符数 vs acc）：Spearman ρ = {rho:+.3f} "
              f"{'（方向为正，符合预期）' if rho > 0 else '（方向为负，与预期相反）'}")

        # 3. 最佳变体 vs 无经验基线
        baseline = variants.get("ontology_only")
        if baseline:
            best_name, best_acc = None, -1.0
            for name, block in variants.items():
                if block["metrics"]["accuracy"] > best_acc:
                    best_name, best_acc = name, block["metrics"]["accuracy"]
            cb = _correct(baseline)
            cbest = _correct(variants[best_name])
            up, down = paired(cb, cbest)
            p = mcnemar_exact_p(up, down)
            delta = best_acc - baseline["metrics"]["accuracy"]
            print(f"  最佳 {best_name} vs 无经验基线：Δacc={delta:+.3f} "
                  f"改对 {up} / 改错 {down}  p={p:.3f}  "
                  f"{'显著' if p < 0.05 else '噪声内'}")
        print()


if __name__ == "__main__":
    main()

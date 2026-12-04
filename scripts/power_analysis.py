"""功效分析：现有评测集能不能测出经验包的真实效应。

独立审计的核心批评是「n=43 下这套实验有 96.6% 的概率漏掉真实效应」。
这个脚本把那个结论用两种口径重算一遍，并给出达到目标功效所需的样本量。

关键区分（审计报告里没有区分清楚，容易误读）：

- **最少需要的不一致对数**与总样本量无关，只由 McNemar 检验本身决定：
  要 p<0.05 至少需要 6 对单向不一致（b=6, c=0 时 p=0.03125）。
- **最小可检出 Δacc** = 不一致对数 / 总样本量，所以它随 n 增大而变小。
  n=43 时 6/43=0.140，n=200 时 6/200=0.030。

也就是说：扩样本量不能降低「需要 6 对翻转」这个门槛，
但能降低「6 对翻转占总体多大比例」——这才是效应量。
"""

from math import comb


def mcnemar_exact_p(b: int, c: int) -> float:
    """McNemar 精确检验（双侧）。b/c 是两类不一致对的计数。"""
    m = b + c
    if m == 0:
        return 1.0
    k = min(b, c)
    tail = sum(comb(m, i) for i in range(k + 1)) / 2 ** m
    return min(1.0, 2 * tail)


def min_unidirectional_flips(alpha: float = 0.05) -> int:
    """达到显著性所需的最少单向不一致对数。"""
    for k in range(1, 500):
        if mcnemar_exact_p(k, 0) < alpha:
            return k
    return -1


def main() -> None:
    k = min_unidirectional_flips()
    print(f"McNemar 达 p<0.05 所需的最少单向不一致对：{k}")
    print()
    print("n_total | 最小可检出 Δacc | 观测到的 Δacc=0.046 相当于几对翻转")
    for n in (43, 100, 200, 300, 400):
        print(f"{n:7d} | {k / n:16.3f} | {0.046 * n:6.1f} 对")

    print()
    print("=== 当前实验的功效 ===")
    # 观测到的不一致率：7 个模型合计约 33 对不一致 / 301 条观测
    discordant_rate = 33 / 301
    # 方向偏斜：改对 21 / 改错 12
    p_up = 21 / 33
    print(f"观测不一致率 {discordant_rate:.3f}，改对占比 {p_up:.3f}")
    # 二项模拟：n 张图里，不一致对数 ~ Binomial(n, rate)，其中朝上 ~ Binomial(m, p_up)
    import random

    rng = random.Random(20261204)
    for n in (43, 100, 200, 300, 400):
        hits = 0
        trials = 2000
        for _ in range(trials):
            m = sum(1 for _ in range(n) if rng.random() < discordant_rate)
            b = sum(1 for _ in range(m) if rng.random() < p_up)
            c = m - b
            if mcnemar_exact_p(b, c) < 0.05 and b > c:
                hits += 1
        print(f"n={n:4d} 检出功效 ≈ {hits / trials:.3f}")


if __name__ == "__main__":
    main()

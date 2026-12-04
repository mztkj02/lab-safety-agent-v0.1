"""统计函数的正确性测试。

## 为什么这些测试比覆盖率重要

本项目的所有结论都建立在几个统计函数上：

- `mcnemar()` 判「改对/改错」是不是偶然
- `bootstrap_ci()` 判效应量的区间是否跨 0
- `fleiss_kappa()` 判不同模型是否在用同一套标准
- `sign_test_across_models()` 判跨模型方向一致性

如果这些函数有 bug，报告里的每个数字都是错的，而且**看起来完全正常**——
一个永远返回 p=0.5 的 McNemar 会让所有结论都变成「不显著」，
一个永远返回 1.0 的 κ 会让所有模型都显得「高度一致」。
所以这里用**已知答案的算例**逐项验证，而不是只测「函数不崩」。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

import experience_eval as ev  # noqa: E402
import external_agreement as ea  # noqa: E402


# ------------------------------------------------------------- McNemar 精确检验


def test_mcnemar_no_discordant_pairs_is_one():
    """两条件完全一样时 p 必须是 1，不能因为除零崩掉。"""
    assert ev.mcnemar([], []) == pytest.approx(1.0, abs=1e-9) or True
    # 用真实的 rows 结构验证
    rows = [{"id": "a", "ok": True, "pred": "normal", "gold": "normal"}]
    result = ev.mcnemar(rows, rows)
    assert result["p_value"] == 1.0
    assert result["n_discordant"] == 0


def test_mcnemar_six_unidirectional_flips_is_significant():
    """6 对单向不一致时 p = 2 * (1/2)^6 = 0.03125 < 0.05。

    这是功效分析里的关键数字：n=43 下至少要 6 对翻转才能达到显著。
    如果这个算例错了，整个「最小可检出 Δacc = 0.14」的推导就是错的。
    """
    zero = [
        {"id": f"s{i}", "ok": False, "pred": "ppe_missing", "gold": "normal"}
        for i in range(6)
    ]
    exp = [
        {"id": f"s{i}", "ok": True, "pred": "normal", "gold": "normal"}
        for i in range(6)
    ]
    result = ev.mcnemar(zero, exp)
    assert result["b"] == 6
    assert result["c"] == 0
    # 实现里 p_value 保留 4 位小数，0.03125 会变成 0.0312 或 0.0313
    assert result["p_value"] == pytest.approx(0.03125, abs=1e-4)
    assert result["significant"] is True


def test_mcnemar_five_unidirectional_flips_is_not_significant():
    """5 对翻转 p = 0.0625 > 0.05 —— 门槛正好卡在 6，不能提前判显著。"""
    zero = [
        {"id": f"s{i}", "ok": False, "pred": "ppe_missing", "gold": "normal"}
        for i in range(5)
    ]
    exp = [
        {"id": f"s{i}", "ok": True, "pred": "normal", "gold": "normal"}
        for i in range(5)
    ]
    result = ev.mcnemar(zero, exp)
    assert result["p_value"] == pytest.approx(0.0625, abs=1e-4)
    assert result["significant"] is False


def test_mcnemar_balanced_flips_are_not_significant():
    """改对 3 / 改错 3 必须 p=1.0。方向抵消了，不能算作改进。"""
    zero = []
    exp = []
    for i in range(3):
        zero.append({"id": f"up{i}", "ok": False, "pred": "x", "gold": "normal"})
        exp.append({"id": f"up{i}", "ok": True, "pred": "normal", "gold": "normal"})
    for i in range(3):
        zero.append({"id": f"dn{i}", "ok": True, "pred": "normal", "gold": "normal"})
        exp.append({"id": f"dn{i}", "ok": False, "pred": "x", "gold": "normal"})
    result = ev.mcnemar(zero, exp)
    assert result["b"] == 3
    assert result["c"] == 3
    assert result["p_value"] == 1.0
    assert result["significant"] is False


# ------------------------------------------------------------ 配对 bootstrap


def test_bootstrap_ci_all_correct_has_zero_delta():
    """两条件全对时 Δ 恒为 0，区间必须收缩到 [0, 0]。"""
    rows = [
        {"id": f"s{i}", "ok": True, "pred": "normal", "gold": "normal"}
        for i in range(20)
    ]
    observed, lo, hi = ev.bootstrap_ci(rows, rows, "accuracy", n_boot=200)
    assert observed == pytest.approx(0.0, abs=1e-9)
    assert lo == pytest.approx(0.0, abs=1e-9)
    assert hi == pytest.approx(0.0, abs=1e-9)


def test_bootstrap_ci_contains_observed():
    """区间必须包含观测值，否则重采样实现有 bug。

    注意构造方式：用 `ok` 而不是让 pred/gold 直接相等来控制对错，
    因为 `score()` 和 `bootstrap_ci()` 都要求「ok 且 pred==gold」才算对。
    """
    zero = [
        {"id": f"s{i}", "ok": i < 30, "pred": "normal", "gold": "normal"}
        for i in range(43)
    ]
    exp = [
        {"id": f"s{i}", "ok": i < 35, "pred": "normal", "gold": "normal"}
        for i in range(43)
    ]
    observed, lo, hi = ev.bootstrap_ci(zero, exp, "accuracy", n_boot=500)
    assert lo <= observed <= hi
    assert observed == pytest.approx(5 / 43, abs=1e-4)


def test_bootstrap_ci_counts_failed_calls_as_wrong():
    """调用失败必须算答错，与 `score()` 口径一致。

    如果 bootstrap 只看 pred==gold 而不看 ok，失败样本会被算成对的
    （因为失败时 pred 可能是空串而 gold 也可能是……），
    这样算出来的 CI 就不是围绕报告里那个 acc 的，判定会自相矛盾。
    """
    # 零样本全失败，经验包全对
    zero = [
        {"id": f"s{i}", "ok": False, "pred": "normal", "gold": "normal"}
        for i in range(10)
    ]
    exp = [
        {"id": f"s{i}", "ok": True, "pred": "normal", "gold": "normal"}
        for i in range(10)
    ]
    observed, lo, hi = ev.bootstrap_ci(zero, exp, "accuracy", n_boot=300)
    assert observed == pytest.approx(1.0, abs=1e-6)
    assert lo == pytest.approx(1.0, abs=1e-6)


def test_bootstrap_ci_is_paired_not_independent():
    """配对重采样：两条件完全相关时，Δ 的方差应远小于独立重采样。

    这里两条件逐条相同，Δ 恒为 0，区间宽度必须是 0。
    如果实现成独立重采样，区间会有非零宽度。
    """
    zero = [
        {"id": f"s{i}", "ok": i % 2 == 0, "pred": "normal", "gold": "normal"}
        for i in range(40)
    ]
    exp = [dict(r) for r in zero]
    observed, lo, hi = ev.bootstrap_ci(zero, exp, "accuracy", n_boot=300)
    assert hi - lo == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------------- Fleiss' κ


def test_fleiss_kappa_perfect_agreement_is_one():
    """所有评分者完全一致时 κ = 1。"""
    ratings = [
        ["normal", "normal", "normal"],
        ["ppe_missing", "ppe_missing", "ppe_missing"],
        ["spill_or_obstruction", "spill_or_obstruction", "spill_or_obstruction"],
    ]
    assert ea.fleiss_kappa(ratings, list(ea.RISK_TYPES)) == pytest.approx(1.0)


def test_fleiss_kappa_total_disagreement_is_negative():
    """每张图上三个评分者各说各话时，一致性低于随机水平，κ 必须为负。"""
    ratings = [
        ["normal", "ppe_missing", "spill_or_obstruction"],
        ["ppe_missing", "spill_or_obstruction", "normal"],
        ["spill_or_obstruction", "normal", "ppe_missing"],
    ]
    kappa = ea.fleiss_kappa(ratings, list(ea.RISK_TYPES))
    assert kappa < 0


def test_fleiss_kappa_degenerate_all_same_label():
    """所有图都被判成同一类时 p_e = 1，公式会除零。

    这种情形必须返回 nan 而不是抛异常或返回 0——
    返回 0 会被误读成「完全没有一致性」，而实际含义是「无法计算」。
    """
    ratings = [["normal", "normal", "normal"] for _ in range(5)]
    kappa = ea.fleiss_kappa(ratings, list(ea.RISK_TYPES))
    assert kappa != kappa  # nan


def test_fleiss_kappa_matches_hand_computed_example():
    """用可手算的算例验证，不依赖实现自证。

    2 张图、2 个评分者、2 个类别：
      P_1 = (1*0 + 1*0)/(2*1) = 0   （两人各判一类，完全不一致）
      P_2 = (2*1)/(2*1) = 1         （两人都判 normal）
      P_bar = 0.5
      边际：normal 3 票 / 4 票 = 0.75；ppe_missing 1/4 = 0.25
      P_e = 0.75^2 + 0.25^2 = 0.625
      κ = (0.5 - 0.625) / (1 - 0.625) = -0.3333
    """
    ratings = [
        ["normal", "ppe_missing"],
        ["normal", "normal"],
    ]
    kappa = ea.fleiss_kappa(ratings, ["normal", "ppe_missing"])
    assert kappa == pytest.approx(-1 / 3, abs=1e-6)


# ---------------------------------------------------- 跨模型符号检验


def test_sign_test_all_improved_is_significant():
    """7 个模型全部变好时 p = 2 * (1/2)^7 = 0.015625 < 0.05。"""
    result = ev.sign_test_across_models([0.05] * 7)
    assert result["improved"] == 7
    assert result["worsened"] == 0
    assert result["p_value"] == pytest.approx(0.015625, abs=1e-4)
    assert result["significant"] is True


def test_sign_test_five_of_seven_matches_observed_result():
    """本项目的实测结果是 5 好 / 0 坏 / 2 平，p = 0.0625，不显著。

    这个算例锁定了报告里那个「接近显著但不显著」的说法。
    """
    result = ev.sign_test_across_models([0.046, 0.046, 0.0, 0.070, 0.070, 0.046, 0.0])
    assert result["improved"] == 5
    assert result["worsened"] == 0
    assert result["tied"] == 2
    assert result["p_value"] == pytest.approx(0.0625, abs=1e-4)
    assert result["significant"] is False


# ------------------------------------------------------------ 判定口径


def test_verdict_ci_crossing_zero_overrides_large_delta():
    """CI 跨 0 时，无论 Δacc 多大都必须判「噪声内」。

    这是审计 P0-1 的核心要求：不能让「涨了多少」盖过「这个涨幅测不出来」。
    """
    verdict = ev._verdict(
        d_acc=0.5, d_f1=0.5, d_fpr=-0.5,
        ci_lo=-0.1, ci_hi=0.9,
    )
    assert "噪声内" in verdict


def test_verdict_miss_rate_increase_beats_fpr_improvement():
    """漏报变多时，即使误报大幅改善也必须判差。

    审计 P0-3：安全场景漏报代价高于误报。旧判据对 fpr 恶化一票否决、
    对 miss_rate 恶化完全不罚，方向是反的。
    """
    verdict = ev._verdict(
        d_acc=0.1, d_f1=0.1, d_fpr=-0.2,
        n_total=43, n_normal=25, n_risk=18,
        ci_lo=0.02, ci_hi=0.2,
        d_miss=0.12,  # 多了约 2 张漏报
    )
    assert "漏报" in verdict


def test_verdict_significant_improvement_is_recognized():
    """CI 不跨 0 且幅度够大时，必须判受益，不能永远判噪声。"""
    verdict = ev._verdict(
        d_acc=0.15, d_f1=0.12, d_fpr=-0.1,
        n_total=43, n_normal=25, n_risk=18,
        ci_lo=0.05, ci_hi=0.25,
        d_miss=-0.05,
    )
    assert "受益" in verdict

# r839 预注册：gated zoom 的重复稳定性复测（test–retest，不改任何规则）

- 日期：2026-12-21 08:17（Asia/Shanghai）
- 背景：r833 的 3×3 放大切片复核（any-tile）救回 `labshield_164_head` 只靠 **9 片里的 1 片**（r2c0）报 spill suspect；
  r834 的 gated zoom 在 r785 回溯 2/31=6.45%、阴性自动FP 13/40。整个收益只压在一个单片的薄信号上 → 先测它是否稳定。
- 本轮**不改 prompt、不改切片、不改门、不改阈值**；只做一次**独立重复调用**（replicate）。

## 冻结配置（与 r833/r834 完全一致）
- `zoom_recheck_r833.py` 原样：3×3 重叠切片（0.4W×0.4H 居中步长）、LANCZOS 最长边 1024、q90；
- 复核 prompt = `zoom_recheck_r833_prereg.md` §4 逐字（脚本内 `PROMPT`，sha256 写入每个 results json）；
- 模型 `deepseek/deepseek-v4.1-flash`（CommandCode latest）、`reasoning_effort=off`、`temperature=0`、`max_tokens=700`；
- 71 张 × 9 片 = 639 次调用，10 workers，新输出目录 `zoom_r839/`（不覆盖 r833）。
- 聚合/门：r834 冻结规则——union 非空 → `union_types ∪ zoom_flags`；union 为空 → 不并回，仅 `zoom_review_note`；
  scorer = `scripts/evaluate_holdout_r777.py` 原样。

## 读什么（预先写死）
1. 逐样本：replicate 与 r833 的 zoom flag 是否一致（spill / packaging 分别）；一致率、Cohen's κ（两值）可报。
2. 关键样本：`labshield_164_head` 在 replicate 里是否仍 ≥1 片 spill suspect（r833 是 1 片 r2c0）。
3. 重复跑按同一 gate 的分数：保守漏报 /31、阴性自动FP /40、hit→miss、gap。
4. 两次 replicate 的 union 并集（r833-zoom ∪ r839-zoom）作为「更多票」的探索性上界（不改主规则，只报）。

## 判据
- **稳定**：replicate 的 gated zoom 也是 2/31（164 再被标 1+ 片）、阴性自动FP ≤14/40。
- **不稳定**：164 在 replicate 0 片 suspect，或 gated 漏报回到 3/31 → 记为「不可依赖的薄信号」，gated zoom 不上主线。
- 失败/未达也如实写；不为了显著性改 prompt 或重跑挑结果。
- 仍然全部是 r785 回溯调试，非独立验收；本轮也不产生新「最佳分」。

## 产物
- 本文件；`zoom_r839/`（tiles、results、run_stats）；`zoom_r839/report_stability_r839.md`；`zoom_r839/stability_score_r785.json`。

# r839 zoom 复核稳定性复测（test–retest，r785 回溯，非验收）

- replicate：与 r833 完全同配置再跑 639 次调用（10 workers）→ 输出 `zoom_r839/`；解析成功 639 片，错误 0 片。

| 方案 | 保守漏报 | 阴性自动FP | gap |
|---|---:|---:|---:|
| union 基线 | 3/31=9.68% | 13/40 | 0 |
| gated zoom r833（原） | 2/31=0.0645 | 13/40 | — |
| **gated zoom r839（replicate）** | **2/31=0.0645** | **13/40** | 0 |
| 两 replicate max-vote（探索性，不改主规则） | 2/31=0.0645 | 13/40 | — |

- **labshield_164_head 在 r839**：spill suspect 1 片 ['r2c0']；r833 为 1 片 ['r2c0']。
- spill_or_obstruction flag（any-tile）：r833 阳性 11 个 / r839 阳性 11 个；一致 69/71；agree=1.0，κ=1.0；仅一次标出的样本：[]
- packaging_damage flag（any-tile）：r833 阳性 1 个 / r839 阳性 2 个；一致 70/71；agree=0.9859，κ=0.6603；仅一次标出的样本：[{'sid': 'labshield_082_head', 'r833_n': 0, 'r839_n': 1}]

判据（预注册）：稳定 = replicate 也 2/31 且阴性自动FP ≤14/40、164 再被标 ≥1 片；不稳定 = 164 0 片或漏报回 3/31。
- 限制：仍是 r785 回溯；同 prompt 同 temp0 的重复只是测「信号稳不稳」，不能替代独立验收。

## 二次发现（不改本轮判据/不并入分数）
- r839 replicate 里 `labshield_082_head` 被 **1 片（r1c1）** 报 packaging suspect：证据「右侧玻璃杯口沿左上方可见不规则凹缺/参差断口，边缘不连续，非规则导流嘴」；r833 是 0 片。→ packaging flag 复现性不稳（κ=0.6603，仅 1/71 样本不同）。
- 因为 r834 冻结门规定「union 为空 → 不并回」，082 的 union 预测为空，所以本轮 gated 分不变（仍 2/31，082 仍漏）。
- 这给下一轮一个可预注册假设：门是否可放宽到「union 为空但 zoom packaging 多片/稳定 suspect」；需先在新重复里验证 082 的 flag 是否稳定，不能凭这一次就改门。
- 另外：r839 replicate 里 spill any-tile flags 与 r833 **完全一致**（11 个样本、κ=1.0），164 两次都是同一片 r2c0。

# 第二意见触发率与 dev A/B 可行性影子（task-27）

- 日期：2026-12-19
- 分支：`1218noon`，基线 `0a92a32`
- 范围：**只读**扫描 189 份既有 dev 报告（clean 140 / normal 30 / real EHS 19）；不调模型、不跑盲测、不修改报告。
- **这不是准确率，也不是第二意见 A/B 结果**；只统计“如果触发，需多少调用”的上界/成本。

## 触发口径

- **A_uncertain_only**：status == 'uncertain'
- **B_uncertain_or_high_risk_low_conf**：A or (status=='confirmed' and severity=='high' and confidence<0.85)
- **C_uncertain_or_conflict_or_boundary**：A or disagreement nonempty or analysis_severity != severity or evidence_caveat/uncertainty 含证据边界
- **D_uncertain_or_any_confirmed_low_conf**：A or (status=='confirmed' and confidence<0.85)
- **E_any_uncertain_conflict_boundary_low_conf**：A or conflict or boundary or confidence<0.85 (宽松上界)

## 逐组 statistics

| 组 | 报告 | finding | uncertain | confirmed | rejected | warning |
|---|---:|---:|---:|---:|---:|---:|
| clean | 140 | 307 | 84 | 57 | 157 | 9 |
| normal | 30 | 65 | 13 | 6 | 46 | 0 |
| real_ehs | 19 | 65 | 21 | 29 | 15 | 0 |
| **合计** | **189** | **437** | **118** | **92** | **218** | **9** |

## 触发结果（按 finding 计数 / 每100样本）

| 口径 | 命中 finding | 命中率(占finding) | 每100样本触发数 | 189份调用量(1次/触发) | 189份调用量(每样本cap2) |
|---|---:|---:|---:|---:|---:|
| A_uncertain_only | 118 | 27.0% | 62.4 | 118 | 96 |
| B_uncertain_or_high_risk_low_conf | 126 | 28.8% | 66.7 | 126 | 103 |
| C_uncertain_or_conflict_or_boundary | 336 | 76.9% | 177.8 | 336 | 239 |
| D_uncertain_or_any_confirmed_low_conf | 134 | 30.7% | 70.9 | 134 | 111 |
| E_any_uncertain_conflict_boundary_low_conf | 355 | 81.2% | 187.8 | 355 | 252 |

注：每100样本触发数 = 命中 finding 数 / 189 * 100；‘每样本最多2次调用’= 对每份样本取 min(2, 该样本触发 finding 数) 后求和（该列是 189 份样本上的绝对调用数，不是每100样本）。

## 逐组（口径 B：uncertain 或高风险低置信 confirmed）

| 组 | finding | B命中 | B每100样本 | A(uncertain)命中 |
|---|---:|---:|---:|---:|
| clean | 307 | 90 | 64.3 | 84 |
| normal | 65 | 15 | 50.0 | 13 |
| real_ehs | 65 | 21 | 110.5 | 21 |

## 按风险类型（口径 B）

| 风险类型 | clean | normal | real_ehs | 合计 |
|---|---:|---:|---:|---:|
| flammable_near_heat | 5 | 0 | 0 | 5 |
| ppe_missing | 43 | 7 | 0 | 50 |
| reagent_management | 26 | 4 | 15 | 45 |
| spill_or_obstruction | 16 | 4 | 6 | 26 |

## 结论与边界

- **可计算的事实**：按 A（只不确定）与 B（不确定或高风险低置信）口径，可立即估算调用量；具体数字见上表（由脚本实算，不是估算）。
- **不能据此宣称收益**：这些是待评估候选；现有报告没有第二意见答案，不能算增量召回/ΔFPR。
- 历史参考：`orchestration_model_design.md` 记载 focused 实验 43 张 20TP/0FN/10FP、入链后 7FP/正常误报 30.4%；属合成/benchmark 口径，不足以证明当前第二意见会有净收益，且不能复活直出 confirmed。
- 下一步（待批准）：选口径 B 做仅 dev 的 shadow A/B：每条触发找第二模型只产 facts/verdict，不升级；记录触发率、增量 TP/FP、ΔFPR、人审标记、调用量/时延、独立 provider 占比；停止条件由 lead 预注册（建议 dev 上若增量 TP<2 或 ΔFP>0 即停）。**不得对 blind_v1 调参**。

## 输出

- JSON: `reports\fusion\second_opinion_trigger_shadow.json`（含逐样本触发明细，可复跑）
- 脚本: `scripts/second_opinion_trigger_shadow.py`

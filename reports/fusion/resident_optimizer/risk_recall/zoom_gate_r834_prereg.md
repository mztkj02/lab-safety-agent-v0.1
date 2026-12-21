# r834 预注册：zoom 二次复核的「已有风险才并回」门（gated zoom）

- 日期：2026-12-21 07:40（Asia/Shanghai）
- 上一轮 r833（回溯）：并集 3/31=9.68%，阴性自动FP 13/40 → 并集 + zoom(any-tile) 2/31=6.45%，阴性自动FP **15/40**。
  zoom 救回 `labshield_164_head`(spill)，但新增 2 个阴性 FP：`extheat_007`（白台面右下角浅褐色旧水渍环）、`epa_mercury_jars_above_sink`（水槽旁红漆台面的磨损/反光被当湿痕）。
- 观察（来自 r833 逐片结果，**同一 r785 上看到**，所以本预注册只是假设，不是盲评）：
  12 个被 zoom 标 spill suspect 的样本里，2 个新增阴性 FP 的并集预测都是 `[]`（并集判该图无任何 core 风险）；
  而 164 的并集预测是 `reagent_management`（已有 core 风险，只是类型没覆盖到 spill）。

## 本轮要检验的单一改动（预注册规则）
**gated zoom**：二次复核结果只对「并集已判有 ≥1 个 core 风险」的样本做类型补强：
- 若 union 的 `predicted_risk_types` 非空：`final = union_types ∪ zoom_flags`，`auto_decision_allowed=true`，`prediction_status=partial`（union 原本非空时保留其 status 规则同 r833）。
- 若 union 为空：**不把 zoom_flags 并进 auto 预测**；保持 `predicted_risk_types=[]`、`prediction_status=no`，只在 `zoom_review_note` 列记一句「zoom 复核 s 片疑似 spill，建议人审看该处」。
- zoom 的 packaging flag 不在本轮判据内（r833 里只有 labshield_055_head 1 个，且 union 已含 packaging，无变化）。
- 其余一切不变：只从 r833 的 `zoom_r833/results/*.json` 读逐片 suspect，union 基线 `v312_union_predictions_r785_statusfilled.csv` 逐字不改，scorer 仍是 `scripts/evaluate_holdout_r777.py`。

## 判据（回溯，非验收）
- 主指标：保守漏报 **≤2/31**（保留 164 救回）且 阴性自动FP **≤13/40**（回到并集水平）。
- hit→miss 必须 0；gap 违规 0；阳性新增错标类型 0。
- 若主指标不达 → 记录负结果，仍只报 r833 的 any-tile 数（6.45%，FP15）与并集数（9.68%，FP13）。
- 这是同一 r785 上「诊断→再提假设→再评」的后续，**不是独立验证**；任何形式（any-tile / gated / ≥2 片）都必须在 fresh blind holdout 复验才能对外说「<10% 已验证」。

## 产物
- 本文件；`zoom_gate_r834_score.py`；`zoom_r834/score_gated_zoom_r785.json`、`zoom_r834/report_r834.md`、`zoom_r834/predictions_r785_union_plus_zoom_gated_r834.csv`。

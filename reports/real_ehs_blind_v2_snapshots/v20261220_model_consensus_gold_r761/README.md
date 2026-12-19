# blind_v2 模型共识金标候选快照 r761（用户r761决策#4）

- 依据：用户2026-12-20 03:02回复“走kimi…3个不同模型…两票一致交第三个复判…一致可直接金标…三个都不一致再走人工复核”。
- 基础：canonical r5（147行×28列）原值保留；追加 gold_label/gold_status/gold_risk_types/gold_basis/model_consensus_* 等列。
- **逐行gold_label**：True 145/147（human_wechat 43 + model_consensus 102）；False 2/147（bv2_0091/bv2_0142转人工复核）。
- 共识金标（102）：no73/yes15/partial14；yes类型 reagent10/food2/spill2/heat1；gold_basis=user_authorized_3model_consensus_r761（非人工双标gold）。
- **整体快照 is_gold=false / blind_metric_eligible=false / public_release_allowed=false**：2行未金标 + source authorization 147 pending；不是完整冻结金标集，不对外。
- 模型：Qwen3.8-Flash + DeepSeek-V4.1-Flash + GLM-5.4（第三模型复判GLM 101条/Qwen 1条）；Kimi仅列事实；完整审计见 reports/fusion/blind_v2_model_consensus_gold_r761.json。
- 限制：共识金标非人工双标；facts缺PPE穿戴描述→ppe_missing=0是输入盲区；gold partial14仍灰；旧r5/r6/r7未改。

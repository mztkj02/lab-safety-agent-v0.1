# blind_v2 模型共识金标候选快照 r761

- 新目录 `reports/real_ehs_blind_v2_snapshots/v20261220_model_consensus_gold_r761/`；基于canonical r5（147行原值保留）；旧r5/r6/r7未改。
- **逐行 gold_label=True 145/147**（human_wechat 43 + 模型共识 102）；**False 2**（bv2_0091, bv2_0142 转人工）。
- 共识金标102：no 73 / yes 15 / partial 14；yes类型 {'food_or_drink': 2, 'spill_or_obstruction': 2, 'flammable_near_heat': 1, 'reagent_management': 10}。
- **整体 is_gold=false / blind_metric_eligible=false / source auth147 pending / public_release=false**：2行未金标+来源授权未解，不是完整冻结金标集。
- 金标依据：user_authorized_3model_consensus_r761（模型共识，非人工双标）；human_wechat 43沿用用户标签。
- 重要限制：事实层没有PPE穿戴描述→ppe_missing=0是输入盲区；gold partial14仍灰；共识非人工双标gold；不用于对外/验收。

文件：README/ERRATA/AUTHORIZATION_DECISION/SHA256SUMS/snapshot_labels.csv/snapshot_manifest.json（7文件，全LF）。

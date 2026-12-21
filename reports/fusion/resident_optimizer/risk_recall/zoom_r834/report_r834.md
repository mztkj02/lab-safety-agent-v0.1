# r834 gated zoom（仅在 union 已有 core 风险时并回 zoom 类型）· r785 回溯（非独立验收）

| 方案 | 保守漏报 | 阴性自动FP | gap |
|---|---:|---:|---:|
| union（v3.1∪v3.2） | 3/31=0.0968 | 13/40 | 0 |
| union + zoom any-tile（r833） | 2/31=0.0645 | 15/40 | 0 |
| **union + zoom gated（r834）** | **2/31=0.0645** | **13/40** | 0 |

- 规则：union 预测非空 → 并回 zoom flags；union 为空 → 不并回，仅 `zoom_review_note` 建议人审（本轮 ['extheat_007', 'epa_mercury_jars_above_sink']）。
- 与 union 配对：hit→hit 28 | hit→miss 0 | miss→hit ['labshield_164_head'] | miss→miss 2
- 与 any-tile 配对：FP→FP 13 | FP→clean 2 | clean→FP 0
- zoom 实际并回：{'labshield_164_head': 'spill_or_obstruction'}；阳性新增错标类型 []；abstain 阳 0 负 0

| 类型 | union TP/FN/FP | gated TP/FN/FP |
|---|---|---|
| reagent_management | 18/0/11 | 18/0/11 |
| flammable_near_heat | 3/0/0 | 3/0/0 |
| spill_or_obstruction | 5/1/8 | 6/0/8 |
| packaging_damage | 3/2/4 | 3/2/4 |

- 预注册判据：{"misses_le_2": true, "fp_le_13": true, "hit_to_miss_0": true, "gap_0": true, "extra_wrong_0": true, "all_pass": true}
- 限制：门是看过 r833 同一 r785 的 2 个新增 FP 后提的假设，仍在同一 r785 上评 → 回溯调试，有过拟合风险；fresh blind holdout 才能验收。

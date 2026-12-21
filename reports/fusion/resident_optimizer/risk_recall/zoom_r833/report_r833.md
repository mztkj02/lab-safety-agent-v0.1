# r833 高分辨率 3×3 切片二次复核 · r785 回溯结果（非独立验收）

- 输入 71 张 × 9 片 = 639 次 DS V4.1 Flash latest 调用（prompt 见 `zoom_recheck_r833_prereg.md`）。
- **union 基线：保守漏报 3/31 = 0.0968，阴性自动FP 13/40**
- **union + zoom(any-tile)：保守漏报 2/31 = 0.0645，阴性自动FP 15/40**
- 转移：hit→hit 28 | hit→miss 0 | miss→hit 1 ['labshield_164_head'] | miss→miss 2 ['labshield_082_head', 'epaextra_002']
- 阴性：FP→FP 13 | FP→clean 0 | clean→FP **2** ['extheat_007', 'epa_mercury_jars_above_sink'] | clean→clean 25
- zoom 新增阴性 FP 样本 2 个：['extheat_007', 'epa_mercury_jars_above_sink']
- zoom 在阳性上补对类型：['labshield_164_head']；补错类型（额外错标）：[]
- gap 违规 0；阳性 abstain 0；负 abstain 0

| 类型 | 支持 | union TP | union FN | union FP | +zoom TP | +zoom FN | +zoom FP |
|---|---:|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 18 | 0 | 11 | 18 | 0 | 11 |
| flammable_near_heat | 3 | 3 | 0 | 0 | 3 | 0 | 0 |
| spill_or_obstruction | 6 | 5 | 1 | 8 | 6 | 0 | 10 |
| packaging_damage | 5 | 3 | 2 | 4 | 3 | 2 | 4 |

- 辅助：≥2 片同意 → 漏报 3/31，阴性自动FP 14/40。
- 限制：r785 已参与 v3/v3.1/v3.2/并集设计，本轮只看 r785 且看过漏例 → 回溯调试，不是独立验收；需 fresh blind holdout 复验。

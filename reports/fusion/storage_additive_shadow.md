# storage additive shadow（189 份既有 dev 报告）

- 状态：**no_real_storage_sidecar**
- 结论：189 份既有 dev 报告的 facts 均无 storage_observations；无可用真实 sidecar，未执行真实 additive 验收，不能宣称通过。
- 验收口径：`not_evaluated_no_real_sidecar`；不接 pipeline、不改既有报告、不运行 blind_v1。
- shelf：保留既有 findings，additive 仅在内存追加 shadow candidate；未做 atomic cutover。

## 扫描与分组

扫描 189/189；完整计数：`True`。

| 分组 | 报告数 | 预期 | 含 sidecar | shadow candidates | shelf 保留 |
|---|---:|---:|---:|---:|---|
| clean | 140 | 140 | 0 | 0 | True |
| normal | 30 | 30 | 0 | 0 | True |
| real_ehs | 19 | 19 | 0 | 0 | True |

## 总量与字段完整率

- 含 storage observations 的样本：0
- observations：0；无效样本：0；shadow candidates：0
- shelf baseline canonical JSON 保留：189/189 样本

无真实 observation，字段 complete/unknown/confirmed 完整率不可评估；零计数不是验收通过。

## 逐样本 diff 索引

完整逐 observation、追加 decision、证据链与 baseline SHA 见同名 JSON。

| 样本 | 分组 | 状态 | observations | candidates | baseline findings | shelf | 新增 decision |
|---|---|---|---:|---:|---:|---|---:|
| brokenglass_01 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| brokenglass_02 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| brokenglass_03 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| bulging_01 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| bulging_02 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| bulging_03 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_005 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_006 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_011 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_016 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_021 | clean | no_real_storage_sidecar | 0 | 0 | 9 | True | 0 |
| commons_031 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_035 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_037 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_041 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_042 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_044 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| commons_045 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_046 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_047 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| commons_048 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_049 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_051 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| commons_054 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_055 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_061 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_064 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_066 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_067 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_068 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_069 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_070 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_071 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_075 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| commons_076 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_077 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| commons_078 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| commons_079 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_080 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_082 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_083 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_084 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_108 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_109 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_134 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_141 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_148 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_150 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_151 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_152 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_154 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_155 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_156 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_157 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| flammable_01 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| flammable_02 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| flammable_03 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| food_01 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| food_02 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| food_03 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| obstruction_01 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| obstruction_02 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| obstruction_03 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| packaging_01 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| packaging_02 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| packaging_03 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| reagent_01 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_015 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_021 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_022 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_025 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_047 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_049 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_050 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_057 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_058 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_068 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_070 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| risk_074 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_099 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_104 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_105 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| risk_106 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_107 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_108 | clean | no_real_storage_sidecar | 0 | 0 | 15 | True | 0 |
| risk_109 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_117 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| risk_119 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_120 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_124 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_136 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| risk_148 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_152 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_154 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_155 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_158 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_161 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_163 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_164 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_165 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_167 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_168 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_170 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| risk_171 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_172 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_173 | clean | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| risk_174 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_177 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_180 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_182 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_183 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_184 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_185 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_186 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_188 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_189 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_192 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_193 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_194 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_195 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_196 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_197 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_198 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_201 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_202 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_203 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_206 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_207 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_208 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_209 | clean | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| risk_210 | clean | no_real_storage_sidecar | 0 | 0 | 4 | True | 0 |
| risk_211 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_212 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| risk_213 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_214 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| risk_216 | clean | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| risk_217 | clean | no_real_storage_sidecar | 0 | 0 | 10 | True | 0 |
| spill_01 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| spill_02 | clean | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| spill_03 | clean | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_005 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_006 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_011 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_016 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_021 | normal | no_real_storage_sidecar | 0 | 0 | 6 | True | 0 |
| commons_031 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_035 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_037 | normal | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_041 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_042 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_044 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_045 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_046 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_047 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_048 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_049 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_051 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_054 | normal | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_055 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_061 | normal | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| commons_064 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_066 | normal | no_real_storage_sidecar | 0 | 0 | 11 | True | 0 |
| commons_067 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_068 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_069 | normal | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| commons_070 | normal | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| commons_071 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_075 | normal | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| commons_076 | normal | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| commons_077 | normal | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| ehs_003_nefu_20240914_p03_004 | real_ehs | no_real_storage_sidecar | 0 | 0 | 7 | True | 0 |
| ehs_004_nefu_20240914_p03_006 | real_ehs | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| ehs_005_nefu_20240914_p03_007 | real_ehs | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| ehs_008_nefu_20240914_p04_012 | real_ehs | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| ehs_014_nefu_20240914_p04_018 | real_ehs | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| ehs_015_nefu_20240914_p04_019 | real_ehs | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| ehs_017_nefu_20250708_p03_001 | real_ehs | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| ehs_018_nefu_20250708_p03_002 | real_ehs | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| ehs_019_nefu_20250708_p03_004 | real_ehs | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| ehs_023_nefu_20250708_p04_016 | real_ehs | no_real_storage_sidecar | 0 | 0 | 9 | True | 0 |
| ehs_028_nefu_20250929_p03_003 | real_ehs | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| ehs_035_shu_2023_06_p04_005 | real_ehs | no_real_storage_sidecar | 0 | 0 | 0 | True | 0 |
| ehs_036_shu_2023_06_p04_006 | real_ehs | no_real_storage_sidecar | 0 | 0 | 5 | True | 0 |
| ehs_037_upc_mechatronic_2025_p02_008 | real_ehs | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| ehs_039_nefu_20250429_p03_001 | real_ehs | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| ehs_040_nefu_20250429_p04_009 | real_ehs | no_real_storage_sidecar | 0 | 0 | 3 | True | 0 |
| ehs_041_nefu_20250429_p05_017 | real_ehs | no_real_storage_sidecar | 0 | 0 | 1 | True | 0 |
| ehs_042_nefu_20250429_p05_020 | real_ehs | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |
| ehs_044_bucea_2025_p06_022 | real_ehs | no_real_storage_sidecar | 0 | 0 | 2 | True | 0 |

## 后续可接活清单

1. 由受控专用 storage 预检生成真实 sidecar，并绑定实际图片 SHA、尺寸和 provenance。
2. 在真实 sidecar 上重跑逐样本、逐 observation、证据链 additive diff，并人工复核正负例。
3. 仅用 dev 校准 confidence 门槛；不得使用 blind_v1 调参。
4. additive 验收后再评审 atomic-cutover；当前 shelf 保持开启且不得退役。

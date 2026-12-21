# glm-4v-flash · v3.1 risk 盲评评分（r865，r785 回溯）

- 71 张；完成评分 71/71；strict JSON 67，容错字段救援 4（其中无最终判决 2 张 ['commons_317', 'commons_355'] 按 abstain 处理）
- **保守漏报 12/31 = 0.3871**（DS latest v3.1: 4/31 = 0.129）
- **阴性自动FP 32/40**（DS latest v3.1: 9/40）
- 命中 19；阳性abstain 1；阴性abstain 1；gap违规 0；gap_guard_ok=True

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 12 | 6 | 11 | 0.6667 | 0.5217 |
| packaging_damage | 5 | 3 | 2 | 46 | 0.6 | 0.0612 |
| spill_or_obstruction | 6 | 4 | 2 | 25 | 0.6667 | 0.1379 |
| flammable_near_heat | 3 | 0 | 3 | 1 | 0.0 | 0.0 |

## 与 DS latest v3.1 配对（gold 阳性31）
- hit→hit 18 | hit→miss 9 ['risk_022', 'risk_044', 'commons_245', 'commons_092', 'commons_317', 'commons_345', 'commons_357', 'commons_177', 'epaextra_011'] | miss→hit 1 ['commons_141'] | miss→miss 3
- 阴性: fp→fp 8 | fp→clean 1 | clean→fp 24 ['risk_074', 'risk_066', 'risk_104', 'commons_072', 'commons_093', 'commons_099', 'commons_100', 'commons_308', 'commons_331', 'commons_334', 'risk_124', 'risk_136', 'commons_167', 'commons_170', 'risk_154', 'risk_163', 'risk_164', 'risk_210', 'extheat_007', 'extheat_016', 'extheat_029', 'extheat_034', 'epa_chemicals_above_utensils', 'epa_mercury_jars_above_sink'] | clean→clean 7

## 限制
- r785 已参与诊断/prompt 设计 → 回溯调试，不是独立验收。
- GLM 语义弱（bbox 历史 AP≈0；审计曾被判假阳性/不一致），只可作低能力对照。

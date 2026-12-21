# qwen2.5vl:3b(local) · v3.1 risk 盲评评分（r865，r785 回溯）

- 71 张；完成评分 71/71；strict JSON 69，JSON 修复 0，字段正则救援 1，失败 1
- **保守漏报 4/31 = 0.129**（DS latest v3.1: 4/31 = 0.129）
- **阴性自动FP 39/40**（DS latest v3.1: 9/40）
- 命中 27；阳性abstain 0；阴性abstain 1；gap违规 0；gap_guard_ok=True

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 18 | 0 | 48 | 1.0 | 0.2727 |
| packaging_damage | 5 | 5 | 0 | 64 | 1.0 | 0.0725 |
| spill_or_obstruction | 6 | 3 | 3 | 49 | 0.5 | 0.0577 |
| flammable_near_heat | 3 | 2 | 1 | 48 | 0.6667 | 0.04 |

- 预测类型分布: {'packaging_damage': 69, 'reagent_management': 66, 'spill_or_obstruction': 52, 'flammable_near_heat': 50}；平均每图预测 3.34 类
- 漏报 IDs: ['risk_022', 'epaextra_004', 'epaextra_007', 'epaextra_011']
- 阴性自动FP IDs: ['risk_052', 'risk_068', 'risk_074', 'risk_066', 'risk_104', 'commons_072', 'commons_093', 'commons_099', 'commons_100', 'commons_109', 'commons_115', 'commons_308', 'commons_331', 'commons_334', 'commons_355', 'commons_356', 'risk_110', 'risk_111', 'risk_124', 'risk_136', 'commons_167', 'commons_170', 'risk_154', 'risk_163', 'commons_095', 'risk_164', 'risk_210', 'extkimi_003', 'extkimi_004', 'extkimi_005', 'extheat_004', 'extheat_007', 'extheat_013', 'extheat_015', 'extheat_016', 'extheat_017', 'extheat_029', 'extheat_034', 'epa_chemicals_above_utensils']

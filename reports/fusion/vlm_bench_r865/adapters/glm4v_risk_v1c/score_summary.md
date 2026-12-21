# GLM-4V-Flash · 短 prompt `glm4v_risk_v1c` 评分（r867，r785 回溯调试）

- 模型 glm-4v-flash；71 张；max_tokens=1024；temp 0.1/top_p 0.7；无续写；并发 2；墙钟 77.5 s
- prompt `adapters/prompts/glm4v_risk_v1c.md`（714 字符，sha256 debacd9f110c1e50…）
- **保守漏报 26/31 = 83.87%**（长 prompt v3.1：12/31 = 38.71%）
- **阴性自动 FP 6/40 = 15.00%**（长 prompt：32/40 = 80.00%）
- 阳性 abstain 0；阴性 abstain 0；gap 违规 0

## 配对转移（长 prompt v3.1 → 短 prompt glm4v_risk_v1c）

- 阳性31：hit→hit 3 | hit→miss 16 ['risk_049', 'commons_108', 'commons_311', 'commons_321', 'commons_323', 'commons_324', 'commons_326', 'commons_335', 'commons_141', 'commons_353', 'commons_293', 'extkimi_009', 'extkimi_010', 'epaextra_004', 'epaextra_007', 'labshield_055_head'] | miss→hit 2 ['risk_022', 'commons_177'] | miss→miss 10
- 阴性40：fp→fp 4 | fp→clean 28 | clean→fp 2 | clean→clean 6

## per-type

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 1 | 17 | 2 | 0.0556 | 0.3333 |
| flammable_near_heat | 3 | 2 | 1 | 3 | 0.6667 | 0.4 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 2 | 4 | 2 | 0.3333 | 0.5 |
| packaging_damage | 5 | 0 | 5 | 1 | 0.0 | 0.0 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 诊断

- parse modes: {'json': 71}; finish: {'stop': 71}; verdicts: {'risk': 12, 'no': 59}
- 类型被预测次数: {'flammable_near_heat': 5, 'reagent_management': 3, 'packaging_damage': 1, 'spill_or_obstruction': 4}
- 预测类型个数分布: {1: 11, 0: 59, 2: 1}
- verdict=risk 但类型为空: []
- verdict=no 但带类型: []
- confidence: {'n': 71, 'mean': 0.993, 'median': 1.0}; evidence 缺失 0/71
- 耗时: {'mean': 2.17, 'median': 1.83, 'min': 1.25, 'max': 4.99}; tokens: {'prompt': 58796, 'completion': 4524}
- 敏感性（verdict=no 仍计类型）: FP 6/40, 漏报 26/31

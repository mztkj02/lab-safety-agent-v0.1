# GLM-4V-Flash · 短 prompt `glm4v_risk_v1b` 评分（r867，r785 回溯调试）

- 模型 glm-4v-flash；71 张；max_tokens=1024；temp 0.1/top_p 0.7；无续写；并发 2；墙钟 82.3 s
- prompt `adapters/prompts/glm4v_risk_v1b.md`（470 字符，sha256 2af19aad68b230d4…）
- **保守漏报 29/31 = 93.55%**（长 prompt v3.1：12/31 = 38.71%）
- **阴性自动 FP 1/40 = 2.50%**（长 prompt：32/40 = 80.00%）
- 阳性 abstain 0；阴性 abstain 0；gap 违规 0

## 配对转移（长 prompt v3.1 → 短 prompt glm4v_risk_v1b）

- 阳性31：hit→hit 2 | hit→miss 17 ['risk_049', 'risk_057', 'commons_108', 'commons_311', 'commons_321', 'commons_323', 'commons_324', 'commons_326', 'commons_335', 'commons_141', 'commons_353', 'commons_293', 'extkimi_009', 'extkimi_010', 'epaextra_004', 'epaextra_007', 'labshield_055_head'] | miss→hit 0 [] | miss→miss 12
- 阴性40：fp→fp 1 | fp→clean 31 | clean→fp 0 | clean→clean 8

## per-type

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 0 | 18 | 0 | 0.0 | None |
| flammable_near_heat | 3 | 0 | 3 | 1 | 0.0 | 0.0 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 2 | 4 | 1 | 0.3333 | 0.6667 |
| packaging_damage | 5 | 0 | 5 | 0 | 0.0 | None |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 诊断

- parse modes: {'json': 71}; finish: {'stop': 71}; verdicts: {'no': 67, 'risk': 4}
- 类型被预测次数: {'spill_or_obstruction': 3, 'flammable_near_heat': 1}
- 预测类型个数分布: {0: 67, 1: 4}
- verdict=risk 但类型为空: []
- verdict=no 但带类型: []
- confidence: {'n': 71, 'mean': 1.0, 'median': 1.0}; evidence 缺失 0/71
- 耗时: {'mean': 2.28, 'median': 1.88, 'min': 1.15, 'max': 15.89}; tokens: {'prompt': 52193, 'completion': 4158}
- 敏感性（verdict=no 仍计类型）: FP 1/40, 漏报 29/31

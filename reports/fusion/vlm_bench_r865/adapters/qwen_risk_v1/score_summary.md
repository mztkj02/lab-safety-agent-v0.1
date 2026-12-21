# qwen2.5vl:3b · 短 prompt `qwen_risk_v1` 评分（r867，r785 回溯调试）

- 模型 qwen2.5vl:3b；n=71（全量71）；Ollama native /api/chat num_ctx=8192 temp=0 num_predict=1024；串行
- prompt `adapters/prompts/qwen_risk_v1.md`（315 字符，sha256 b26774135dccab33…）
- **保守漏报 11/31 = 35.48%**（长 prompt v3.1 全量 71：4/31 = 12.90%）
- **阴性自动 FP 25/40 = 62.50%**（长 prompt：39/40 = 97.50%）
- 阳性 abstain 0；阴性 abstain 0；gap 违规 0

## 同口径 first-30 子集（预指定，manifest 前30：no14/partial13/yes3）

| 臂 | 漏报 | 阴性FP | abstain(pos/neg) |
|---|---:|---:|---:|
| qwen 长 prompt v3.1 | 1/16 = 6.2% | 14/14 = 100.0% | 0/0 |
| qwen 短 prompt qwen_risk_v1 | 1/16 = 6.2% | 11/14 = 78.6% | 0/0 |
| DS latest v3.1（参考） | 1/16 = 6.2% | 2/14 = 14.3% | 0/0 |

## 配对转移（长 prompt v3.1 → 短 prompt qwen_risk_v1，全量）

- 阳性31：hit→hit 19 | hit→miss 8 ['risk_049', 'commons_357', 'extkimi_001', 'extkimi_009', 'extkimi_010', 'labshield_082_head', 'epaextra_002', 'labshield_055_head'] | miss→hit 1 ['risk_022'] | miss→miss 3
- 阴性40：fp→fp 25 | fp→clean 14 | clean→fp 0 | clean→clean 1

## per-type

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 16 | 2 | 23 | 0.8889 | 0.4103 |
| flammable_near_heat | 3 | 2 | 1 | 1 | 0.6667 | 0.6667 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 2 | 4 | 38 | 0.3333 | 0.05 |
| packaging_damage | 5 | 0 | 5 | 3 | 0.0 | 0.0 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 诊断

- parse modes: {'json': 69, 'json+types_only': 2}; done reasons: {'stop': 71}; verdicts: {'risk': 47, 'no': 24}
- 类型被预测次数: {'flammable_near_heat': 3, 'reagent_management': 39, 'packaging_damage': 3, 'spill_or_obstruction': 40}
- 预测类型个数分布: {1: 11, 0: 24, 2: 35, 4: 1}; 报满4类: 1/71
- verdict=no 但带类型: []
- 耗时: {'sum': 73.2, 'mean': 1.03, 'median': 0.97, 'min': 0.25, 'max': 5.78}; tokens: {'prompt_eval_count_total': 86967, 'eval_count_total': 2047, 'mean_prompt': 1224.9, 'mean_eval': 28.8}
- 敏感性（verdict=no 仍计类型）: FP 25/40, 漏报 11/31

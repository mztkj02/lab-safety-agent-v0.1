# qwen2.5vl:3b · 短 prompt `qwen_risk_v1b` 评分（r867，r785 回溯调试）

- 模型 qwen2.5vl:3b；n=71（全量71）；Ollama native /api/chat num_ctx=8192 temp=0 num_predict=1024；串行
- prompt `adapters/prompts/qwen_risk_v1b.md`（308 字符，sha256 0b129c3bf7c962a0…）
- **保守漏报 9/31 = 29.03%**（长 prompt v3.1 全量 71：4/31 = 12.90%）
- **阴性自动 FP 40/40 = 100.00%**（长 prompt：39/40 = 97.50%）
- 阳性 abstain 0；阴性 abstain 0；gap 违规 0

## 同口径 first-30 子集（预指定，manifest 前30：no14/partial13/yes3）

| 臂 | 漏报 | 阴性FP | abstain(pos/neg) |
|---|---:|---:|---:|
| qwen 长 prompt v3.1 | 1/16 = 6.2% | 14/14 = 100.0% | 0/0 |
| qwen 短 prompt qwen_risk_v1b | 2/16 = 12.5% | 14/14 = 100.0% | 0/0 |
| DS latest v3.1（参考） | 1/16 = 6.2% | 2/14 = 14.3% | 0/0 |

## 配对转移（长 prompt v3.1 → 短 prompt qwen_risk_v1b，全量）

- 阳性31：hit→hit 21 | hit→miss 6 ['risk_044', 'commons_141', 'extkimi_009', 'labshield_082_head', 'epaextra_002', 'labshield_055_head'] | miss→hit 1 ['risk_022'] | miss→miss 3
- 阴性40：fp→fp 39 | fp→clean 0 | clean→fp 1 | clean→clean 0

## per-type

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 16 | 2 | 19 | 0.8889 | 0.4571 |
| flammable_near_heat | 3 | 2 | 1 | 3 | 0.6667 | 0.4 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 3 | 3 | 50 | 0.5 | 0.0566 |
| packaging_damage | 5 | 1 | 4 | 10 | 0.2 | 0.0909 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 诊断

- parse modes: {'json': 65, 'json+types_only': 6}; done reasons: {'stop': 71}; verdicts: {'risk': 71}
- 类型被预测次数: {'flammable_near_heat': 5, 'spill_or_obstruction': 53, 'reagent_management': 35, 'packaging_damage': 11}
- 预测类型个数分布: {1: 42, 2: 27, 4: 2}; 报满4类: 2/71
- verdict=no 但带类型: []
- 耗时: {'sum': 27.7, 'mean': 0.39, 'median': 0.37, 'min': 0.27, 'max': 0.69}; tokens: {'prompt_eval_count_total': 87393, 'eval_count_total': 2184, 'mean_prompt': 1230.9, 'mean_eval': 30.8}
- 敏感性（verdict=no 仍计类型）: FP 40/40, 漏报 9/31

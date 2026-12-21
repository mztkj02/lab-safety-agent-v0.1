# VLM主路 v3 盲评（r811，回溯调试，非独立验收）

- 71张 r785；prompt v3（prompt_v3_prereg_r811.md，只改prompt）；reviewer=CommandCode DeepSeek V4.1 Flash latest
- **保守漏报 5/31 = 0.1613**（v2: 12/31=.3871）；命中 26；阳性abstain 0
- 阴性自动误报 18/40（v2: 18/40）；负abstain 0；gap违规 1

## 配对转移（v2→v3，gold阳性31）
- hit→hit: 16; **hit→miss: 3**; **miss→hit: 10**; miss→miss: 2
- hit→miss ids: ['extkimi_010', 'labshield_082_head', 'labshield_055_head']
- miss→hit ids: ['commons_245', 'commons_092', 'commons_108', 'commons_311', 'commons_317', 'commons_321', 'commons_323', 'commons_324', 'commons_141', 'commons_357']
- 阴性: fp→fp 12; fp→clean 6; clean→fp 6; clean→clean 16

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 18 | 0 | 19 | 1.0 | 0.4865 |
| flammable_near_heat | 3 | 2 | 1 | 1 | 0.6667 | 0.6667 |
| food_or_drink | 0 | 0 | 0 | 1 | None | 0.0 |
| spill_or_obstruction | 6 | 5 | 1 | 7 | 0.8333 | 0.4167 |
| packaging_damage | 5 | 1 | 4 | 1 | 0.2 | 0.5 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 限制
- r785 已参与诊断与措辞设计 → 本轮只算回溯调试；验收需 fresh blind holdout。
- 硬门槛（不得把v2 hit变v3 miss）见上；如 hit→miss>0，不可宣称v3胜。

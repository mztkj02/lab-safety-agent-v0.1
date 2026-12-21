# VLM主路 v3.1 盲评（r817，回溯调试，非独立验收）

- 71张 r785；prompt v3.1（只改prompt）；reviewer=CommandCode DeepSeek V4.1 Flash latest
- **保守漏报 4/31 = 0.129**（v2 .3871 → v3 .1613 → v3.1）
- 命中 27；阳性abstain 0；阴性自动FP 9/40（v3 18/40）；负abstain 0；gap违规 0

## 配对转移 v3 → v3.1（gold阳性31）
- hit→hit 25 | **hit→miss 1** ['commons_141'] | **miss→hit 2** ['extkimi_010', 'labshield_055_head'] | miss→miss 3
- 阴性: fp→fp 9 | fp→clean 9 | clean→fp 0 | clean→clean 22

## 配对转移 v2 → v3.1
- hit→hit 18 | hit→miss 1 ['labshield_082_head'] | miss→hit 9 | miss→miss 3

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 17 | 1 | 8 | 0.9444 | 0.68 |
| flammable_near_heat | 3 | 2 | 1 | 0 | 0.6667 | 1.0 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 5 | 1 | 5 | 0.8333 | 0.5 |
| packaging_damage | 5 | 3 | 2 | 2 | 0.6 | 0.6 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 限制
- r785 已参与诊断与措辞设计 → 只算回溯调试；独立验收需 fresh blind holdout。

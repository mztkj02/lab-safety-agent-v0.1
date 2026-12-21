# VLM主路 v3.2 盲评（r823，回溯调试，非独立验收）

- 71张 r785；prompt v3.2；reviewer=CommandCode DeepSeek V4.1 Flash latest
- **保守漏报 4/31 = 0.129**（v2 .3871→v3 .1613→v3.1 .1290→v3.2）
- 命中 27；阳性abstain 0；阴性自动FP 12/40（v3.1 9/40）；负abstain 0；gap违规 0

## 配对转移 v3.1 → v3.2（硬门槛）
- hit→hit 26 | **hit→miss 1** ['risk_044'] | **miss→hit 1** ['commons_141'] | miss→miss 3
- 阴性: fp→fp 8 | fp→clean 1 | clean→fp 4 | clean→clean 27

## 配对转移 v3 → v3.2
- hit→hit 25 | hit→miss 1 ['risk_044'] | miss→hit 2 ['extkimi_010', 'labshield_055_head'] | miss→miss 3

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 17 | 1 | 11 | 0.9444 | 0.6071 |
| flammable_near_heat | 3 | 3 | 0 | 0 | 1.0 | 1.0 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 5 | 1 | 8 | 0.8333 | 0.3846 |
| packaging_damage | 5 | 3 | 2 | 3 | 0.6 | 0.5 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

- r785 已参与 v3.x 设计 → 只算回溯调试；独立验收需 fresh blind holdout。

# VLM主路 v2 · DeepSeek-V4.1-Flash 盲评基线（r792）

- 71张盲评；新口径（r783裁定+r746/r773/r778/r781）；无gold；非完整pipeline/非验收。
- **保守漏报 12/31 = 0.3871**（abstain算漏）；auto-only 11/30 = 0.3667
- 命中19；阳性abstain 1；阴性自动误报 18/40；negative abstain 1；gap违规0

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 8 | 10 | 11 | 0.4444 | 0.4211 |
| flammable_near_heat | 3 | 2 | 1 | 6 | 0.6667 | 0.25 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 5 | 1 | 7 | 0.8333 | 0.4167 |
| packaging_damage | 5 | 4 | 1 | 2 | 0.8 | 0.6667 |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

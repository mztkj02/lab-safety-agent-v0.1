# VLM(Kimi K3.1 Pro) 主路盲评 · holdout r785 首个基线

- 71张全量盲评（5路，只看图+口径）；**VLM直接风险判断**，无检测器/规则；非完整pipeline、非验收。

## 总体
- 阳性(wide)=yes+partial：31（yes 4 / partial 27）；阴性 40
- **保守漏报 = 21/31 = 0.6774**（abstain算漏）
- auto-only漏报 = 13/23 = 0.5652
- 命中(保守)= 10；阳性中abstain=8；阴性中自动误报=3/40；阴性abstain=6
- gap违规=0；gap guard ok=True

## 分类型
| type | support | tp | fn | fp | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 3 | 15 | 4 | 0.1667 | 0.4286 |
| flammable_near_heat | 3 | 2 | 1 | 0 | 0.6667 | 1.0 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 5 | 1 | 4 | 0.8333 | 0.5556 |
| packaging_damage | 5 | 0 | 5 | 0 | 0.0 | None |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

- 小支持(<5)类型只作探索；gap类型不计验收；仍非验收。

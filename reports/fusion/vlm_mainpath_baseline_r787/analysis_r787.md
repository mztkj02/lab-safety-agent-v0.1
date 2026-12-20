# VLM主路盲评 r787 · 首基线失败（非验收）

- Kimi K3.1 Pro直接风险判断，holdout r785全71张盲评（5路，无gold）；非完整pipeline/非验收。
- **保守漏报 21/31 = 67.7%**（abstain算漏）→远未达<10%；auto-only 13/23 = 56.5%。
- 命中保守10；阳性abstain8；阴性自动误报3/40；阴性abstain6；gap违规0。

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 0 | 0 | 0 | 0 | None | None |
| reagent_management | 18 | 3 | 15 | 4 | 0.1667 | 0.4286 |
| flammable_near_heat | 3 | 2 | 1 | 0 | 0.6667 | 1.0 |
| food_or_drink | 0 | 0 | 0 | 0 | None | None |
| spill_or_obstruction | 6 | 5 | 1 | 4 | 0.8333 | 0.5556 |
| packaging_damage | 5 | 0 | 5 | 0 | 0.0 | None |
| container_bulging | 0 | 0 | 0 | 0 | None | None |

## 漏因（错误分析）
1. **abstain被保守计漏**：8个阳性abstain；其中4个已判对reagent类型（risk_044/057/324/293）但auto=false；另有245/092/323等。
2. **旧口径导致packaging 0/5**：r746旧prompt“包装破裂+内容暴露”；r783用户已裁“缺口/碎裂玻璃器皿=partial packaging（空烧杯也算）”，模型仍把破温度计/碎瓶判spill或no。
3. **多标签漏**：extkimi_009/010 gold packaging但只报spill；labshield_164 gold spill但只报reagent；labshield_055 gold packaging但只报reagent。
4. **reagent no过多**：8个储存瓶/柜标签问题被判“在用无标不报/no”。
5. 好的信号：spill 5/6、heat 2/3、阴性自动误报仅3/40（P高）、gap guard ok。

## 下一步（风险评判v2）
- 用r783最新口径：broken/chipped/cracked glassware/thermometer/container→packaging_damage partial（不要求内容暴露）；storage bottle/cabinet label缺失/不可读→reagent_management partial（不是在用器皿）；允许多标签；逐类型checklist；partial可auto候选，仅覆盖缺口/无法判断才auto=false。
- 同71张重跑v2盲评→对比miss；若仍高，再做VLM facts+确定性规则/OCR/多模型仲裁；仍非验收。

# 模型共识金标 vs Kimi最终AI标签（104条；r762审计）

- 共识金标（r761）=Kimi事实→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4独立判→两票一致→第三模型复判→一致金标；Kimi最终AI标签=r750/r752 Kimi复核。
- **共识金标不是独立于Kimi的证据**；本审计看两者差异。

## 汇总
| 指标 | 值 |
|---|---:|
| 104条状态一致 | **97/104=93.3%** |
| gold yes 15条全部为Kimi yes | 是 |
| 两者yes的类型一致 | 15/15 |
| Kimi yes→共识人审（全不一致） | 2（bv2_0091、bv2_0142） |
| Kimi partial→gold partial | 9 |
| Kimi no→gold partial | 5 |
| gold partial合计 | 14（9+5） |
| Kimi no→gold no | 73 |

## 解读
- 共识流程并没有发现新的gold yes：15条gold yes全部原本就是Kimi yes且类型一致；共识主要作用是把Kimi yes中的2条（0091、0142）打回人审，并把5条Kimi no升为gold partial（加上原Kimi partial9→gold partial14）。
- 因为facts由Kimi列出、三裁判也是AI，一致性高不代表独立验证；不能把共识金标当人工双标gold或独立test。
- 2条人审（bv2_0091、bv2_0142）；gold partial14仍灰；整体快照is_gold=false、source auth pending。

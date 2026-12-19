# Kimi blind_v2 provisional-only 二轮合并（r752；首轮+partial二轮）

- **Kimi K3.1 Pro AI视觉复核，非人工金标/non-gold/非验收/非盲测指标；不改r6/授权。**
- 覆盖：104/104 provisional-only；首轮r750 yes12/partial43/no49；对43张partial用原图+3x放大（0068加4x裁剪）二轮复核：**yes5/partial9/no29**（解决34，仍9）。

## 最终AI标签（二轮合并）
| 状态 | 数量 |
|---|---:|
| yes | 17 |
| partial | 9 |
| no | 78 |

- yes = 首轮12 + 二轮5；no = 首轮49 + 二轮29；partial=仍9。
- 最终yes类型：{'food_or_drink': 2, 'spill_or_obstruction': 2, 'flammable_near_heat': 1, 'reagent_management': 12}；yes+partial类型：{'food_or_drink': 3, 'spill_or_obstruction': 3, 'flammable_near_heat': 2, 'reagent_management': 18}；active_heat：{'no': 100, 'yes': 1, 'unclear': 3}。
- 最终yes IDs（17）：bv2_0002, bv2_0013, bv2_0016, bv2_0022, bv2_0024, bv2_0047, bv2_0049, bv2_0054, bv2_0055, bv2_0060, bv2_0090, bv2_0091, bv2_0095, bv2_0109, bv2_0111, bv2_0139, bv2_0142
- 仍partial（9）：bv2_0018, bv2_0037, bv2_0038, bv2_0050, bv2_0068, bv2_0100, bv2_0101, bv2_0115, bv2_0123

## 边界
- 仅AI视觉复核（同一Kimi模型两轮）；非人工独立gold；r6首轮候选快照保持不变；本合并不写snapshot/gold/授权。
- 9仍partial、以及provisional模型与Kimi冲突仍未人工仲裁；source auth147 pending；104仍缺人工复核；不得用于验收/盲测指标。

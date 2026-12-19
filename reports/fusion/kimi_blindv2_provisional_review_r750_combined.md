# KimiCode blind_v2 provisional-only 104图 AI视觉复核（合并A+B+C；r750）

- **Kimi K3.1 Pro AI复核，非人工金标、非gold、非验收、非盲测指标；不修改snapshot/CSV/授权状态。**
- 覆盖：r4快照104条`human_visual_status==空` provisional-only；A35+B35+C34=104，全部逐张read_image，ID exact cover；43条human已审不在本复核内。

## 1. 汇总结果
| 项目 | 数量 |
|---|---:|
| reviewed | 104 |
| **Kimi yes** | **12** |
| **Kimi partial** | **43** |
| **Kimi no** | **49** |
| 与provisional状态一致 | 19/104 = 18.3% |

### provisional → Kimi 混淆
| provisional | Kimi yes | Kimi partial | Kimi no |
|---|---:|---:|---:|
| yes | 11 | 35 | 41 |
| partial | 1 | 8 | 8 |
| no | 0 | 0 | 0 |

- **provisional模型标签极松**：104条里provisional yes=87（另有partial17）、Kimi仅yes12；41条provisional-yes被Kimi判no、35判partial；provisional-partial仅1条被Kimi判yes。→临时标签不能当gold，blind_v2内部快照若要用必须重标/复核。

### 各part
| part | 图数 | yes | partial | no | 与provisional一致 |
|---|---:|---:|---:|---:|---:|
| A | 35 | 4 | 10 | 21 | 6 |
| B | 35 | 5 | 17 | 13 | 8 |
| C | 34 | 3 | 16 | 15 | 5 |

## 2. Kimi yes（12项）
| sample | 类型 | active_heat | conf | 证据 |
|---|---|---|---|---|
| bv2_0002 | food_or_drink | no | high | 台面有敞开的餐盒、筷子及大量柑橘果皮/食物残渣，另有开口杯装物，属于已食用或暴露食品饮料。 |
| bv2_0016 | flammable_near_heat | yes | med | 左侧电热干燥箱数字显示与绿色按键灯亮起，右侧同一台面紧邻敞开纸箱，目测处于约50cm范围且无隔挡。 |
| bv2_0024 | spill_or_obstruction | no | med | 实验室地面中央及设备周围可见多处连片深色湿亮积液，部分与散落物相邻，形态符合容器外液体滩。 |
| bv2_0049 | reagent_management | no | high | 近看可见白色塑料方桶/液体容器瓶身完全无标签，置于实验地面杂物旁；图中文字亦标注“缺标签”。 |
| bv2_0054 | reagent_management | no | med | 近景黄色气瓶带手写‘空’字且仍接减压阀/压力表，图内标注明确写有‘气瓶缺状态卡’。 |
| bv2_0055 | reagent_management | no | high | 多只绿色带红盖化工桶近景可见，桶身未见标签，图内文字亦标注‘1621_1623无标签’。 |
| bv2_0060 | reagent_management | no | high | 近景多个大型白色塑料桶/罐及小容器，桶身未见可辨标签，图内文字明确提示未贴标签。 |
| bv2_0091 | reagent_management | no | med | 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。 |
| bv2_0095 | reagent_management | no | med | 近景试剂架上多个蓝盖试剂瓶，中央棕色瓶和相邻透明瓶正面未见标签，旁边有带黄色盖的试管。 |
| bv2_0109 | reagent_management | no | med | 近景中央为非普通玻璃器皿的棕色试剂瓶，瓶身标签文字不可辨；周围另有多瓶试剂和容器。 |
| bv2_0111 | reagent_management | no | med | 近景台面前方一只蓝盖透明瓶的瓶身未见标签，后方黄色容器也未见可辨标签；周围为实验器具和试管架。 |
| bv2_0139 | food_or_drink | no | high | 实验台旁两个开放纸箱内直接盛放大量黄色水果，无任何密封覆盖，食品明确暴露于实验区域。 |

## 3. 风险类型分布（Kimi yes vs yes+partial）
| 类型 | yes | yes+partial |
|---|---:|---:|
| ppe_missing | 0 | 0 |
| reagent_management | 8 | 17 |
| flammable_near_heat | 1 | 3 |
| food_or_drink | 2 | 3 |
| spill_or_obstruction | 1 | 34 |
| packaging_damage | 0 | 0 |
| container_bulging | 0 | 0 |

- active_heat：{'no': 100, 'yes': 1, 'unclear': 3}；`partial`多为远距/遮挡/液体新旧/热源活性不明/纯阻挡等需人审。

## 4. 关键冲突/新发现
- 明确new yes：bv2_0002, bv2_0016, bv2_0024, bv2_0049, bv2_0054, bv2_0055, bv2_0060, bv2_0091, bv2_0095, bv2_0109, bv2_0111, bv2_0139。
- 主要冲突：11+张纯阻挡无液体Kimi按当前5A保守未判yes（provisional多标spill/obstruction）；密封饮料按4B不算；other/非七类目标不算；0120/0123液体新旧不明、0142热源活性与易燃性无法核实。
- 典型类型纠正：bv2_0016 Kimi判flammable_near_heat（provisional写spill）；bv2_0139水果开放暴露→food_or_drink。

## 5. 边界/建议
- 以上只是AI内部复核，**不是人工金标/不是gold/不是验收**；104条仍缺人工复核；source授权147 pending、is_gold=false未变。
- 建议：以Kimi复核作为补标/复核线索，冲突/partial交人工或二次独立复核；若要用于盲测，需完成授权/人工双标/仲裁/冻结gold，不能直接写r4/r5。
- 可另存**AI复核内部快照候选（非gold）**供工程测试；不要改现有快照/默认/验收口径。

文件：`kimi_blindv2_provisional_review_r750_part{A,B,C}.json/.md`；本合并报告 `kimi_blindv2_provisional_review_r750_combined.json/.md`。

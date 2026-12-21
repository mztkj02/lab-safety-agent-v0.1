# r840 fresh60：冻结的 gated zoom 流水线应用（无 gold → 只描述，不出分数）

- 输入 60 张 fresh_001..060（`data/real_ehs_fresh_test_r801`，与 r785 sha 交集 0），union = 别人的 r835 两套 DS 盲评预测（v3.1∪v3.2）——未改这些文件。
- 同一 union 规则在 r785 的 statusfilled CSV 上复算：71 行，mismatch **0** → 规则一致，可用于 fresh60。
- fresh60 union 阳性 **29/60**，类型计数 {'packaging_damage': 5, 'reagent_management': 20, 'flammable_near_heat': 4, 'spill_or_obstruction': 2}，status {'partial': 25, 'no': 31, 'yes': 4}（与 r842 summary 29/60、reagent20/packaging5/heat4/spill2 对照）。
- 冻结 zoom 复核：60×9=540 次 DS V4.1 latest（reasoning_effort=off,temp0,max_tokens700）；解析 540 片，错误 0 片。
- zoom any-tile flag：spill 6/60，packaging 0/60（r785 两跑：spill 11/71、packaging 1/71 与 1/71）。
- 闸门后：并回 union 阳性的 4 个 → [('fresh_014', 'spill_or_obstruction'), ('fresh_021', 'spill_or_obstruction'), ('fresh_030', 'spill_or_obstruction'), ('fresh_048', 'spill_or_obstruction')]；被门挡下、仅 review_note 的 1 个 → ['fresh_054']。
- **final 阳性 29/60**，类型 {'packaging_damage': 5, 'reagent_management': 20, 'flammable_near_heat': 4, 'spill_or_obstruction': 6}，status {'partial': 25, 'no': 31, 'yes': 4}。
- **没有 gold，所以没有任何漏报/召回/FP 数字**；fresh60 仍不是 GT 也不是验收集。此表只能作为未来 GT 出来后的「冻结预测」。

## zoom flag 明细
### spill_or_obstruction（6）
- fresh_011: 1 片 ['r2c0']；union=spill_or_obstruction；例证：白色容器左下方木台面有散落亮白反光小液滴及不规则湿痕
- fresh_014: 1 片 ['r1c2']；union=reagent_management；例证：瓶底周围台面有深色不规则湿滩，边缘带亮白高光点，与周围台面明暗差明显
- fresh_021: 1 片 ['r1c0']；union=reagent_management；例证：左下黑色台面中部可见不规则亮白反光斑，边缘参差，与周围台面明暗差明显
- fresh_030: 1 片 ['r2c0']；union=reagent_management；例证：上方蓝色器皿下缘外侧台面有亮白反光斑，轮廓不规则，与周围台面明暗差明显
- fresh_048: 1 片 ['r2c1']；union=reagent_management；例证：台面前缘黑色边条上有一串亮白反光小点/湿膜状斑，轮廓不规则，与周围暗面明暗差明显
- fresh_054: 1 片 ['r0c1']；union=(空)；例证：烧杯外壁右侧有透明液体沿杯壁向下流淌，形成不规则亮边水膜
### packaging_damage（0）

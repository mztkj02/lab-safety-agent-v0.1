# r859 fresh60b（r853）冻结 risk 流水线结果（无 gold → 只描述，不出分数）

- 协议见 `fresh60b_risk_frozen_r857_prereg.md`；本文件是**冻结预测**，不是验收。

- 样本 60（freshb_001..060）。v3.1 阳性 25/60，v3.2 阳性 39/60；status：v31 {'partial': 24, 'no': 35, 'yes': 1}；v32 {'partial': 38, 'no': 20, 'yes': 2}。
- v31 类型 {'reagent_management': 13, 'flammable_near_heat': 1, 'spill_or_obstruction': 1, 'packaging_damage': 17}；v32 类型 {'reagent_management': 21, 'flammable_near_heat': 2, 'spill_or_obstruction': 14, 'packaging_damage': 35}。
- **union 阳性 40/60**，类型 {'reagent_management': 22, 'flammable_near_heat': 2, 'spill_or_obstruction': 14, 'packaging_damage': 35}，status {'partial': 38, 'no': 20, 'yes': 2}。
- zoom any-tile flags：spill 3/60，packaging 2/60（解析 540 片 / 错 0）。
- 冻结门后：并回 0 个 []；仅 review_note 2 个 ['freshb_004', 'freshb_047']。
- **final 阳性 40/60**，类型 {'reagent_management': 22, 'flammable_near_heat': 2, 'spill_or_obstruction': 14, 'packaging_damage': 35}，status {'partial': 38, 'no': 20, 'yes': 2}。
- **没有 gold → 无漏报/召回/FP 数字**；r853 从此为「已用预测池」，不得在其上调参。

## zoom flag 明细
### spill_or_obstruction（3）
- freshb_003: 3 片 ['r1c2', 'r2c0', 'r2c1']；union=packaging_damage;spill_or_obstruction；例证：黑色台面中下部可见不规则反光水膜状斑，带亮白高光边与明暗差
- freshb_004: 1 片 ['r2c0']；union=(空)；例证：左下及中部台面可见不规则亮白高光边与透明水膜状斑，与周围明暗不一
- freshb_047: 1 片 ['r2c0']；union=(空)；例证：下方白色台面可见不规则亮白反光水膜状斑，边缘有高光断口，与周围台面明暗不同
### packaging_damage（2）
- freshb_018: 1 片 ['r2c0']；union=packaging_damage;reagent_management;spill_or_obstruction；例证：台面中右及右下可见多片白色半透明尖锐碎片，疑似玻璃碎片
- freshb_049: 3 片 ['r0c0', 'r0c1', 'r0c2']；union=packaging_damage；例证：右侧玻璃管口下缘可见不规则崩缺、参差缺口，边缘不连续。

## 分布观察（只记不改；无 gold 不能下结论）
- union 预测阳性：r785 42/71（59%）、r801 fresh60 29/60（48%）、**r853 fresh60b 40/60（67%）**；其中 r853 packaging 35/60（58%），v3.2 单独就 packaging 35/60 —— 明显比 r785 的 union（reagent29/spill13/packaging7/heat3）偏 packaging。
- 原因候选：r853 是按 Wikimedia **玻璃器皿/瓶管/热源类别**采的池（category: Laboratory glassware、Erlenmeyer flasks、Test tubes…，52 container + 8 heat），玻璃器皿多，v3.2 的 packaging 宽松口沿句容易大量给 partial；r785 是 risk-topic 筛选的 holdout，阳性率 31/71=44%。基础率/构图不同，**预测阳性率不可直接对比**。
- 因此 r853 上未来若测 conservative miss，可能很低，但 FP/精确率可能是主要问题；等 GT。无 gold 前不在这上面调阈值/措辞。

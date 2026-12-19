# Holdout覆盖缺口分析 r773（为什么还不能验收）

- holdout r773干净47：**42 in-scope共识金标（yes16/partial23/no3）+4人审+1 pending**。
- 42金标类型覆盖（任一）：**PPE 17｜试剂 20｜热源 3｜食品 0｜泄漏/阻挡 0｜包装破损 0｜容器胀气 0**。
- 即7类只覆盖3类；且热源仅3（yes1）。**不能代表全7类端到端风险**，不能用于整体验收。

## 主要缺口
1. **食品/饮料(4B)**：0 — 需教学实验室开封食用/暴露、食品放试剂柜等真场景。
2. **泄漏/阻挡(5A)**：0 — 需可见液滩/泄漏且明确阻挡通道/出口；纯阻挡不算（r761）。
3. **包装破损(6A)/容器胀气(7A)**：0 — 需实际破裂暴露/明显鼓胀的实验室包装，不是普通商品。
4. **活性热源(3B)**：仅3（yes1）— 需更多教学实验室明火/通电加热+近旁易燃物实例。
5. PPE/试剂仍以partial灰区为主（PPE partial5、试剂partial17），yes仅12/3；很多来自产品图/清理/历史场景，in-scope hard positives仍稀缺。

## 下一步定向采集
- 用新来源/关键词定向找：chemical spill in lab、blocked exit lab、damaged reagent bottle、swollen packaging、open food/drink in laboratory、Bunsen burner lab、hot plate lab、alcohol lamp lab等；优先真实教学实验室动手场景，不要产品静物/清理队/舞台/旧照。
- 若你或同学有校内实验室自拍图/视频（同意内部研究）最有价值：真实域、可补4个零覆盖类型与热源。
- 新数据仍须Kimi首筛→3模型共识/人审→独立holdout（排除dev重叠、不进训练）；不得用现有holdout凑全7类。

## 当前可声称
- 仅：新来源47张候选holdout已冻结且与dev/训练hash/id无重叠；42条AI共识标签（PPE/试剂/热源）。
- 不能声称：全7类覆盖、人工双标gold、独立mAP≥90、漏报<10、验收。

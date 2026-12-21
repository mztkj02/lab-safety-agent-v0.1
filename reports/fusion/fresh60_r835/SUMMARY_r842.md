# fresh60（全新60张，模型预标注）汇总 r842

- 数据集：data/real_ehs_fresh_test_r801，60张；许可 CC BY-SA30/CC BY22/CC0 5/PD3；**无 gold、未参与训练**。
- 标注：DS V4.1 Flash（v3 container prompt，4路）60/60、600框；Kimi K3.1 Pro（4路）60/60、647框。**都是模型标注，不是GT**。
- **跨家族一致性（把对方当参考，不是准确率）**：
  - DS vs Kimi-ref：AP50 **.4434**（TP343/647，DS出600框）
  - Kimi vs DS-ref：**.4339**（TP345/600，Kimi出647框）
  - 互匹配率：DS框被Kimi匹配 351/600；Kimi框被DS匹配 359/647
  - 注：44张时的 .619/.545 是偏高的（后16张更难，含密集图）
- **风险**（无gold）：DS v3.1 阳性19、v3.2 24、union 29/60；类型 reagent20/packaging5/heat4/spill2；Kimi risk 只落12/60（429额度）未可比。
- 读法：没有真GT时，两VLM家族互证AP只有 ~.44 → 说明分歧大、也说明“90%”无从谈；fresh60 的框更多更密（600/647 框 vs 56张的439）。
- 下一步：需要独立GT（人审 或 ≥3模型共识）；Kimi risk 等额度重置补。
- 边界：模型标注≠GT；全部探索性，非验收。

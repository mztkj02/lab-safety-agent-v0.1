# 扩展口径r761套到UPC21审计（r763）

- 输入：`kimi_upc2025_risk_audit_r752.json` 的 out-of-scope隐患观察（Kimi AI审计）；映射到用户r761扩展口径；**不是新gate判定/非人工GT/非验收**。

## 映射结果
| 原out-of-scope hazard | 次数 | r761归类 |
|---|---:|---|
| clutter_or_housekeeping | 8 | 杂物除外（excluded） |
| cable_management | 7 | 扩展风险类（risk） |
| chemical_container_storage | 6 | 扩展风险类（risk） |
| power_strip_or_plug | 5 | 扩展风险类（risk） |
| passage_obstruction | 3 | pure_obstruction观察，不计risk |
| open_liquid_container | 1 | 扩展风险类（risk） |
| gas_cylinder_label_wear | 1 | 扩展风险类（risk） |
| oil_container_storage | 1 | 扩展风险类（risk） |
| dirty_floor | 1 | 扩展风险类（risk） |

- 扩展风险类观测次数：**22**（涉及12图：01, 02, 05, 07, 08, 11, 12, 13, 15, 18, 19, 20）
- pure_obstruction观察（不计risk）：**3**（图：03, 12, 16）
- 杂物excluded（不纳入）：**8**（图：03, 05, 10, 14, 15, 16, 18, 19）

## 解读/边界
- 用户r761第2条“扩吧，杂物除外”：UPC21中插排/线缆/化学品桶/油桶/地面/气瓶标签/敞口液体等原有out-of-scope观察均可归入扩展类；杂物/内务(clutter)明确排除。
- 用户r761第1条：纯阻挡(passage_obstruction)映射pure_obstruction仅作观察、不计risk；5A仍保守。
- 只是把已有AI观察映射到新口径，未重跑完整extended gate/未为每类构造结构化字段；不改变核心7类风险；非人工GT/非验收。

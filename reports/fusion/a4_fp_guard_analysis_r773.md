# A4 FP诊断：reagent候选闸门 post-hoc（normal30 dev；非验收）

- r773 PPE豁免后normal30 raw：TP3/FP13/人审6/TN6；P13.64%（剔人审18.75%），R100%。
- 观察：**13/13 FP** 的Kimi r751 reagent槽 `ordinary_glassware=true`（Kimi自己判no_risk）；**3/3 TP** `ordinary_glassware=false` 且 label missing/illegible + clearly_visible；human6是 label_state=null（distant/close/unclear）。
- 提议闸门 `a4_reagent_slot_guard_v0`（仅reagent_management；PPE已豁免）：
  1. `ordinary_glassware=true` → drop（普通玻璃器皿，不计风险）
  2. `label_state ∈ {missing, illegible}` 且 `label_visibility=clearly_visible` → auto risk
  3. 其余 → human_review
- **normal30 guard post-hoc replay**：**TP3 / FP0 / 人审7 / TN18 / FN0**；自动候选精度3/3=100%，Recall3/3；原13 FP中12条ordinary_glassware=true→TN，commons_035（PPE豁免后剩reagent槽label null/cabinet_unclear）→人审。
- **边界**：normal30是dev/post-hoc；Kimi字段与参考标签可能相关；此结果不是独立验证、不是验收；**未改生产**。须在独立test上预注册验证、保留日志后再考虑上线；不得再在normal30上调参。
- 这给A4 FP一个可解释的治理方向（用结构化字段做候选闸门），但独立A4 FP是否降到可接受仍未知。

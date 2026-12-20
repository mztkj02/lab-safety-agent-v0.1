# A4 reagent guard 第二dev集检查（r750 structured fields）r779

- 数据：`kimi_a4_structured_fields_r750.json` 20 slots；其中 **reagent_management 14槽**（pos_a4 3、pos_sh 3、norm_a4 4、norm_sh 4）。
- 用原型`src/a4_reagent_guard.py` guard_reagent_slot 对14槽回放，与Kimi r750视觉判定`visual_verdict_under_user_policy`对比：
  - risk2 → guard risk 2/2 ✓
  - human_review7 → guard human_review 7/7 ✓
  - no_risk5 → guard drop 5/5 ✓
  - **合计14/14一致**；全14槽中ordinary_glassware=true的5槽全部drop（no_risk）。
- 意义：guard规则在另一批A4候选（含pos_a4/pos_sh与ehs_003/028/014等）上自洽，不仅normal30；但r750有4帧(commons_006/016/021/042)与normal30重叠、与Kimi r750判定同源，**仍非独立验证/非验收**。
- 状态：原型+测试；未接生产。需独立test+预注册复核。

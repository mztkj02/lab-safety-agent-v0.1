# 扩展池23阳性·第三模型复判 — Qwen3.8-Flash（task-164, r768）

- 复判人：Qwen3.8-Flash（role=expansion_third_model_rejudge；user_authorized=true；labels_not_viewed=true；not_gold_yet=true）
- 时间：2026-12-20 06:20 +08:00
- 输入：`D:\XHHinfo\tmp\expansion_rejudge_r768\qwen_input.json`（6条，DeepSeek+GLM两票一致、Qwen原判不同）＋ `reports/fusion/risk_definition_user_confirmed_r746.md`
- 口径：独立基于 facts_text，按 r746 七类核心口径 + user7 范围规则（教学/实验动手 in-scope；清理作业/演出/历史影像/产品式静物 out-of-scope，视觉成立时降 partial）。pair 结论仅作参考，可同意可不同意。

## 总表

| sample_id | pair结论 | 复判 status | 复判 risk_types | out_of_scope | agrees | 置信 | 核心理由 |
|---|---|---|---|---|---|---|---|
| incident_048 | partial / [ppe_missing] | partial | ppe_missing | true | ✅ | 0.85 | 俯身直接整理塑料布/袋装物=动手；白防护服+手套但无护目镜/面部防护，三件套不全成立；汞泄漏清理作业非教学→partial |
| incident_049 | partial / [ppe_missing] | partial | ppe_missing | true | ✅ | 0.90 | 普通衣物+高可视背心者仅戴手套弯腰直接搬运袋/桶，无防护衣无眼面/呼吸防护，违规更明显；住宅外清理区 out-of-scope→partial |
| risk_022 | yes / [flammable_near_heat] | yes | flammable_near_heat | false | ✅ | 0.72 | 点燃灯+同台面近旁散放白纸无屏障；active heat 明确，纸=独立明确易燃物，3B口径（同台面≤50cm默认假设）成立，教学场景 in-scope→yes |
| risk_050 | partial / [reagent_management] | partial | reagent_management | true | ✅ | 0.85 | 近看1000ml试剂瓶盛黄色液体无内容物/危害标签，2A成立；但孤立产品式静物照 out-of-scope→partial |
| risk_053 | partial / [reagent_management] | partial | reagent_management | true | ✅ | 0.80 | 敞口无标签琥珀试剂瓶，2A标签缺失成立；产品式静物+瓶内未见液体证据有限→partial |
| risk_101 | partial / [ppe_missing] | partial | ppe_missing | true | ✅ | 0.85 | 白大褂徒手操作玻璃分离装置、无护目镜无手套，三件套不满足成立；历史黑白照片 out-of-scope→partial |

## 汇总

- reviewed = 6；**agree = 6；disagree = 0**（均满足严格条件：status 与 risk_types 集合都与 pair 一致）
- status_counts：yes=1，partial=5，no=0；out_of_scope=true 共5条
- 置信最低项：risk_022（0.72）——facts 仅称“near 同台面”未给实测距离，≤50cm 按 r746 默认假设推断；若用户收紧距离口径可复议。
- 按 r761 协议：第三模型全部同意两票结论 → 该6条满足进入 gold 候选条件，最终由用户裁定；本复判非 gold、未读标签、未改数据、未 commit。

## 逐条备注

1. **incident_048**：防护服可视为大衣级衣物，缺失点仅眼部/面部防护；动手搬运事实清晰，视觉成立，范围降级出 partial。
2. **incident_049**：同画面多数人防护到位，违规主体明确为普通衣物搬运者，证据强度为6条中最高。
3. **risk_022**：唯一 in-scope 条目。active_heat_observation=yes 直接满足“刚熄仍烫/active”前提的强形态（灯点燃中），无豁免路径。
4. **risk_050 / risk_053**：同为产品式静物（reagent bottle 商品照），无标签条件按 2A“近看可见”成立，但均因 out-of-scope 降 partial；053 另叠加未见液体的弱证据。
5. **risk_101**：历史影像属 user7 明确排除类；动手事实与防护缺失均清楚，仅范围降级。

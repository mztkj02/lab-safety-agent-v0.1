# 临时 no 前 10 漏报候选联系表

- 联系表：`reports/real_ehs_blind_v2_adjudication/no_label_top10_contact_sheet.png`
- 数据来源：`reports/real_ehs_blind_v2_adjudication/no_label_risk_scan.json` 的前 10 条，图片使用各条 `file_path` 对应原图。
- 布局：2 列 × 5 行；每格标注 `sample_id`、`first/second/kimi` 状态和 `risk_types`。
- 用途：集中目视复核与人工裁决，优先检查首标与二标/Kimi 判断不一致的候选。

## 状态与边界

**这些条目仅是临时候选；临时 `no` ≠ 人工/金标 `no`，不构成模型评测结论。联系表仅供人工漏报复核，不得作为验收或冻结依据；来源授权仍为 `pending_permission`，`freeze_eligible=false`。**

本次仅新增上述联系表和本说明，未修改任何原始图片、标签、JSON 数据、`src/`、`ui/`、`app/` 或 `tests/`，未运行模型或调用模型 API。

## 前 10 条顺序

1. `bv2_0107` — first=yes / second=no / kimi=no — `flammable_near_heat`
2. `bv2_0001` — first=partial / second=no / kimi=no — `flammable_near_heat`
3. `bv2_0003` — first=yes / second=partial / kimi=no — `spill_or_obstruction`
4. `bv2_0025` — first=yes / second=partial / kimi=no — `other`
5. `bv2_0032` — first=yes / second=partial / kimi=no — `other`
6. `bv2_0089` — first=yes / second=no / kimi=no — `reagent_management`
7. `bv2_0097` — first=yes / second=partial / kimi=no — `spill_or_obstruction`
8. `bv2_0112` — first=yes / second=no / kimi=no — `reagent_management`
9. `bv2_0005` — first=yes / second=no / kimi=no — `spill_or_obstruction`
10. `bv2_0029` — first=yes / second=no / kimi=no — `other`

生成时已逐条校验原图 SHA-256 与 JSON 中记录一致。后续人工结论应另行记录，不应覆盖原始标签。

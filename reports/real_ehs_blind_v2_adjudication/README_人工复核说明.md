# build_v2 / blind_v2 人工复核包（2026-12-19）

这是 147 张 `real_ehs_blind_v2` 候选的人工裁决材料。**现在人工标签仍是 0 行已填；在人工填写完成、授权放行并冻结前，blind_v2 不是金标、不是盲测结果，不得宣称验收通过。**

## 包里有什么

- `联系图/hard25_contact_sheet.png`：25 条硬分歧候选（两个自动评审意见冲突最大）。每格左上角有 `bv2_XXXX` 编号，下面有 first/second/kimi 临时意见与 risk_type（仅作对照，不是金标）。
- `联系图/no_label_top10_contact_sheet.png`：临时 `no` 里最可能漏报的前 10 条（P1），编号 #01–#10，对应 `bv2_0107, bv2_0001, bv2_0003, bv2_0025, bv2_0032, bv2_0089, bv2_0097, bv2_0112, bv2_0005, bv2_0029`。
- `模板/human_review_hard25.csv`：25 条硬分歧的人工回填表（当前人工列全空）。
- `模板/no_label_human_review.csv`：22 条无标签候选的人工回填表（10 条 P1 + 12 条 P2；当前人工列全空）。
- `候选原图/`：147 张候选原图（文件名 `bv2_XXXX.jpeg`，与表格 `sample_id` 对应）。看不清联系图时可逐张放大查看。
- `manifest.json`、`first_pass_labels.csv`、`second_pass_labels.csv` 等仅作索引/原记录，**不是金标**。

## 怎么判（建议）

1. 先看联系图或原图，不要先读其它模型结论；先给 `human_visual_status` 三/四选一：
   - `yes`：画面里直接可见明确风险（不是凭常识补全/设备名称猜的）。
   - `partial`：有风险线索但证据不完整/有歧义/依赖背景。
   - `no`：该条风险不成立或画面不符合；若完全看不到，可填 `unknown` 并在 note 说明。
2. 对 `yes` / `partial` 再给 `human_risk_type`（core 五类：`ppe_missing`、`reagent_management`、`flammable_near_heat`、`food_or_drink`、`spill_or_obstruction`；其它写 `other`）和 `human_evidence_visual`：一句“看到什么 + 在画面哪里”。
3. 填写 `reviewer`（你的称呼/代号）、`reviewed_at`（如 2026-12-19 10:05）、`note` 可选。
4. CSV 原列及只读参考列（first/second/kimi 等）不要改；只填 `human_visual_status`、`human_risk_type`、`human_evidence_visual`、`reviewer`、`reviewed_at`、`note`（无标签表同样还有 `priority` 只读）。

## 最省事的回法

不用在手机上改 CSV，直接微信回我也可以，逐条或几条一起都行：

- 硬分歧：`bv2_0014 否` / `bv2_0003 部分 spill_or_obstruction 纸箱堆在通道` / `bv2_0025 无法判断`
- 无标签：`#03 bv2_0003 部分 spill_or_obstruction 纸箱堆在通道` 等

我收到后按你的原话回填 CSV，并把填写人/时间记为你的答复时间；不会替你改判、不会把你的判断再交给模型改。

## 边界

- 授权仍为 `pending_permission`，`freeze_eligible=false`；人工填完也不自动冻结，需授权确认。
- `hard25_contact_sheet.png` 是 25 条硬分歧；`no_label_top10_contact_sheet.png` 只含 P1 前 10 条（剩余 12 条 P2 在 CSV 中，可之后再判；原图都在包内）。
- 联系图的排布可能与 CSV 行顺序不同，请以每格左上角 `bv2_XXXX` 编号为准。

# real_ehs_blind_v2 双人独立标注、仲裁与冻结协议

- 协议版本：`v1.0`
- 制定日期：2026-12-18（Asia/Shanghai）
- 适用任务：T19，`real_ehs_blind_v2`
- 候选负责人：`blind-v2-label`（T18）
- 第二标注/仲裁负责人：`blind-v2-adjudicator`（T19）
- 当前状态：**协议已建立，等待 T18 候选 manifest 到位**

## 1. 目标与硬边界

建立一份可审计、可复现、冻结后只消费一次的真实 EHS 风险盲测标签集。标签必须由图内直接可见证据支持，不得把来源通报中的文字结论直接当作图内事实。

本阶段严格遵守以下边界：

1. **不运行任何风险模型、检测器、VLM 或端到端盲测。**
2. **不修改主代码、训练配置、阈值、规则或既有数据集。**
3. 不读取 `blind_v1` 的模型预测或失败明细来调整 `blind_v2` 标签；`blind_v1` 已冻结且已消费，不得重跑。
4. 第二标注完成并锁定前，不读取第一标注的 `category/risk_type/issue_description_visual/source_claim/visual_status/disputed/notes`。
5. `partial` 与 `no` 不进入严格正例冻结集；它们保留用于一致性分析和争议审计。
6. 授权未明确放行、哈希不一致、重复或无法裁决的样本不得进入冻结集。

## 2. 文件所有权与输入

### 2.1 T18 候选目录（由 `blind-v2-label` 独占）

- 目录：`reports/real_ehs_blind_v2_candidates/`
- 候选清单：`reports/real_ehs_blind_v2_candidates/manifest.json`
- 第一标注：`reports/real_ehs_blind_v2_candidates/first_pass_labels.csv`
- 联系表：`reports/real_ehs_blind_v2_candidates/contact_sheet_*.jpg`

T18 manifest 至少应包含以下字段：

```text
sample_id,file_path,source_id,institution,institution_type,source_url,source_page,page,sha256,dhash64,category,risk_type,issue_description_visual,source_claim,visual_status,disputed,authorization_status,notes
```

其中 `source_claim` 仅用于来源审计和仲裁阶段核对，不得直接替代图内视觉证据。

### 2.2 T19 仲裁目录（由 `blind-v2-adjudicator` 独占）

- 目录：`reports/real_ehs_blind_v2_adjudication/`
- 协议：`docs/real_ehs_blind_v2_protocol.md`
- Schema 模板：`reports/real_ehs_blind_v2_adjudication/schemas/`

## 3. 双人盲态设计

### 3.1 标注者 A：`blind-v2-label`

- 先按 T18 候选流程完成来源核对、去重和第一标注。
- 第一标注中的 `visual_status/risk_type/issue_description_visual` 必须是对原图的独立判断。
- `source_claim` 单独记录，不得复制进 `issue_description_visual` 作为视觉证据。
- 第一标注完成后只通知“已就绪”，不提前发送标签内容。

### 3.2 标注者 B：`blind-v2-adjudicator`

- 只读取 sanitized manifest 和原图。sanitized manifest 仅保留：

```text
sample_id,file_path,source_id,institution,institution_type,source_url,source_page,page,sha256,dhash64,authorization_status
```

- 不读取第一标注 CSV，不读取候选联系表上的风险说明，不读取任何模型输出。
- 在 `second_pass_labels.csv` 写入并计算 SHA256 后，第二标注才视为锁定。
- 锁定后才解除盲态，读取第一标注并计算一致率。

### 3.3 盲态审计

冻结 manifest 必须记录：

- 第一标注 CSV 的 SHA256；
- 第二标注 CSV 的 SHA256；
- sanitized manifest 的 SHA256；
- 第二标注锁定时间；
- 第一次读取第一标注的时间；
- 标注者与仲裁者身份。

## 4. 标签定义

### 4.1 `visual_status`

| 值 | 定义 | 是否可进入严格正例冻结集 |
|---|---|---|
| `yes` | 原图中有直接、清晰可辨的风险证据，不依赖通报文字即可确认 | 是，仍需仲裁与授权门控 |
| `partial` | 可见部分异常线索，但风险成立依赖不可见背景、材质、状态或来源说明；或图像质量不足以确认 | 否 |
| `no` | 原图中未见目标风险，或所见内容不构成风险 | 否 |

判定原则：

- 只能确认“疑似/可能”时记 `partial`，不得记为 `yes`。
- 标签不可读、材质不可辨认、设备是否通电不可辨认、人员是否佩戴防护不可辨认时，优先 `partial`。
- `source_claim` 与图内观察冲突时，以图内证据为准，并在仲裁阶段记录冲突。

### 4.2 `risk_type`

允许值：

```text
reagent_management
flammable_near_heat
ppe_missing
food_or_drink
spill_or_obstruction
other
```

- `visual_status=no` 时，`risk_type` 留空。
- `visual_status=partial` 时，可填写最可疑的 `risk_type`，但不得据此进入正例冻结集。
- 一张图存在多个风险时，填写**图内证据最直接、最清楚的主要风险**，其余风险写入 `notes`；不要用分号拼接多个主标签。
- `other` 必须是可描述的具体可见风险，不得作为无法判断时的兜底值；无法判断应使用 `partial`。

### 4.3 证据字段

- `evidence_visual`：只写图内可见事实，例如“试剂瓶标签完全脱落，瓶身无化学品名称”；禁止写“通报称违规”。
- `location`：写明图像区域，例如“左侧试剂架第二层”。
- `confidence`：`high|medium|low`，表示对当前视觉判断的信心，不代表风险严重度。

## 5. CSV Schema

所有实际 CSV 使用 UTF-8 with BOM，字段名不得改动。空值使用空字符串，不使用 `N/A`。

### 5.1 `second_pass_manifest.csv`

```text
sample_id,file_path,source_id,institution,institution_type,source_url,source_page,page,sha256,dhash64,authorization_status
```

由 T18 manifest 机械筛选生成，不包含任何第一标注判断字段。

### 5.2 `second_pass_labels.csv`

```text
sample_id,file_path,sha256,visual_status,risk_type,evidence_visual,location,confidence,annotator,annotated_at_iso,notes
```

- `annotator` 固定为 `blind-v2-adjudicator`。
- `annotated_at_iso` 使用带时区的 ISO 8601 时间。
- `yes/partial` 必须填写 `evidence_visual` 和 `location`。

### 5.3 `adjudication_labels.csv`

```text
sample_id,file_path,sha256,annotator_a_visual_status,annotator_a_risk_type,annotator_b_visual_status,annotator_b_risk_type,status_agreement,positive_agreement,risk_type_agreement,disagreement_type,final_visual_status,final_risk_type,final_evidence,adjudicator,adjudicated_at_iso,adjudication_status,freeze_eligible,exclusion_reason,notes
```

- `status_agreement/positive_agreement/risk_type_agreement`：`true|false|not_applicable`。
- `disagreement_type`：`none|visual_status|risk_type|both|data_integrity|authorization`。
- `adjudication_status`：`agreed|adjudicated|unresolved`。
- `freeze_eligible`：`true|false`。

### 5.4 `disagreement_report.csv`

```text
sample_id,file_path,disagreement_type,annotator_a_visual_status,annotator_a_risk_type,annotator_b_visual_status,annotator_b_risk_type,source_claim,adjudicator_finding,final_visual_status,final_risk_type,resolution,adjudicator,adjudicated_at_iso,evidence
```

- `source_claim` 只在第二标注锁定后填入。
- `resolution`：`resolved_a|resolved_b|resolved_third|excluded_unresolved|excluded_authorization|excluded_duplicate|excluded_data_integrity`。

### 5.5 `agreement_metrics.csv`

```text
metric,value,numerator,denominator,notes
```

至少包含：

- `visual_status_exact_agreement`：三分类完全一致率；
- `binary_positive_agreement`：`yes` 与 `not yes` 二分类一致率；
- `cohen_kappa_visual_status`；
- `cohen_kappa_binary_positive`；
- `risk_type_exact_agreement_both_yes`：仅统计两人均判 `yes` 的样本；
- `cohen_kappa_risk_type_both_yes`；
- `disagreement_count`；
- `unresolved_count`；
- `frozen_positive_count`；
- 各类排除数量。

### 5.6 `frozen_labels.csv`

保持与项目既有标签表兼容，并追加审计字段：

```text
sample_id,file_path,split,risk_type,severity,evidence,location,source_url,sha256,visual_status,annotation_a,annotation_b,adjudication_status,freeze_status,notes
```

- `split` 固定为 `real_ehs_blind_v2`。
- `severity` 本协议不评估严重度，固定为 `uncertain`，避免伪造精度。
- `annotation_a/annotation_b` 记录原始 `visual_status:risk_type`。
- `freeze_status` 固定为 `frozen`。

## 6. 流程

1. **候选就绪**：T18 写入 manifest 与第一标注，并通知 T19。
2. **生成 sanitized manifest**：T19 仅复制允许字段，记录源 manifest SHA256。
3. **第二盲标**：T19 逐图查看原图，写 `second_pass_labels.csv`。
4. **锁定第二标**：校验 sample_id 集合、文件存在性、SHA256，写锁定时间与 SHA256。
5. **解除盲态**：读取第一标注，按 sample_id 对齐，计算一致率与争议清单。
6. **仲裁**：对争议样本重新查看原图；必要时查看来源页面上下文，但不得查看模型输出。
7. **冻结门控**：仅保留最终 `yes`、授权放行、哈希一致、非重复、已裁决样本。
8. **写冻结产物**：生成 `frozen_labels.csv` 与 `freeze_manifest.json`，记录所有输入/输出哈希。
9. **停止**：T19 不运行模型。冻结后由 lead 按预注册口径只跑一次盲测。

## 7. 一致率与争议

- 三分类完全一致率：`annotator_a_visual_status == annotator_b_visual_status` 的样本数 / 全部双标样本数。
- 二分类一致率：`(a == yes) == (b == yes)` 的样本数 / 全部双标样本数。
- Cohen's kappa 使用标准公式；当期望一致率为 1 导致分母为 0 时，记 `not_applicable` 并说明。
- 风险类型一致率只在两人均判 `yes` 的样本上计算；若样本数为 0，记 `not_applicable`。
- 争议必须逐条写入 `disagreement_report.csv`，不得只给汇总数。

## 8. 仲裁规则

1. **状态争议**：
   - 图内直接证据成立 → `yes`；
   - 只有来源说明或不可见背景才能成立 → `partial`；
   - 图内明确不见目标风险 → `no`。
2. **类型争议**：选择图内证据最直接的主要风险；仍无法区分则 `partial` 或裁定 `unresolved`。
3. **来源与视觉冲突**：保留 `source_claim` 原文，在 `adjudicator_finding` 说明冲突；不得为了贴合来源而抬高视觉状态。
4. **无法裁决**：`adjudication_status=unresolved`，`freeze_eligible=false`，不进入冻结集。
5. **授权不明**：即使视觉判 `yes`，也必须 `freeze_eligible=false`，原因写 `authorization_not_cleared`。

## 9. 冻结门控

样本进入 `frozen_labels.csv` 必须同时满足：

- 两人标注齐全，sample_id 集合与候选 manifest 一致；
- 文件存在且 SHA256 与 manifest 一致；
- 不是候选集内部重复，也不是与 `blind_v1/real_ehs_curated/real_ehs_upc_2025` 的精确或近重复；
- `authorization_status` 已明确放行；
- 最终 `visual_status=yes`；
- 最终 `risk_type` 属于允许枚举；
- `adjudication_status` 为 `agreed` 或 `adjudicated`，不是 `unresolved`。

近重复规则：SHA256 相同直接排除；64-bit dHash 汉明距离 ≤2 视为近重复，除非仲裁者记录明确的不同图像证据。T18 已做历史集去重，T19 在冻结前复核。

## 10. 冻结产物与不可变性

`freeze_manifest.json` 至少记录：

```json
{
  "protocol_version": "v1.0",
  "dataset": "real_ehs_blind_v2",
  "frozen_at": "ISO-8601 with timezone",
  "source_manifest": "reports/real_ehs_blind_v2_candidates/manifest.json",
  "source_manifest_sha256": "...",
  "first_pass_sha256": "...",
  "second_pass_sha256": "...",
  "second_pass_locked_at": "...",
  "first_pass_unblinded_at": "...",
  "frozen_labels_sha256": "...",
  "counts": {
    "candidates": 0,
    "dual_annotated": 0,
    "disagreements": 0,
    "unresolved": 0,
    "frozen_positive": 0,
    "excluded_partial": 0,
    "excluded_no": 0,
    "excluded_authorization": 0,
    "excluded_duplicate": 0,
    "excluded_data_integrity": 0
  },
  "model_run_count": 0,
  "notes": "T19 only annotates/adjudicates/freezes; lead consumes the frozen set once."
}
```

冻结后不得覆盖 `frozen_labels.csv` 或 `freeze_manifest.json`。如需修订，必须创建新版本目录并在新版本中重新冻结，旧版本保留原哈希。

## 11. 与 normal 盲测集的接口

`real-normal-scout` 的 normal 候选保持独立，不并入本协议的风险正例标签。若 lead 需要第二复核，normal 只按“图内无可见风险”口径单独记录，不与 EHS 风险标签混合统计。


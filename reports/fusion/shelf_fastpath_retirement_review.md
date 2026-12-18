# shelf 快通道安全退役评审

- 日期：2026-12-18
- 评审基线：分支 `1218noon`，HEAD `fb94bc51248f2c31fdd868fc4f3649bde094b45c`（短哈希 `fb94bc5`）
- 输入：`reports/fusion/shelf_fastpath_decision.md`、`reports/fusion/ehs_023_storage_rule_proposal.md`
- 范围：只读退役评审；未修改 `src`，未调用模型，未重跑或调参 `blind_v1`，未重新生成 dev 报告。

## 1. 结论：现在不得退役，继续保留 shelf 召回保险

**当前裁决为 `HOLD / NO-GO`：不得删除 shelf 快通道，不得单独给它增加 `checked=true` 或 `ocr_complete=true` 硬门，也不得把其 confirmed 降为 warning/uncertain。**

原因不是 shelf 的证据机理已经正确，而是它当前仍兜底 `ehs_023_nefu_20250708_p04_016` 的唯一 confirmed `reagent_management`。既有直接禁用影子中，它防止了“证据尚未迁移就误删真实 EHS 召回”：140 clean 和 30 normal 虽然都不变，19 real EHS 中却有 1 个样本失去 confirmed。

storage 当前**只有提案，尚未形成结构化实现，也没有 additive shadow 或 atomic-cutover shadow 验收产物**。`ehs_023_storage_rule_proposal.md:5` 明确标记“仅提案，未实现、未验收”，`:64` 明确所需字段当前并未完整存在，`:169-170` 明确现有材料不足以完成最终影子。因此现在宣称可以退役没有证据基础。

安全退役的唯一时点是：**storage 证据路径已经实现，并先在 additive shadow 中可审计地召回 `ehs_023`，随后在同一次 atomic-cutover shadow 中以 storage 开启、shelf 关闭通过本报告全部 189 份 dev 门槛；冻结逐样本证据与回滚清单后，才允许正式原子 cutover。** 仅通过 additive shadow、仅保持 sample-level TP、或仅有规则文档，都不足以退役 shelf。

## 2. 已知基线与退役所防止的回归

`shelf_fastpath_decision.md:17-26` 的既有复算覆盖 189 份报告；本评审引用该结果，没有重跑：

| 既有报告组 | 报告数 | 直接禁用 shelf 后 changed | 已知后果 |
| --- | ---: | ---: | --- |
| `clean_synthetic_dev_eval_final/multi` | 140 | **0/140** | 无 confirmed 集合增减。 |
| `normal30_final2/multi` | 30 | **0/30** | 无 confirmed 集合增减。 |
| `real_ehs_clear_verified_final2/multi` | 19 | **1/19** | 仅 `ehs_023` 丢失 confirmed `reagent_management`。 |
| 合计 | 189 | **1/189** | 188 不变，0 gained，1 lost。 |

这说明 shelf 目前是一个**召回安全网**，不是可由 140+30 的零变化证明无用的死代码。直接删除后，real EHS 总 TP 从 19 降为 18、FN 从 0 升为 1；reagent TP 从 4 降为 3、FN 从 0 升为 1、recall 从 1.0 降为 0.75（`shelf_fastpath_decision.md:28-36`）。

同时也必须保留 caveat：当前 TP 的标签证据机理并不可靠。final2 由孤立 `label_precheck` 行的 `label_status=missing`、`label_check_complete=false`、`placement=shelf` 生成 `RR-REAGENT-LABEL-001`；focused gate 却给出 `has_label_issue=false`、`has_storage_issue=true`，各容器 `label_status=present`。人工标签证据是“化学品未分类存放”，不是“已证明标签物理缺失”（`shelf_fastpath_decision.md:50-68`）。所以目标是**迁移到正确机理后退役**，不是永久保留错误标签证据，也不是立即牺牲召回。

## 3. 正式 cutover 的强制验收矩阵

### 3.1 changed 的口径

必须同时保存并比较两类 diff，禁止只报汇总指标：

1. **输出 diff**：每帧/每样本 confirmed `(risk_type,status)` 集合；另查 rule_id、来源、位置和 evidence_chain。
2. **机理 diff**：confirmed finding 的来源及证据链变化。`ehs_023` 允许且必须发生唯一一项已批准的机理替换；这不等于允许其 confirmed 集合变化。

下表中的 `changed=0` 指 confirmed `(risk_type,status)` 输出集合；`ehs_023` 的 `mechanism_changed=1` 单独记录，不能被藏进“总 changed=0”而省略审计。

### 3.2 189 份 dev 必须逐项通过

| 验收组 | 正式 atomic-cutover shadow 必须达到 | FP/召回约束 | 当前状态 |
| --- | --- | --- | --- |
| **140 clean** | **140/140 confirmed changed=0**；无任何未批准增减。 | **新增 FP=0**；不能只断言“线上无 FP”，只对此既有 dev 集负责。 | 未执行 storage cutover，未通过。 |
| **30 normal** | **30/30 confirmed changed=0**；无任何未批准增减。 | **新增 FP=0**；新增 storage confirmed 也计入新增 FP/未批准 diff。 | 未执行 storage cutover，未通过。 |
| **19 real EHS** | **19/19 confirmed `(risk_type,status)` changed=0**；逐样本无正例丢失；证据链 diff 仅允许 `ehs_023` 一项已批准替换。 | 总 TP=19、FN=0；reagent support=4、TP=4、FN=0，`ehs_003/023/035/036` 全部保留；基线 FP=7 不增加。 | 直接 shelf-off 已证明 changed=1；storage 替代尚未验收。 |

因此，正式 cutover 的目标不是把当前直接禁用的 `real EHS changed=1` 当作可接受代价，而是通过 storage 同步承接，将其恢复为**输出 changed=0**。除 `ehs_023` 的机理替换外，本迁移不夹带其他 confirmed 改善或劣化；任何额外 diff 都需独立审阅。

任一 clean/normal 新 FP、任一 real EHS 正例丢失、任一 reagent TP 丢失，或 real EHS FP 超过 7，均为 **NO-GO**。不得用 micro 指标不变掩盖单一样本漏报，也不得通过样本 ID 白名单、逐样本硬编码或 `blind_v1` 调参获得通过。

## 4. `ehs_023` 必须保留，且只能由 storage 证据链接管

### 4.1 不可替代的通过条件

在 **shelf 已关闭的 atomic-cutover shadow** 中，`ehs_023` 必须同时满足：

- 仍有 confirmed `reagent_management`，sample-level 与 risk-type 召回均不下降。
- 支撑 finding 的 `rule_id` 必须为结构化 storage 规则，提案暂名 **`RR-REAGENT-STORAGE-001`**；不得仍由 `RR-REAGENT-LABEL-001` 或 shelf 快通道支撑。
- evidence_chain 必须指向可见未分类混放/存放不当，不能再以 `label_status=missing`、OCR 0 文本、`label_text=""`、`ghs_visible=false` 或孤立 `item_id="1"` 为 confirmed 依据。
- 若 cutover 后仍是标签 confirmed 支撑 TP，即使总指标不变，也判迁移失败；additive 阶段同时存在 label+storage confirmed 也只证明候选可召回，不证明旧路径可退役。

### 4.2 必须具备的结构化证据链

每条 confirmed storage finding 至少包含以下三层，缺一项即不得通过（提案 `:62-85`、`:142-161`）：

1. **源图与区域/对象**：可信 `source=storage_precheck`、`check_type=storage`、`source_image/frame_id`、稳定且唯一的 `observation_id`、实际 `zone.location` 与 `bbox_xyxy`；使用真实实例连接或组级 bbox，禁止伪造与 final2 六个 `inst_*` 的连接，confirmed 位置不得仍为 `unknown`。
2. **原始关系观察**：保存 `chemical_reagent_present`、`co_storage_observed`、`same_storage_zone`、`mixed_storage_observed`、`segregation_visible`、`disordered_accumulation_observed`、`bagged_containers_mixed`、`zone_visibility_sufficient` 及原始 evidence/uncertainty。必要字段未知时最多 uncertain/人审，不能把 unknown 当成 true 或 false。
3. **规则推导**：记录 `RR-REAGENT-STORAGE-001`、实际命中条件、排除条件、最终 status，以及聚合到样本结论的 observation IDs。

对 `ehs_023`，目标区域应分别保留下层中部与下层右侧：前者对应袋装试剂混放/堆积，后者对应密集混放；不能合并成无位置的一句话结论。规则必须满足可信专用来源、试剂存在、区域可见、共同存放、同一存放区、直接混放、无可见隔离，以及“堆积或袋装混放”至少一项的窄合取。它只声称可见混放/存放不当，不在身份未核验时声称配伍禁忌，也不把“溢出风险”改写为 spill 事实。

标签与存放必须分轴：`label_status=present` 不否决 storage，missing-only 不证明 storage，label+storage 双正例不得相互抑制。所有新增 confirmed storage 都要能回溯到结构化字段，0 条仅由自由文本、标签字段或示例 inventory 触发。

## 5. 从提案到安全退役的顺序与停止条件

1. **结构化实现与评审**：实现独立 storage schema/adapter、证据链、规则卡和正负例，默认 shadow；现有 shelf 输出保持不变。
2. **阶段 A：additive shadow**：只记录 storage would-be finding、字段完整率、证据链和 diff；发现误报/缺字段则回到设计，不进入 cutover。
3. **阶段 B：atomic-cutover shadow**：同一次比较中 storage-on、shelf-off，冻结输入报告哈希、sidecar 版本、规则版本、逐样本 before/after 输出与证据链 diff。
4. **全门通过**：第 3 节 140/30/19 矩阵、第 4 节 `ehs_023` 机理、证据完整性、标签独立性、冲突人审与可复现性必须全部通过；`ehs_003/036` 等 focused/CSV 分歧不得被自动覆盖。
5. **正式原子切换**：只有在上述产物冻结并获批后，才以单一、用途纯粹的 cutover 提交切换 storage-on/shelf-off。禁止先删 shelf、后补 storage。

任一阶段失败都保持 shelf 当前冻结边界，storage 留在 shadow/off；不得另加 `checked/ocr_complete` 硬门变相退役，也不得重跑或调参 `blind_v1`。

## 6. 只回滚 shelf/本次迁移提交的路径

### 6.1 提交边界（正式 cutover 前必须落实）

- storage 实现、additive 验收与最终 shelf 退役应有清晰提交边界；最终 cutover 提交必须是**单一用途的原子迁移提交**，不得混入无关规则或重构。
- cutover manifest 必须记录 pre-cutover 基线 SHA、cutover SHA、全部改动路径、配置开关、规则/sidecar 版本和验收产物哈希。没有这些信息，不允许正式切换。
- 当前 `98d0807` 只新增 `reports/fusion/shelf_fastpath_decision.md`，`fb94bc5` 只新增 `reports/fusion/ehs_023_storage_rule_proposal.md`；两者均为文档提交，**不是运行时代码回滚目标**，回滚它们不会恢复 shelf 行为。

### 6.2 回滚触发

出现以下任一情况立即停止 cutover，不继续调阈值：`ehs_023` 丢失 confirmed 或仍由错误标签证据支撑；任一其他 real EHS 正例丢失；clean/normal 出现未批准 confirmed 增减或新增 FP；real EHS FP 增加；storage 缺必要证据引用、出现样本 ID 特判，或把 unknown 当确定布尔值。

### 6.3 回滚操作

1. 记录失败输入、sidecar、规则版本和逐项 diff，不删除失败证据。
2. 对 manifest 中的 **atomic-cutover SHA** 执行 `git revert --no-commit <atomic-cutover-sha>`；检查暂存 diff 只覆盖 manifest 声明的迁移文件，再提交 revert。不得 `reset --hard`，不得连带回滚无关规则或他人工作区改动。
3. 回滚后的代码/配置必须同时达到：恢复 `src/risk_rules.py` 既有 shelf 条件与 confirmed 输出；新 storage 规则退回 shadow/off；相关测试只恢复本迁移涉及部分。已知回归测试为 `tests/test_risk_rules.py` 中 `test_orphan_label_row_incomplete_visible_shelf_confirms`，并保留 attached-item shelf 正负例。storage schema/adapter 的实际新增路径以未来 cutover manifest 为准，当前提案阶段不得虚构文件名。
4. 若未来仓库把 storage-on 与 shelf-off 拆成多个提交，应按 manifest 逆序回滚**该次 cutover 的全部对应提交**，使最终状态仍是 storage shadow/off + shelf 恢复；不能只撤销文档或只关闭 storage 而让 shelf 继续缺席。
5. 回滚后在相同 189 份既有 dev 报告上复算：相对 pre-cutover 基线 **clean 140/140 changed=0、normal 30/30 changed=0、real EHS 19/19 changed=0，总 changed=0**；恢复 real EHS TP=19/FN=0、reagent TP=4/FN=0，`ehs_023` confirmed 必须回来。全程不使用 `blind_v1` 调参。

若 storage 已能召回但 shelf 退役造成其他损失，可以暂时保留 shelf；状态只能记为“storage 候选有效、迁移未完成”，不能为了表面进度强行退役。

## 7. 后续可接活清单

### 当前可接（均不得使用 `blind_v1` 调参）

1. **storage schema/规则卡评审（只读）**：补齐整齐同柜、袋装混放、遮挡未知、present+storage、missing-only、label+storage 双正等人工正负例；明确不做未经身份核验的配伍判断。
2. **dev 结构化 sidecar/adapter 设计**：定义稳定 observation ID、源图/区域/bbox 与关系字段，缺失保持 unknown；禁止自由文本硬编码、`ehs_023` 样本特判和伪实例连接。
3. **storage 单元测试设计**：覆盖非试剂杂物、整齐分隔、部分遮挡、任一有效区域为真、孤立记录拒绝、示例 inventory 不连接，以及标签/存放四组合。
4. **focused/人工标签分歧人审**：优先 `ehs_003`、`ehs_036`，记录 `ehs_035` 双正例的证据分轴；不得以 probe 输出覆盖人工标签。

### 有依赖，前序完成后才可接

5. **189 份 dev additive shadow 实现**：依赖 schema/adapter 与规则评审；输出字段完整率、逐样本/逐规则/逐证据链 diff 和 140/30/19 分组表，shelf 保持开启。
6. **atomic-cutover shadow 与退役复评**：依赖 additive 验收；同一次比较 storage-on/shelf-off，必须满足本报告全部门槛。
7. **正式 shelf 退役 cutover**：仅依赖项 6 全部通过、产物冻结且回滚 manifest 完整后开放；当前不可接、不可宣称完成。

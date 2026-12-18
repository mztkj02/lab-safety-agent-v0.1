# ehs_023 分类存放/混放证据路径迁移提案

- 日期：2026-12-18
- 基线：分支 `1218noon`，HEAD `98d0807`
- 状态：**仅提案，未实现、未验收**
- 范围：只读分析既有报告并书写本文；未修改 `src`，未调用模型，未重跑或调参 `blind_v1`

## 1. 提案结论

新增一条独立的、可审计的 `storage_precheck -> storage 规则 -> reagent_management/confirmed` 证据路径。该路径确认的是图像中可见的**未分类混放/存放不当**，不从标签缺失、OCR 为空、同柜或试剂数量多推导混放，也不把“多种化学品在一起”直接等同于“配伍禁忌”。

迁移必须分两步：

1. 新 storage 路径只做 additive shadow，现有 shelf 快通道保持不变。
2. 只有在 dev 影子中证明 `ehs_023` 能由 storage 证据稳定保持 confirmed，且其他样本无未批准变化后，才在同一个 cutover 影子中关闭 shelf 快通道并验收。生产切换也应是原子的，不能先删旧路径再补新路径。

最终通过标准不能只看“样本仍是 TP”，还必须满足：**支撑该 TP 的 confirmed finding 已从 `RR-REAGENT-LABEL-001` 换成有结构化混放事实的新 storage 规则。**

## 2. 已有事实与边界

### 2.1 三份指定材料能够证明什么

| 证据 | 已存在事实 | 不能据此声称什么 |
| --- | --- | --- |
| `real_ehs_clear_verified_labels.csv:11` | `ehs_023` 的人工表标签为 `reagent_management/medium`，证据文字是“化学品未分类存放”，位置“实验室”。 | 不能据此证明任何容器缺标签。 |
| final2 报告 `:31-253` | 六个通用视觉物品均写有“瓶子有标签但内容不清晰”，来源为 `vlm_unconfirmed`，置信度 0。 | 不能把这些低置信通用物品直接当作 storage confirmed 的充分证据。 |
| final2 报告 `:400-415` | 孤立预检 `item_id="1"` 为 `source=label_precheck`、`check_type=label`、`label_status=missing`、`label_check_complete=false`、`label_region_visible=true`、`ghs_visible=false`、`placement=shelf`、`confidence=1.0`。 | 不能把该孤立行当成已挂接到六个 `inst_*` 的真实容器。 |
| final2 报告 `:424-520` | shelf 快通道据此生成 confirmed `RR-REAGENT-LABEL-001`，证据文字为“标签缺失/脱落”，位置为 `unknown`。 | sample-level TP 不等于标签机理正确。 |
| focused gate `:324-367` | `ehs_023` 为 `has_label_issue=false`、`has_storage_issue=true`；各组 `label_status=present`。下层中部与下层右侧两组为 `storage_issue=true`，其余四组为 false。 | 当前 focused JSON 没有稳定实例 ID、bbox、结构化同区/隔离/堆积字段，不能原样充当确定性规则的完整事实输入。 |
| focused gate `:354-366` | 可见文字证据具体指向下层中部“透明袋内白色瓶及周围试剂瓶与塑料袋、其他容器混放，袋装试剂堆积”，以及下层右侧“红盖瓶、白盖瓶及黑色容器密集堆放，部分被塑料袋遮挡”。 | “溢出风险”不是“已观察到液体溢出”；不能改写成 spill 事实。 |
| final2 报告 `:5970` | OCR 读取 0 个文本块、确认 0 个试剂标签。 | OCR 空结果不等于标签物理缺失，也不等于发生混放。 |

### 2.2 focused gate 不是新 ground truth

指定 CSV 与 focused gate 在其他样本上存在口径分歧：

- `ehs_003`：CSV `:2` 写“化学品混放/未按配伍禁忌分类存储”；focused gate `:57-114` 却给 `has_label_issue=true`、`has_storage_issue=false`。
- `ehs_036`：CSV `:14` 写“化学品混放、标签脱落”；focused gate `:462-500` 给 `has_label_issue=true`、`has_storage_issue=false`。

因此 focused gate 只能作为补充视觉证据和候选定位来源，不能反向覆盖人工标签，也不能用其 `has_storage_issue=false` 自动否决整幅图。分歧必须进入人审清单。

### 2.3 明确排除伪证据

final2 报告 `:297-396` 的 inventory 条目带有 `annotated_by="示例数据"`；可见物品的 `inventory_id` 又为空。报告尾部 `:5989-6007` 的乙醇/丙酮同柜 incompatibility 因而不能作为 `ehs_023` 图像中具体容器混放的证据。除非后续建立可信的可见实例—inventory 连接，否则本提案禁止使用该推导。

## 3. 目标与非目标

### 目标

- 用独立的结构化 storage 观察承接 `ehs_023` 的真实 EHS 类别召回。
- 标签与存放可独立为真；`label_status=present` 不得否决 storage。
- 每条 confirmed storage finding 都能回溯到源图、存放区域、观察 ID 和原始布尔/三态字段。
- 退役 shelf 快通道前，以同一 dev 集证明 sample-level 与 risk-type 召回不下降。

### 非目标

- 不在本次修改源码、阈值、规则卡或默认配置。
- 不从自由文本自动编造布尔字段，不用字符串包含“混放”就直接 confirmed。
- 不在未识别化学品身份时判断酸碱、氧化还原等配伍禁忌。
- 不用 `blind_v1` 选择字段、阈值或规则；不借本任务处理其他风险类型。

## 4. 需要的结构化字段

建议在独立 `storage_checks`/`storage_observations` 中表达，避免继续把存放结论塞进 `check_type=label` 的 `reagent_checks`。以下均为**提案字段，当前报告并未完整存在**。

| 字段 | 类型/取值 | 作用与约束 |
| --- | --- | --- |
| `observation_id` | 非空字符串 | 同一 `source_image` 内稳定且唯一；由存储专用观察生成，不能复用孤立的 `item_id="1"`。 |
| `source` | 如 `storage_precheck` | 必须是专用、可信来源；通用 VLM 结论只能给 uncertain 候选。 |
| `check_type` | 固定 `storage` | 与标签检查显式分轴。 |
| `source_image` / `frame_id` | 字符串 | 绑定原始证据帧。 |
| `zone` | `{location, bbox_xyxy}` | 记录“下层中部/右侧”等实际存放区域；至少有可定位区域，禁止 confirmed 仍为 `location=unknown`。 |
| `subject_instance_ids` | 字符串数组 | 连接同一专用观察内的容器实例。若当前只能做组级观察，必须保留组级 bbox，不得伪造与 final2 六个 `inst_*` 的连接。 |
| `chemical_reagent_present` | bool/unknown | 确认该存放区域存在化学试剂容器；非试剂杂物区不能触发。 |
| `co_storage_observed` | bool/unknown | 可见两个及以上容器/容器组共同存放；是关系观察，不由全图瓶数推定。 |
| `same_storage_zone` | bool/unknown | 关系对象位于同一层、托盘或明确柜格；仅“同一张图”不算。 |
| `mixed_storage_observed` | bool/unknown | 直接观察到试剂与其他容器/物品未按类别分开混放；是对可见关系的专门判断。 |
| `segregation_visible` | true/false/unknown | 是否可见柜格、托盘或其他物理分隔；unknown 不能当 false。 |
| `disordered_accumulation_observed` | bool/unknown | 直接观察密集堆放、堆积，而非仅“瓶子数量多”。 |
| `bagged_containers_mixed` | bool/unknown | 直接观察袋装容器/试剂与其他容器混放；塑料袋单独出现不够。 |
| `zone_visibility_sufficient` | bool/unknown | 只要求支撑该区域的可见证据充分，不伪装成已检查整个柜体所有面。 |
| `label_status` | present/missing/detached/illegible/unknown | 每容器独立保留，仅供并行标签规则，不参与 storage 触发。 |
| `evidence` / `uncertainty` | 字符串 | 原文说明与限制；只能辅助解释结构化字段，不能替代字段。 |
| `confidence` | 数值 | 用于审计与既有来源门控；本提案不新增未经验证的数值阈值。 |
| `identity_verified` / `hazard_class` / `inventory_id` | 可选 | 仅在未来配伍禁忌路径使用；未验证身份不得进入该路径。 |

原始 `storage_issue=true` 可保留为 `candidate_conclusion`，但它本身只是专用模型的结论，不得单独生成 confirmed。样本级 `has_storage_issue` 应由观察结果派生：任一有效存放观察为真即可为真，不能采用“多数容器投票”或要求所有容器一致。

## 5. 触发逻辑与标签区分

### 5.1 首版仅做窄的“可见未分类混放”规则

建议新规则暂名 `RR-REAGENT-STORAGE-001`（**提案名，未实现**），必须同时满足：

```text
source 为可信 storage 专用来源
AND chemical_reagent_present == true
AND zone_visibility_sufficient == true
AND co_storage_observed == true
AND same_storage_zone == true
AND mixed_storage_observed == true
AND segregation_visible == false
AND (disordered_accumulation_observed == true
     OR bagged_containers_mixed == true)
```

输出 `risk_type=reagent_management`，区域来自下层中部/右侧等实际 `zone`，证据链引用一个或多个 `observation_id`。这条路径只声称“可见未分类混放/存放不当”，不声称“已确认化学品配伍禁忌”。若只得到 `storage_issue=true` 或自由文本，而必要字段为 unknown，则最多给 uncertain/人审，不能 confirmed。

选择“混放 + 无可见隔离 + 堆积或袋装混放”的窄合取，是为了承接 `ehs_023` 已有的直接观察，同时避免把整齐同柜的多种试剂全部报成风险。其他分类存放形态应另行评审，不在本迁移中扩域。

### 5.2 标签与存放的四种组合

| 标签证据 | 存放证据 | 应有输出 |
| --- | --- | --- |
| 无 | 无 | 不产生对应 reagent finding。 |
| 有 | 无 | 只走标签规则。 |
| 无 | 有 | 只走 storage 规则；这是 `ehs_023` 的目标路径。 |
| 有 | 有 | 两类证据分别保留；样本评估可去重 risk_type，但不能互相覆盖证据链。 |

关键不变量：

- `label_status=present` 不否决 storage；`label_status=missing` 也不证明 storage。
- `label_text=""`、OCR 0 文本、`ghs_visible=false` 都不是混放事实。
- 同一图中部分容器 `storage_issue=false` 不否决另一部分容器的有效 true 观察。
- focused gate 与人工标签冲突时保留冲突并人审，不能自动改写标签或静默丢弃人工正例。

## 6. 排除条件

以下情况不得生成 confirmed storage：

1. **无明确试剂**：只有纸盒、电子设备、水杯、空玻璃器皿或普通塑料袋。focused gate 对 `ehs_006/010/012` 的空容器列表及 `ehs_025` 的非试剂区域说明了这一边界。
2. **整齐、分隔明确的存放**：即使同柜有多个试剂瓶，也不能仅凭同柜或同托盘判混放。`ehs_024` 的整齐带标签试剂瓶是反例参考。
3. **只有标签问题**：标签缺失、脱落、模糊、被遮挡、文字不可读或 unknown，不能自动升级成未分类存放。
4. **只有数量或密度印象**：瓶子多、同层、同柜、集中在托盘内，若无直接混放与无隔离观察，不够 confirmed。
5. **只有普通杂物或塑料袋**：必须证明其与明确试剂在同一存放区域内混放，不能看到塑料袋就触发。
6. **遮挡导致未知**：遮挡本身既不是标签缺失，也不是混放；必要关系不可见时为 uncertain/no finding，而非 confirmed。
7. **身份未经核验**：不得从瓶型、颜色或示例 inventory 猜测化学品身份及配伍禁忌。
8. **孤立或错挂记录**：无源图、无区域、无有效观察 ID 的记录不得支撑 confirmed；禁止复用本例的孤立 `item_id="1"`。
9. **通用来源直接升格**：`vlm_unconfirmed` 或自由文本只能形成候选，不能绕过专用 storage 来源。
10. **把风险当事实**：“有溢出风险”不得改写为已观察到泄漏或溢出，也不得转投 `spill_or_obstruction`。

## 7. 证据链格式

每条 storage finding 至少包含三层：

1. **存放区域/对象**：`source_image`、`zone`、`observation_id`，以及可用的真实实例连接或组级 bbox。
2. **原始关系观察**：逐项保存 `chemical_reagent_present`、`co_storage_observed`、`same_storage_zone`、`mixed_storage_observed`、`segregation_visible`、堆积/袋装字段和可见性；附原始 evidence 文本。
3. **规则推导**：记录新 `rule_id`、实际命中条件、被排除条件、最终 status，以及由哪些 observation IDs 聚合为样本级结论。

对 `ehs_023` 的目标证据链应指向下层中部与下层右侧两个候选区域；其中下层中部的袋装混放/堆积与下层右侧的密集混放分别保留，不合并成一句无位置结论。当前 focused JSON 尚无所需结构化字段，因此这里是**目标形态，不是已通过的模拟输出**。

迁移后的审计记录建议额外保存：

```text
before: RR-REAGENT-LABEL-001 / confirmed / source=label_precheck
after:  RR-REAGENT-STORAGE-001 / confirmed / source=storage_precheck
sample_level_effect: reagent_management confirmed retained
mechanism_effect: missing-label -> visible mixed storage
```

若 cutover 后仍由标签 confirmed 支撑 `ehs_023` 的 TP，即使总指标不变，也判迁移失败。

## 8. dev 影子验收方案

### 8.1 数据与执行纪律

采用既有 shelf 裁决的同一组 **189 份 dev 报告**：140 clean synthetic、30 normal、19 real EHS。既有 `shelf_fastpath_shadow.json` 显示当前直接禁用 shelf 的唯一变化是 `ehs_023` 丢失 confirmed；final2 `comparison.json` 基线为总 TP=19/FP=7/FN=0，reagent support=4/TP=4/FP=0/FN=0。

当前三份指定材料**不足以直接完成最终影子**：focused gate 没有第 4 节的结构字段。后续实现获批后，需先在 dev 生成可审阅的结构化 sidecar 或专用输出；字段缺失必须保留 unknown，不能从本文或自由文本硬编码 `ehs_023=true`。本提案不执行该步骤。

### 8.2 两阶段影子

**阶段 A：additive shadow（shelf 保持开启）**

- 只记录新 storage 规则的 would-be finding、字段完整率、证据链和样本 diff。
- 用来发现误报与缺字段，不据此宣布迁移成功。
- 若 `ehs_023` 同时出现标签和 storage confirmed，只表示候选可召回，不表示旧机理已退役。

**阶段 B：atomic cutover shadow（storage 开启 + shelf 关闭）**

- 在同一次离线比较中启用 storage 并禁用 shelf，模拟真实切换。
- 比较每帧/每样本 `(risk_type, status)`、rule_id、来源、位置与 evidence_chain，而不只比较汇总指标。
- 不通过增加逐样本白名单、硬编码样本 ID 或调 blind 数据获得通过。

### 8.3 必须全部满足的门槛

| 验收项 | 通过条件 |
| --- | --- |
| `ehs_023` 召回 | cutover 后仍有 confirmed `reagent_management`，且支撑 finding 来自新 storage 规则。 |
| `ehs_023` 机理 | evidence_chain 指向下层中部/右侧 storage 观察；不再由 `label_status=missing` 或 shelf 快通道支撑 confirmed。 |
| real EHS 总召回 | 19 个风险样本保持 TP=19、FN=0；不得只保持 micro 指标而丢失其他单一样本。 |
| reagent 类指标 | support=4、TP=4、FN=0；`ehs_003/023/035/036` 均逐样本保留。 |
| real EHS 误报 | 基线 FP=7 不增加；本迁移默认要求除 `ehs_023` 的机理替换外无其他 confirmed diff，任何额外改善也须独立审阅，不能混入本迁移。 |
| clean dev | 140/140 无非预期 confirmed 集合增减；目标 changed=0。 |
| normal dev | 30/30 无非预期 confirmed 集合增减；目标 changed=0。 |
| 证据完整性 | 所有新增 confirmed storage 均有所需字段、有效源图/区域/观察 ID；0 条仅由自由文本或标签字段触发。 |
| 标签独立性 | present+storage 可命中；missing-only 不命中 storage；label+storage 的双正例不被互相抑制。 |
| 冲突处理 | focused 与 CSV 的 `ehs_003/036` 等分歧进入人审清单，未被自动覆盖。 |
| 可复现性 | 保存输入报告哈希、结构化 sidecar 版本、逐样本 before/after diff 和规则版本；不得使用 blind_v1 调参。 |

任一项失败都保持当前 shelf 行为，storage 继续 shadow/off，不进入生产 cutover。

## 9. 上线与回滚方案

### 上线顺序

1. 评审字段定义、正负例和规则卡，确认“可见混放”与“配伍禁忌”不混用。
2. 实现独立 storage schema/adapter 和证据链，默认 shadow，不改旧路径输出。
3. 完成阶段 A，修正字段缺失或误报；所有调整只看 dev。
4. 完成阶段 B 并冻结验收产物后，才以单一变更原子切换 storage-on/shelf-off。
5. 若只通过阶段 A 而阶段 B 失败，不得宣称已完成机理迁移。

### 回滚触发

- `ehs_023` 失去 confirmed `reagent_management`，或 confirmed 仍由错误标签证据支撑。
- 任一其他 real EHS 正例丢失，尤其 reagent TP 从 4 降为 3。
- clean/normal 出现任何未批准 confirmed 增减，或 real EHS FP 增加。
- storage finding 缺少必要证据引用、出现样本 ID 特判，或将 unknown 当 true/false 使用。

### 回滚动作与验收

1. 立即停止 cutover，不继续调阈值；仅回滚本次 storage/shelf 迁移变更，恢复既有 shelf 条件，并将新 storage 规则退回 shadow/off。不要连带回滚无关规则。
2. 保留失败输入、sidecar、规则版本和逐项 diff，定位是字段生成、实例连接、规则还是仲裁问题。
3. 在相同 189 份 dev 上复算，恢复到当前基线：相对基线 changed=0，real EHS 总 TP=19/FN=0，reagent TP=4/FN=0。
4. 若新 storage 能召回但 shelf 退役造成其他损失，可暂时保留 shelf，但状态只能记为“storage 候选有效、迁移未完成”，不能为了表面进度强行退役。
5. 全程不重跑或调参 `blind_v1`；blind 仍遵守既有冻结与授权协议。

## 10. 后续可接活清单

1. **storage schema/规则卡评审（只读）**：评审第 4–6 节，补齐整齐同柜、袋装混放、遮挡未知、双正等人工正负例；明确不做未经身份核验的配伍判断。
2. **dev 结构化 sidecar/adapter 设计**：为 focused 观察增加稳定 observation ID、区域与关系字段；缺失保持 unknown，禁止文本硬编码和 `ehs_023` 样本特判。
3. **189 份 dev 两阶段影子实现**：输出 additive 与 atomic-cutover 两套逐样本、逐规则、逐证据链 diff，以及 140/30/19 分组验收表；不使用 blind_v1。
4. **storage 规则单元测试设计**：覆盖 present+storage、missing-only、label+storage、非试剂杂物、整齐分隔、部分遮挡、任一区域为真、孤立记录拒绝和示例 inventory 不连接。
5. **focused/人工标签分歧人审**：优先复核 `ehs_003`、`ehs_036`，并记录 `ehs_035` 双正例的证据分轴；不得以 probe 输出覆盖原标签。
6. **shelf 退役复评（有依赖）**：仅在阶段 B 全部门槛通过后接活；若未通过，保持现有 shelf 冻结边界，不单独删除或加 `checked/ocr_complete` 硬门。

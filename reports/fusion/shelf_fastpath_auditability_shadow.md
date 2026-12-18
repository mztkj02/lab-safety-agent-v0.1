# shelf 快通道可审计性设计与既有 dev 影子

- 日期：2026-12-18
- 基线：分支 `1218noon`，HEAD `fb94bc5`
- 输入：`reports/fusion/shelf_fastpath_decision.md`、`reports/fusion/shelf_fastpath_shadow.json`、既有 189 份 dev 报告及当前确定性规则输出
- 范围：只读源码/既有报告 + 内存中的审计字段影子；未改 `src` 或测试，未调用模型，未重跑、读取调参或使用 `blind_v1`

## 结论

保留 `placement=="shelf"` 快通道及其 `confirmed` 结论，但把例外从隐含控制流变成显式、可筛选、可进入人审队列的输出契约：

1. 仅在本次实际命中“可见 shelf 区域 + 标签检查不完整”例外时，输出 `fastpath="shelf_visible_region"`、`label_check_complete=false`。
2. 同一 finding 的 `status` 仍为 `confirmed`，`severity`、`confidence`、原证据文本、位置、建议及规则 ID 均不变；不得把审计标记解释为 warning/uncertain。
3. `needs_human_review` 对该 confirmed 从 `false` 置为 `true`，并给出独立人审原因和提示。人审标记是复核队列语义，不是新的确认门，不阻塞或降级当前结论。
4. 在 `evidence_chain` 追加一条 `source="deterministic_rules"` 的快通道审计事实，记录精确触发域、attached/orphan 挂接方式和 `decision_effect="audit_only"`。不改写原始 `label_precheck` 证据。
5. 不新增 `checked=true` 或 `ocr_complete=true` 硬门，不扩展到 `illegible` 或其他 placement，不降低 0.9 阈值；`ocr_complete` 继续原样记录，但不参与该审计标记或快通道的确认条件。

## 字段契约

### 顶层 finding 字段

下列字段只在目标例外命中时出现；非命中项保持原输出，不补 `fastpath=null` 等空壳字段。

| 字段 | 目标值 | 语义与边界 |
| --- | --- | --- |
| `fastpath` | `"shelf_visible_region"` | 表示使用既有 shelf 可见区域例外，不表示完成全表面检查 |
| `label_check_complete` | `false` | 使用与现有证据链一致的规范化 `checked=false`：`label_check_complete` 与 `all_sides_checked` 均非 `true`；输出必须显式为 JSON boolean `false` |
| `needs_human_review` | `true` | 让 confirmed 也进入复核视野；不得据此自动改状态或过滤告警 |
| `human_review_reason` | `"shelf_fastpath_incomplete_label_check"` | 稳定、可聚合的人审原因码 |
| `human_review_prompt` | 见下文 | 明确复核可见标签/GHS、容器挂接及 label/storage 机理，不暗示已经完成完整检查 |
| `evidence_caveat` | `"visible_region_only_not_full_label_or_storage_mechanism_proof"` | 防止把可见区域结论包装成完整标签检查或分类存放机理证明 |

建议人审提示固定为：

> 该 confirmed 使用 shelf 可见区域例外，标签检查不完整。请核对可见标签/GHS 证据、预检行与容器的 attached/orphan 挂接，并检查真实机理是否为分类存放/混放；此人审标记不改变本次 confirmed。

`human_review_prompt` 是人审上下文，不写入 `uncertainty`，避免把审计说明误当成结论不确定或改变既有告警文本。

### 证据链追加项

```json
{
  "fact": "shelf 快通道审计",
  "source": "deterministic_rules",
  "value": {
    "fastpath": "shelf_visible_region",
    "label_check_complete": false,
    "placement": "shelf",
    "label_region_visible": true,
    "ghs_visible": false,
    "label_confidence": 1.0,
    "linkage": "attached_item | orphan_adopted",
    "precheck_item_id": "<原预检 item_id>",
    "linked_item_id": "<原始 attached item id；orphan 为 null>",
    "review_required": true,
    "decision_effect": "audit_only"
  }
}
```

- `label_confidence` 取当前标签预检置信度，示例中的 1.0 不是新阈值。
- `linkage="attached_item"` 表示预检行挂到原始 item；`orphan_adopted` 表示由孤立预检行升格为伪容器。后者的 `linked_item_id=null` 指没有原始 attached item，不是否认伪容器自身的 `instance_id`。
- 审计项应在规则选择该分支时生成，不能靠事后看到 `confirmed` 就反推所有 shelf 结论都走了不完整检查例外。
- 字段和追加证据链还须穿过 `config.rule_findings`、`arbitration.input` 与最终 `findings`；只标记中间规则结果、最终输出却丢失，仍属“隐身”。仲裁不得因 `needs_human_review=true` 改写 `status="confirmed"`。

## 精确触发域与禁止事项

审计标记只覆盖当前代码会选择 shelf 分支、且规范化 `checked=false` 的 `RR-REAGENT-LABEL-001` confirmed：

- 标签状态为既有 `missing/detached` 域，且无可读标签文本或 GHS/状态冲突；
- 可信专用标签预检来源及既有基础门控均通过；
- `label_region_visible=true`、`ghs_visible=false`；
- `label_check_confidence>=0.9`；
- `placement=="shelf"` 精确相等；
- `label_check_complete` 与 `all_sides_checked` 均非 `true`。

边界控制：

- 原始 `label_check_complete=false` 但 `all_sides_checked=true` 时，规范化检查已经完整，不添加本例外标记或新的 review flag。
- `ocr_complete` 为 `null`、`false` 或 `true` 均不得单独改变本例外 confirmed；它既不是新硬门，也不是取消人审的理由。
- `reagent_rechecked=true` 不替代 `checked`，也不是本审计标记的额外必要条件。
- `cabinet`、`reagent_shelf`、`reagent_cabinet`、中文试剂柜/架等即使能被 orphan adoption 接收，也不能借本任务扩进 shelf 快通道。
- 非目标 finding 不得新增 fastpath 审计项；已经是 uncertain/rejected 的项不得借审计标记升级。

## 既有 189 份 dev 影子

### 方法与 changed 口径

对三个既有报告目录逐份读取 `config.risk_facts`，调用当前 `evaluate_risk`，再仅在内存中给上述精确命中项添加审计字段和证据链。没有重写报告文件。

为避免“全部 changed=0”再次掩盖有意的审计变化，本次同时报告两种口径：

- **`decision_changed`**：报告内任一 finding 的 `(risk_type, rule_id, matched_rule_ids, status, severity, confidence, evidence, location, uncertainty, recommendation, source_image, instance_id)` 投影发生变化。该口径衡量风险判定回归。
- **`audit_changed`**：报告内出现本次预期的 fastpath 顶层字段、review flag 或追加审计证据链。该口径衡量可见性是否真正落地。
- `review_flag_false_to_true` 单列，不混入 `decision_changed`；除此之外不允许出现其他非审计字段 diff。

### 复算结果

| 既有报告组 | 报告数 | `decision_changed` | `audit_changed` | confirmed review flag `false→true` | 结果 |
| --- | ---: | ---: | ---: | ---: | --- |
| `clean_synthetic_dev_eval_final/multi` | 140 | **0** | **0** | 0 | 无目标命中；判定与审计载荷均不变 |
| `normal30_final2/multi` | 30 | **0** | **0** | 0 | 无目标命中；判定与审计载荷均不变 |
| `real_ehs_clear_verified_final2/multi` | 19 | **0** | **1** | **1** | 仅 `ehs_023_nefu_20250708_p04_016` 增加审计并进入人审 |
| **合计** | **189** | **0** | **1** | **1** | 188 份完全无目标 diff；1 份仅有批准的审计 diff |

作为交叉不变量，当前规则输出的 confirmed finding 数在装饰前后分别为：clean **35→35**、normal **6→6**、real EHS **14→14**。这些是当前规则 finding 计数，不与 sample-level TP 混用。

因此，相对当前基线，real EHS final2 的 sample-level 指标保持 **TP=19/FN=0**，`reagent_management` 保持 **TP=4/FN=0/recall=1.0**，没有新增 FP 或 FN。这是由 `decision_changed=0` 得出的既有 dev 推导，不是新增盲测结果。

与 `shelf_fastpath_shadow.json` 的“禁用 shelf 后 189 中 changed=1、ehs_023 丢失 confirmed”不同，本影子不删除分支：**召回不变，审计可见性增加 1 份。** 若实现后声称 189 份完整 JSON `changed=0`，反而说明审计标记没有落地。

## `ehs_023` 证据链应如何标记

既有 final2 报告中，六个原始 `inst_*` 物品均未与预检 `item_id="1"` 挂接；孤立预检被升格为伪容器，输出 `instance_id="1"`。原 confirmed 的两段证据链应原样保留，并追加第三段，而不是把 `label_check_complete=false` 藏回控制流：

```json
{
  "rule_id": "RR-REAGENT-LABEL-001",
  "status": "confirmed",
  "severity": "medium",
  "confidence": 1.0,
  "instance_id": "1",
  "fastpath": "shelf_visible_region",
  "label_check_complete": false,
  "needs_human_review": true,
  "human_review_reason": "shelf_fastpath_incomplete_label_check",
  "evidence_caveat": "visible_region_only_not_full_label_or_storage_mechanism_proof",
  "evidence_chain": [
    {
      "fact": "容器",
      "source": "label_precheck",
      "value": {"name": "容器 1", "location": null}
    },
    {
      "fact": "逐容器标签预检查",
      "source": "label_precheck",
      "value": {
        "label_status": "missing",
        "label_check_complete": false,
        "label_region_visible": true,
        "label_text": "",
        "ghs_visible": false,
        "ocr_complete": null,
        "confidence": 1.0
      }
    },
    {
      "fact": "shelf 快通道审计",
      "source": "deterministic_rules",
      "value": {
        "fastpath": "shelf_visible_region",
        "label_check_complete": false,
        "placement": "shelf",
        "label_region_visible": true,
        "ghs_visible": false,
        "label_confidence": 1.0,
        "linkage": "orphan_adopted",
        "precheck_item_id": "1",
        "linked_item_id": null,
        "review_required": true,
        "decision_effect": "audit_only"
      }
    }
  ]
}
```

审计解释必须保留以下 caveat：

- `ehs_023` 在当前 sample-level / risk-type 标注下仍是 `reagent_management` TP，本任务保留其召回，不重新裁决标签真伪。
- final2 的六个物品描述为“瓶子有标签但内容不清晰”；`focused_gate_probe/real_ehs_reagent_results.json` 对该样本给出 `has_label_issue=false`、`has_storage_issue=true`，各容器 `label_status=present`。这些是人审和后续 storage 纠偏的上下文，**不得在本任务中被回写成新的确定性标签事实，也不得用于自动取消当前 confirmed**。
- 因而新 chain 明确表达的是“orphan 预检经 shelf 可见区域例外产生 confirmed，证据仅限可见区域且需复核”，不是“图像已经证明完整无标签”，也不是“标签规则已经证明分类存放/混放”。

## attached-item / orphan 正负回归设计

以下是后续实现的测试契约，本任务未修改或运行新增测试。每个正例都要同时断言状态保持、审计字段、review flag 和 chain；每个负例都要断言无 `fastpath`、无新增审计 chain、无因本任务产生的 confirmed review flag。

### Attached item

| 用例 | 结构化输入要点 | 预期 |
| --- | --- | --- |
| A+ 不完整 shelf 正例 | 以 `reagent_label_facts` 为基座，`item_id="bottle"` 正常挂接；`label_check_complete=false`、`placement="shelf"`、区域可见、无 GHS/文本、confidence=0.95 | `confirmed/medium` 不变；`fastpath` 与 `label_check_complete=false` 显式存在；`needs_human_review=true`；chain 为 `attached_item` 且 `linked_item_id="bottle"` |
| A+ OCR 非硬门 | 对 A+ 分别设 `ocr_complete=null/false/true` | 三者判定及审计相同；不得因 `ocr_complete!=true` 降级 |
| A0 完整检查对照 | A+ 但 `label_check_complete=true`；另测 raw false + `all_sides_checked=true` | 维持 confirmed，但不出现本例外 fastpath/review 增量 |
| A- 非 shelf | A+ 但 placement 为 `bench`/`in_rack` | 保持 uncertain；无 fastpath 审计；证明未扩 placement |
| A- 阈值边界 | A+ 但 confidence=0.899 | 保持 uncertain；无 fastpath 审计；证明未降 0.9 |
| A- 反证/冲突 | 分别设区域不可见、`ghs_visible=true`、可读 `label_text`、`label_status=present` 或 present+missing 冲突 | 不新增 confirmed；无 fastpath 审计 |
| A- 来源门 | A+ 但通用 VLM/不可信来源 | 不借审计升级；无 fastpath 审计 |

### Orphan 预检行

| 用例 | 结构化输入要点 | 预期 |
| --- | --- | --- |
| O+ 不完整 shelf 正例 | 复用 `orphan_reagent_facts`，missing 行 `label_check_complete=false`、placement=shelf、区域可见、无 GHS/文本、confidence=1.0，item_id 不匹配原始 `inst_*` | 保持既有 confirmed；chain 标 `orphan_adopted`、`precheck_item_id` 为原 ID、`linked_item_id=null`；顶层 `instance_id` 保留伪容器 ID |
| O+ 挂接不重复 | attached 与 orphan 两类各跑一遍，并保留现有 `test_adoption_does_not_duplicate_linked_reagent_findings` | 每个实际容器仍只有一个相应 reagent finding；审计 chain 不重复追加 |
| O- adoption 不等于 fastpath | orphan incomplete 行 placement=`cabinet`/`reagent_shelf` | 即使允许 orphan adoption，也保持 uncertain，无 fastpath；证明未把 adoption 域误当 shelf 域 |
| O- 既有负门 | orphan incomplete 行分别区域不可见、confidence<0.9、GHS 可见 | 保持 uncertain，无 fastpath 审计 |
| O- 正面/冲突/来源 | orphan 行仅 present、present+missing 冲突、不可信来源 | 不升格为 confirmed 伪容器；无 fastpath 审计 |

公共断言：目标外 finding 的完整决策投影不变；confirmed 不转 warning/uncertain；`recommendation` 不变；`ocr_complete` 不进入触发谓词；审计原因码与 `linkage` 可机器筛选；最终输出和仲裁输入均保留这些字段。

## 验收与回滚

后续代码实现必须同时通过：

1. 上述 attached/orphan 正负单元回归及现有 `test_orphan_label_row_incomplete_visible_shelf_confirms`。
2. 同一 189 份既有 dev 影子复算：clean **140/140 decision_changed=0、audit_changed=0**；normal **30/30 decision_changed=0、audit_changed=0**；real EHS **19/19 decision_changed=0，只有 ehs_023 audit_changed=1**。
3. real EHS final2 保持 TP=19/FN=0、reagent TP=4/FN=0；ehs_023 的 `RR-REAGENT-LABEL-001` 仍为 `confirmed/medium/1.0`，且最终输出能看到 fastpath、不完整检查和 orphan chain。
4. 除批准的审计字段、追加 chain、目标 review flag 及由其引起的人审计数外，无其他 diff。`summary.by_status` 不得改变；`summary.needs_human_review` 若按现有聚合规则增加，必须作为审计变化单列，不能悄然当作风险状态变化。
5. 全程不得以 `blind_v1` 结果调参或验收。

回滚只回滚本次审计字段/人审传播提交，不删除 shelf 快通道、不改 0.9 阈值、不碰 storage 规则。若出现任何非预期决策 diff、ehs_023 confirmed 丢失、clean/normal 新告警，拒绝候选并恢复 `fb94bc5` 的规则行为；回滚后同一 189 份应为 `decision_changed=0`，目标审计 diff 消失但召回不变。

## 后续可接活清单

1. **shelf 审计字段实现与单元回归**：按本报告字段契约修改规则输出，补 attached/orphan 正负测试；只允许审计 diff，验收采用上述 189 份 dev，不碰 `blind_v1`。
2. **仲裁/报告/人审队列传播**：确保 fastpath、原因码、prompt、caveat 和 chain 穿过 arbitration 与最终 findings；confirmed 可进入人审但不被自动降级，并补传播回归。
3. **与 storage 纠偏的接口对齐（只读/设计优先）**：保持 label 与 storage 分轴，将 `ehs_023` 的 `evidence_caveat` 和 focused/人工分歧作为人审上下文；不得用标签 present 否决独立混放事实，也不得用 OCR 空证明混放。
4. **有依赖，当前不可直接接正式退役**：待结构化 storage 替代路径完成 additive shadow、189 份验收及原子 cutover 评审后，才复评 shelf 退役；本审计任务本身不是退役许可。

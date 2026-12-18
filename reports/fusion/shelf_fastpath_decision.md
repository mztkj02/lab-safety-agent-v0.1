# shelf 快通道保留/收紧裁决

- 日期：2026-12-18
- 基线：分支 `1218noon`，HEAD `3d0f32c`
- 范围：只读源码/既有报告 + 对既有 dev 报告做离线规则影子；未改 `src`，未调用模型，未重跑或调参 `blind_v1`。

## 裁决

**当前候选保留 `placement=="shelf"` 快通道，并冻结现有触发边界；本次不删除它，不新增 `label_check_complete=true` 硬门，也不把其 `confirmed` 降为 warning/uncertain。**

理由不是“形式门控不重要”，而是现有影子已经证明：删除该分支对 140 个 clean dev 和 30 个 normal 报告均为 0 变化，却会真实丢失 `real_ehs_clear_verified_final2` 的 1 个样本级 EHS TP。当前没有该分支制造 dev FP 的反证，不能仅为与规则卡字面一致而付出已知召回损失。

“保留”不等于扩张：不得把该例外扩到 `illegible`、其他 placement，不得降低现有 0.9 置信度门，也不得绕过可信来源、标签区域可见、`ghs_visible=false`、标签文本/GHS 冲突等既有门控。任何实质收紧须另做 dev 影子并重新裁决，不能拿 `blind_v1` 调参。

## 独立复算

除引用 `kimi_audit_summary.md` 与 `shelf_fastpath_shadow.json` 外，本次直接读取三个既有报告目录中每份 JSON 的 `config.risk_facts`，分别执行当前 `evaluate_risk` 与仅在内存中禁用 shelf 分支的版本，比较每帧 confirmed `(risk_type,status)` 集合。源码文件未修改。

| 既有报告组 | 报告数 | 禁用后变化 | 结果 |
| --- | ---: | ---: | --- |
| `clean_synthetic_dev_eval_final/multi` | 140 | 0 | 无 confirmed 集合增减 |
| `normal30_final2/multi` | 30 | 0 | 无 confirmed 集合增减 |
| `real_ehs_clear_verified_final2/multi` | 19 | 1 | 仅 `ehs_023_nefu_20250708_p04_016` 丢失 confirmed `reagent_management` |
| **合计** | **189** | **1** | **188 不变；0 gained，1 lost** |

复算结果与 `shelf_fastpath_shadow.json` 的 `reports=189`、`changed=1`、唯一 diff 完全一致。也就是说，“140 clean dev changed=0”不是“全部 189 无变化”：189 由 **140 clean + 30 normal + 19 real EHS** 构成，唯一损失位于 real EHS 组。

### 对 real EHS final2 指标的直接含义

原始 `comparison.json` 为 19 样本、总 TP=19/FN=0；`reagent_management` support=4、TP=4/FN=0、recall=1.0。按上述唯一 diff 做算术推导，禁用分支后：

- `reagent_management`：TP **4→3**，FN **0→1**，recall **1.0→0.75**，F1 **1.0→约 0.857**。
- 全部 19 个风险样本：TP **19→18**，FN **0→1**，样本漏报率 **0→1/19=5.26%**。
- Micro recall **1.0→18/19=0.9474**，micro F1 **0.8444→约 0.8182**；macro recall **1.0→0.95**。

这些是由唯一 changed diff 推导的 dev 影响，不是新增盲测结果。

## 为什么 shelf 分支不要求 `label_check_complete`

`src/risk_rules.py` 的实际控制流如下：

1. 第 1684 行仅把 `label_check_complete=true` 或 `all_sides_checked=true` 计算为局部变量 `checked`，并未在公共入口直接拒绝 `checked=false`。
2. 对 `missing/detached`，代码先排除可读标签文本/GHS 冲突、标签区域不可见且未二次复核等情况。
3. 第 1739–1741 行的 shelf 分支只要求 `label_region_visible=true`、`ghs_visible=false`、`label_confidence>=0.9`、精确 `placement=="shelf"`，随后直接 `add_label("confirmed", ...)`；条件中没有 `checked`。
4. 第 1742–1746 行要求 `checked` 的常规完整检查分支位于其后。因此 shelf 命中时不会落到常规分支；shelf 不命中且 `checked=false` 时才在第 1747–1750 行降为 uncertain。
5. 在进入该分支前仍须通过可信专用来源、基础置信度、missing/detached 状态和冲突门控；它不是对所有标签字段的无条件绕过。

这也解释了规则文档与实现的偏差：`RULE_CARDS` 第 168 行及模块说明把完整检查写成确认要求，但实现和 `tests/test_risk_rules.py:1351-1355` 明确保留“incomplete + visible shelf 可 confirmed”的例外。**应补齐例外语义与审计标记，而不是在未保留召回替代路径时直接删分支。**

## `ehs_023` 为什么依赖它

既有 final2 报告中的专用预检为：

- `source=label_precheck`、`check_type=label`
- `label_status=missing`
- `label_check_complete=false`
- `label_region_visible=true`
- `ghs_visible=false`、`label_text=""`
- `placement=shelf`、`confidence=1.0`
- 场景另有 `reagent_rechecked=true`

该行 `item_id="1"` 没挂到六个 `inst_*` 物品，经孤立预检升格为伪容器；最终输出唯一 confirmed 为 `RR-REAGENT-LABEL-001`，置信度 1.0。禁用 shelf 后，常规分支仍要求 `checked=true`；即使 `reagent_rechecked=true` 也不能替代 `checked`，所以 confirmed 集合由 `[("reagent_management","confirmed")]` 变为 `[]`，无新增风险。

### 必须保留的证据 caveat

`ehs_023` 是**现有 sample-level / risk-type 标注口径下的真阳性**，标注证据是“化学品未分类存放”；这不是“标签缺失判断已被图像证明正确”的同义词。`focused_gate_probe/real_ehs_reagent_results.json` 对该样本反而给出 `has_label_issue=false`、`has_storage_issue=true`，各容器 `label_status=present`。final2 的六个物品描述也写有“瓶子有标签但内容不清晰”。

因此，本裁决保留的是已测得的 EHS 类别召回，不把快通道的“缺失标签”证据链包装成完全正确的机理。后续应把该样本的召回迁移到有证据的分类存放/混放规则，再评估是否退役此例外。

## 收紧建议与回滚方案

### 当前可做的“收紧”

- 冻结触发域，不扩状态、不扩位置、不降阈值；把 shelf 例外写进规则说明和变更记录。
- 后续可为命中项增加 `fastpath=shelf_visible_region`、`label_check_complete=false` 的显式审计标记及人工复核提示，但 **status 仍保持 confirmed**，且需单独 dev 影子证明无输出回归。
- 优先修复 `ehs_023` 的机理错配：增加有结构化事实支撑的 storage/classification 路径，不能用“已有标签”去反推“无标签”。

### 当前不做的“收紧”

- 不删除 shelf 分支；不要求 `checked=true`；不把 `ocr_complete=true` 加成硬门；不把该分支降为 warning/uncertain。这些做法在本样本上都会失去唯一 confirmed，尚无 dev FP 收益佐证。
- 不以 140 clean + 30 normal 的 0 变化声称“线上绝无 FP”；该影子只覆盖既有 dev 报告。

### 回滚触发与操作

本次没有源码变更，**无需立即回滚**。若后续提交删除/收紧 shelf 分支或修改其输出状态：

1. 一旦 `ehs_023` 的 confirmed `reagent_management` 消失，或 clean/normal 出现非预期 confirmed 增减，拒绝该候选并仅回滚对应 shelf 提交，恢复第 1739 行原条件；不要连带回滚无关规则。
2. 回滚后在相同 189 份既有报告上复算，验收为：clean **140/140 changed=0**、normal **30/30 changed=0**、real EHS 仅允许经批准的差异；恢复原行为时总计 **189 changed=0（相对当前基线）**。
3. 关键回归必须恢复 `ehs_023` confirmed；real final2 应恢复 reagent TP=4/FN=0/recall=1.0、总 TP=19/FN=0。保留并运行现有 `test_orphan_label_row_incomplete_visible_shelf_confirms`，另补正常 attached-item 的 shelf 正负例。
4. 全程不得以 `blind_v1` 重跑结果作为调参依据；blind 仍按既有冻结协议处理。

## 后续可接活清单

1. **`ehs_023` 证据纠偏与 storage 规则提案（只读）**：对齐 final2、focused gate 与原始标注，定义 `storage_issue` 的结构化触发事实、排除条件和可审计证据链；先交提案，不改规则。
2. **shelf 可审计性增强的独立 dev 影子**：设计 fastpath 标记/人工复核提示及 attached-item 正负回归；保持 confirmed，不得借该任务加 `checked/ocr_complete` 硬门。
3. **storage 替代路径评审后再做退役影子**：仅当 `ehs_023` 由正确机理稳定召回，才重新比较“保留 vs 要求 checked”，验收仍须列出 140 clean、30 normal、19 real EHS 的逐项 changed。

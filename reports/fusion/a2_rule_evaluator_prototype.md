# A2 facts → 规则 evaluator shadow 原型（task-55）

- 日期：2026-12-19（Asia/Shanghai）
- 状态：**原型完成，41/41 合成测试通过；严格 shadow、默认 off、零 API、不接主 pipeline**。
- 范围文件（仅此三处）：
  - `src/active_evidence_rule_evaluator.py`
  - `tests/test_active_evidence_rule_evaluator.py`
  - `reports/fusion/a2_rule_evaluator_prototype.md`（本报告）
- 明确未做：不改 `src/active_evidence.py` / `src/risk_rules.py` / 默认 config / pipeline；不碰 `blind_v1`、`blind_v2`；不调真实模型或 API；不 git commit/push。**本报告不含任何真实 API 产出或收益声明。**

## 1. 已有能力

`active_evidence_rule_evaluator` 是 `active_evidence.run_active_evidence(..., evaluator=...)` 的**显式可选** evaluator：

- `MODE = "shadow_only"`、`DEFAULT_ENABLED = False`；`make_rule_evaluator()` 仅在调用方显式传入 `evaluator=` 且 cfg 开启时才会被 `run_active_evidence` 调用（默认 `evaluator=None`、cfg 缺省 off，零调用）。
- 两个入口：
  - `evaluate_active_evidence(finding, facts_patch, *, base_facts=None, item_id=None, rule_evaluator=evaluate_risk)`
  - `make_rule_evaluator(base_facts=None, *, item_id=None, rule_evaluator=evaluate_risk)`，返回签名 `(finding, facts_patch) -> mapping` 的闭包。
- 只做「A2 facts_patch → 确定性 `risk_rules.evaluate_risk` → 返回评估映射」；**不直接写 finding、不新增 finding、不写文件、不联网**。写回仍由 `active_evidence.apply_rule_reentry` 在 `rule_authoritative is True` 时完成。
- 返回成功形态：`{rule_authoritative: True, reason_code: "rule_authoritative", result: {rule_id, risk_type, status, severity, confidence, evidence, uncertainty}, audit: {...}}`；顶层不出现 `status/severity/confidence/finding/findings/evidence_chain`。
- 失败一律 fail-closed：`{rule_authoritative: False, reason_code: <稳定原因>, audit: {rule_authoritative: False, ...}}`，不含 `result` 及顶层结论字段；evaluator 不向调用方抛异常。

## 2. 信任边界与映射

1. **封装校验**：`facts_patch` 必须是映射；`source` 必须为 `"active_evidence"`；`request_id` 非空；`finding_ref` 必须对象且与 finding 对应；`facts` 与 `observed` 不能同时出现（`conflict:ambiguous_envelope`）。`facts` 形态只接受 `{facts: {非空映射}}`；`observed` 形态只接受 `observed is True` + 非空结构化 `evidence` 映射（自由文本/列表/空映射 → `unstructured_observation`）。
2. **禁止结论/仲裁字段**：递归扫描 `status/severity/risk_type/rule_id/rule_ids/verdict/evidence_chain/needs_human_review/rule_authoritative/finding/result/reentry/...`，命中整包拒收（facts 形态报路径，如 `forbidden_field:spills[0].status`；observed 形态报字段名，如 `forbidden_field:status`）。A2 不能自带结论。
3. **compact 形态**：
   - reagent：只允许 `label_status/label_text/visible_evidence/confidence`；仅生成**不可信** `reagent_check`（`source="active_evidence"`、`check_type="a2_visible_observation"`、`label_check_complete=False`），不带 `label_region_visible/ghs_visible` 等专用预检字段；规则最多给 uncertain → 不采纳。内部 `missing/illegible` 与可读 label_text 冲突拒收；先判与 `base_facts.items` 既有标签事实冲突（base 正面/负面、GHS 可见、文本不一致），再处理 `present` 无正面违规。缺 item / 歧义 item 报 `missing_item:*` / `ambiguous_target_item`。
   - spill：只允许 `liquid_or_spill_visible/obstruction_visible/blocks_path/visible_evidence/confidence`；仅映射正向观察；`blocks_path=true` 而 `obstruction_visible` 非 true → `conflict:blocks_path_without_obstruction`；液体缺 `bounded/reflection_only` 不补造字段（规则 uncertain → 不采纳）；障碍物需 `base_facts` 中独立场景/物品上下文交叉印证（A2 文本不能自证）。
   - 其它 risk_type 的 compact 仅 free text → `insufficient_structured_facts`（不猜结构化槽位）。
4. **通用 facts 白名单**：只接受 `spills/obstructions/reagent_checks/reagent_prechecks/reagent_precheck/ppe_checks/ppe_precheck/package_checks/container_checks`；行 id 必填、类型必须对象；`source` 等来源字段一律中和为 `active_evidence`，`check_type` 中和为 `a2_visible_observation`，`identity_verified/hazard_verified/trusted` 置 false，专用预检（label/ppe/package/container）的信任门不会为 A2 放行。`items/ocr/inventory/relations/distances/chemical_equalities/zones/scene_description/source_image/...` 只能来自 `base_facts`，A2 patch 注入报 `disallowed_generic_field:*`。同 id 内容冲突/与 base id 碰撞/与 base 重复 → `conflict:*` / `no_new_facts`；追加只读，不覆盖 base。
5. **知识来源**：`base_facts` 参数优先，否则用 `finding.rule_facts`；仅作为独立可信上下文参与合并与 baseline 对照，不改写调用方输入。

## 3. 唯一权威门

只有**确定性 `risk_rules` 引擎本身产出合格候选**才可能 `rule_authoritative=True`：

1. finding 为 `RR-*` 且在 `RULE_CARDS` 中，`risk_type` 与规则卡一致；strength 基线合法。
2. 候选必须 `rule_id` 在 `RULE_CARDS`、与 finding 同 `rule_id`/`risk_type`；`status ∈ {confirmed, warning}`、`severity ∈ {low, medium, high}`、`confidence ∈ [0,1]`；`confirmed` 要求 `>= MIN_FACT_CONFIDENCE`（0.7）；`evidence` 非空、`evidence_chain` 非空且全为对象。
3. **归因门**：`base_facts` 非空时单独跑同一规则，候选必须严格强于 baseline 同规则候选；base 为空时不存在既有结论、不执行 baseline 阶段。base 既有结论不会被算作 A2 新证据的功劳（测试 `rule_candidate_not_attributable_to_patch`）。
4. **只升不降**：候选的 status/severity/confidence 不得弱于原 finding，且至少一项严格更强；更弱/无变化分别 `rule_candidate_weaker` / `rule_candidate_no_change`（降级纠偏不属本原型）。
5. **跨规则隔离**：`finding_ref` 与 finding 不一致时先按 `finding_ref` 声称的规则身份评估 facts；若规则确实给出该规则合格候选 → `rule_id_mismatch:<候选 rule_id>` 并带 `audit.rule_candidate`；否则 `conflict:finding_ref_mismatch`。**绝不借用旧 finding.rule_id 写回别的规则结论。**
6. 规则异常 `rule_eval_error`（带 `audit.rule_stage`）；规则返回非 list/tuple `invalid_rule_output`；候选质量/枚举/置信度/证据链问题逐项 `rule_candidate_invalid:*` / `rule_candidate_not_adoptable:*`；无同 risk_type 候选 `no_rule_candidate`。规则返回 tuple 也可接受（转 list 处理）。

## 4. 测试与运行证据

```text
.\.venv\Scripts\python.exe -m pytest tests/test_active_evidence_rule_evaluator.py -q
41 passed in 0.56s

.\.venv\Scripts\python.exe -m pytest tests/test_active_evidence.py -q
17 passed in 0.24s

.\.venv\Scripts\python.exe -m py_compile src/active_evidence_rule_evaluator.py tests/test_active_evidence_rule_evaluator.py
py_compile OK
```

- 本测试文件 21 个测试函数（参数化后 41 条），全部离线合成样例、无网络/无真实模型；`tests/test_active_evidence.py` 是现有主衔接回归，未回归。
- 覆盖主线：默认 off 零调用；compact spill 正常权威回写与端到端；缺/未知/无 base 交叉印证不采纳；通用 spill 只由规则裁定；compact reagent 不可信不升级；缺/歧义 item；非法/未知/禁止字段；内部冲突、base 冲突、封装冲突；空/畸形封装；通用白名单与来源中和；去重/id 碰撞/patch 冲突只追加；规则输出质量与非法返回；跨规则隔离；严格升级与归因；base 既有结论不归功 A2；非法 finding、畸形 base、规则异常；observed 形态；深拷贝/输出不别名；active_evidence 对篡改规则结果的兜底。

### 本次接管后 6 个失败的最小修复

| 失败测试 | 根因 | 最小修复 |
| --- | --- | --- |
| `test_compact_spill_obstruction_authoritative_end_to_end` | `active_evidence` 的 `audit` reentry 记录用 `reason_code="rule_authoritative"`，并不写 `rule_authoritative` 键；副本 finding 的 `active_evidence[-1]` 才带该布尔值。`src/active_evidence.py` 不在本任务可写范围，不能改它。 | 把该断言改为校验实际审计契约 `reentry[0]["reason_code"] == "rule_authoritative"` 及 before/after；保留副本 finding 的 `rule_authoritative=True` 断言（未删覆盖）。 |
| `test_conflicts_internal_base_and_envelope_are_rejected` | `_evaluate_compact_reagent` 在检查 base 冲突之前就因 `a2_status == "present"` 返回 `label_status_present_no_violation`，掩盖了 base 明确 missing / 标签文本不一致。 | 先解析目标 item 并做 `_base_label_conflict`，通过后再对 present 返回无正面违规。 |
| `test_empty_and_malformed_envelopes_fail_closed` | observed 证据内嵌禁止字段时诊断路径为 `spills[0].status`，测试契约要求 `forbidden_field:status`；facts 形态仍要求完整路径。 | observed 分支仍整包拒收，仅将原因码收敛为叶字段名；fail-closed 不变。 |
| `test_rule_output_quality_and_invalid_rule_results_fail_closed` | 规则返回 tuple 已可接受，但自定义固定输出规则在空 base 的 baseline 阶段又返回同一候选，被归因门误判为 base 既有结论。 | base 为空时跳过 baseline 阶段（无既有事实则无既有结论）；非空 base 的归因门不变。 |
| `test_rule_id_mismatch_never_crosses_rules` | 封装层无条件把 finding_ref≠finding 判成 `conflict:finding_ref_mismatch`，导致事实确实只让 ref 规则产出 confirmed 时无法报 `rule_id_mismatch:<候选规则>`，也缺少 `audit.rule_candidate`。 | 拆分 `_dispatch_facts` / `_evaluate_ref_mismatch`：按 finding_ref 规则身份评估，合格同规则候选 → `rule_id_mismatch:<id>` + candidate；否则 `conflict:finding_ref_mismatch`。 |
| `test_invalid_finding_malformed_base_and_rule_failure_fail_closed` | `_evaluate_generic` 无条件提前调用 `_base_item_ids(base)`，base `items` 非列表时报 `invalid_base_facts:items_not_list`，抢在规则引擎 merged 阶段异常之前。 | 仅当存在 reagent 检查行时才预解析 base items；非 reagent 通用事实交给规则引擎在 merged 阶段拒绝 → `rule_eval_error` 且 `audit.rule_stage == "merged"`；base `spills` 非列表仍由 `_append_rows` 报 `invalid_base_facts:spills_not_list`。 |

- 未删除或跳过任何测试，未降低 fail-closed 断言；只有上述 1 处针对**范围外模块既有审计字段**的测试断言对齐，以及 observed 禁止字段原因码的路径收敛。

## 5. 限制与未验证项

- **无真实 API 产出**：全部为合成样例单测；未用真实模型，无 token 用量、无延迟数据、无任何 finding 实跑改判记录，不能据此声称准确率、FP/漏报收益或线上效果。
- **原型边界**：只对 `spill_or_obstruction` 的 compact spill 与 `reagent_management` 的 compact reagent 做了专用映射；其它 risk_type 的 compact 一律 fail-closed；通用 facts 仅开白名单检查类键。
- **只升不降**：规则候选弱于/等于原 finding 不采纳；A2 纠正高估/降级、rejected 修复不在本原型范围，仍应由既有证据规则/仲裁/人审处理。
- **归因口径**：baseline 对照基于同一 `rule_evaluator` 在 `base_facts` 上的输出；空 base 跳过 baseline 对自定义规则桩更友好，但也意味着自定义规则若在空输入上“凭空”产出候选，会被归因给 A2 patch——真实默认 `evaluate_risk({})` 返回空候选，合成测试已覆盖；非默认 rule_evaluator 接入需自行保证规则确定性。
- **finding_ref 冲突诊断**：同一组 facts 在 finding_ref 规则下是否“合格”依赖规则质量门，冲突原因可能合并报告为 `conflict:finding_ref_mismatch`（fail-closed 方向不变）。
- **未接主 pipeline / 默认关**：未改任何默认 config、pipeline 调用点、规则卡或 blind；`run_active_evidence` 仍只在显式传入 evaluator 且 cfg 开启时调用本模块。
- **审计字段**：`active_evidence` 现有 reentry 审计不含 `rule_authoritative` 布尔（只在 `reason_code` 与副本 finding 事件里体现）；如未来希望审计记录直接冗余该字段，应单独立项改 `src/active_evidence.py`，本次未动。

## 6. 后续可接活建议

1. **真实非盲小试（另立任务）**：在已冻结的少量 dev 样本上真实 LLM→facts→本 evaluator 跑通，只记录 `changed`、reason_code、token/时延，不宣称收益；与 `evaluator=None` 对照；不碰 blind_v1/v2。
2. **预注册评测**：若要评估 A2 对 FP/漏报的实际作用，先固定样本、指标与成本上限，再接影子模式，不由本原型直接上线。
3. **规则侧扩展**：如未来支持其它 risk_type 的 compact 结构化槽位或降级纠偏，需另立任务并补 fail-closed/冲突测试；当前保持拒收。
4. **pipeline 接入评审**：默认 off、显式 evaluator、shadow 日志先行；接入前评审审计字段（含 reentry `rule_authoritative`）与回滚开关。

## 7. 交接清单

- [x] `src/active_evidence_rule_evaluator.py`：shadow evaluator（默认 off、无 API、无直写 finding、唯一权威来自确定性规则）。
- [x] `tests/test_active_evidence_rule_evaluator.py`：41/41 通过；主衔接 `tests/test_active_evidence.py` 17/17 通过。
- [x] `reports/fusion/a2_rule_evaluator_prototype.md`：本报告。
- [x] 未修改其它源码/测试/默认配置/blind；未 commit/push。
- 可接活：真实非盲 dev 小试接线（另立任务）、预注册评测、规则侧扩展、pipeline 接入评审。

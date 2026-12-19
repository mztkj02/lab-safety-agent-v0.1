# Guard/Gateway 候选置信门 + unable 弃权上报：零 API 回放报告（task-63，shadow-only）

- 角色：`guard-abstention-conf`（provider commandcode）；时间：2026-12-19（Asia/Shanghai）。
- 写入范围（仅新增 4 文件，未 git commit/push）：`src/abstention_confidence_gate.py`、`tests/test_abstention_confidence_gate.py`、`scripts/guard_abstention_replay.py`、本报告。
- **零 API、只读回放**：未改 `gateway` / `guard` / 现有 src·tests / configs / 数据 / 默认管线，未碰 `blind_v1`·`blind_v2`；未触发任何网络调用。
- 输入：clean v2 normal（4 帧）、A4 独立 B1f（8 帧）、GLM B1f shadow（8 帧）的已有 `raw_responses.json` 与对应 pilot JSON；共 20 帧。

> **一句话结论：回放前预测全部命中。** clean v2 的 4 个候选槽中，3 个仅由 `conf=0.5` 对象支撑的槽（006 reagent、016 ppe、016 reagent）由 `rule_reentry_required` 升为 `human_review`（reason `candidate_supported_only_by_low_confidence`），006 ppe（`conf=0.9`）保持 `rule_reentry_required`；021/042 从静默 `no_candidate` 变成 `no_candidate_with_abstention`（`ppe_missing, reagent_management`，人审）。A4 独立 B1f 的 4 个低置信槽升人审，13 槽由 7R/6H → 3R/10H；GLM B1f 的 7 个槽全为高置信、候选决策不变，但无候选的 ehs_044 因 guard `needs_human_review` + violations 被标为 `no_candidate_guard_flagged`，不再冒充 clean。**20/20 帧 `confirmed_findings=0`，无 `confirmed=true` / 禁止 decision 泄漏，输入未被修改，原 human/blocked 零降级。**

---

## 1. 范围与边界（先说清不能说什么）

- 这是 **shadow-only 离线回放/审计原型**：只在现有 `gate_fact_candidates(g, cfg={'enabled': True})` 之后对候选 decision 与帧级处置做增强，不接任何生产/默认路径，不写 finding/队列，不调用 API。
- n 很小且非盲：clean v2 n=4（用户确认 normal 的 dev 帧，已被多轮 prompt 复用）、A4 独立 B1f n=8（4 正例 + 4 正常）、GLM B1f n=8（4 正例 + 4 正常），均为单次 temp0、非盲 dev/shadow 数据。**不是准确率、FPR、召回、漏报或收益验收。**
- 正例的 `reference` 是来源标签（非用户确认金标）；本报告只用它做分组说明，不做命中率/误报率推断。
- `confidence` 是 VLM 自报的锚点值（0.9/0.7/0.5/0.3），**不是校准概率**；阈值 0.7 是确定性启发式，未做校准。
- 低置信候选只是"不足以直接进规则重入、需人审"，**不等于候选为假**；高置信候选也只是保留原 gateway decision（`rule_reentry_required` 仍待规则重入/核实），**不等于已确认或正确**。
- 本报告复用的 tokens/延迟是源模型调用的成本（来自源 pilot JSON），不是新门的成本；置信门本身为纯 CPU 函数，回放零 API、不产生新 token/延迟。
- 未改 gateway 默认（仍 OFF）、未写 clean v3、未扩样、未跑正例、未碰 blind；`006 ppe` 的"用户 normal 定义 vs prompt 规则"边界冲突仍未解决，本原型不处理它。

---

## 2. 原型接口与规则

### 2.1 `apply_confidence_and_abstention(guard_result, gateway_result=None, *, min_candidate_confidence=0.7)`

定义于 `src/abstention_confidence_gate.py`。纯函数：先 `deepcopy` 输入，只读副本并构造全新输出；不共享输入可变对象，不修改输入；不写任何外部状态。

返回新 dict，关键字段：

| 字段 | 含义 |
|---|---|
| `schema` | `abstention-confidence-gate.v1` |
| `frame_decision` | 帧级处置（见 2.2 值表） |
| `frame_reasons` | 导致人审/弃权/guard-flagged 的原因（干净 `no_candidate` 为空）；候选帧收集需人审候选的 reasons |
| `candidates[]` | 每个候选：`risk_type`、`decision`、`reason`（首要原因）、`reasons`（全部，保留原 weak/a4 等）、`a4_status`、`original_decision`、`confidence_support`、`low_confidence_only`、`bound_object_ids`、`confidences`、`confidence_records`、`max_confidence`、`any_high_confidence`、`confidence_threshold`、`needs_human_review`、`human_review_required`、`confirmed: false`、`verification_required: true`、`tier_hint` |
| `abstention_classes` | 所有帧均列出 `state=='unable_to_check'` 的类（排序）；无候选帧据此升级 |
| `class_states` | 各类 state 快照 |
| `human_review_required` | 帧级是否必须人审/待核实（布尔） |
| `confirmed_findings` | 恒为 `0` |
| `summary` | `candidates_total`、`by_decision`、`low_confidence_only`、`escalated_to_human_by_confidence`、`low_confidence_already_human`、`confidence_support_counts`、`abstention_classes_total` 等 |
| `invariants` | `confirmed_findings_zero: true`、`confirmed_emitted: false`、`no_forbidden_candidate_decision`、`human_review_not_downgraded`、`blocked_not_downgraded`、`reentry_escalations_explained`、`inputs_modified: false`、`shadow_replay_only: true`、`confidence_threshold` |
| 另有 | `guard_status`、`guard_needs_human_review`、`guard_violations`、`gateway_enabled`、`gateway_decision_original`、`notes` |

辅助只读函数 `candidate_confidence_evidence(guard_result, risk_type, *, min_candidate_confidence=0.7)`：由 `guard.class_checks[rt].valid_object_ids` 到 `guard.inventory` 按 id 收集 `confidence`，返回 `valid_object_ids`、`confidences`（与 id 对齐，缺失/非数值为 `null`）、`max_confidence`、`confidence_support` ∈ `{high, low_only, no_valid_objects, evidence_incomplete}` 等。

### 2.2 帧级 `frame_decision` 取值与含义

| 值 | 触发 | `human_review_required` |
|---|---|---:|
| `rule_reentry_required` | 有候选且所有候选最终为 `rule_reentry_required` | `false` |
| `human_review_required` | 有候选且任一候选最终为 `human_review`（或 `blocked`；或 gateway 决策未知 fail-closed） | `true` |
| `no_candidate` | guard ok、无候选、**所有** class state 为 `checked_not_found`、guard 无 `needs_human_review`/活跃 violations、且 gateway 未报异常（或无 gateway） | `false` |
| `no_candidate_with_abstention` | guard ok、无候选、至少一类 `unable_to_check`；`abstention_classes` 列出全部 unable 类（排序） | `true` |
| `no_candidate_guard_flagged` | **本原型在 lead 口径上的 fail-closed 收紧**：guard ok、无候选、全 checked（或 class_checks 缺失/不一致）但 guard `needs_human_review=true` 或存在活跃 violations → 不能称 clean | `true` |
| `abstain` | guard status 非 ok，或 gateway 帧级 decision 为 `abstain`（或被视为不可用） | `true` |
| `blocked` | gateway 帧级 decision 为 `blocked`（或 guard 非 ok 且 gateway blocked） | `true` |

`human_review_required` 对候选帧只看候选最终 decision；对无候选帧由 Gate 2 / guard flags / fail-closed 决定。

### 2.3 Gate 1：候选置信门

- 对 gateway 的每个候选 `rt`，取 `guard.class_checks[rt].valid_object_ids`，再按 id 从 `guard.inventory` 取对象 `confidence`（只认有限数值，`bool`/字符串/缺失 → `null`，不算高置信）。
- **至少一个绑定对象 `confidence >= min_candidate_confidence`（默认 0.7，含等于）** → 保留原 gateway decision（`rule_reentry_required` / `human_review` / `blocked`）；原 human 的 weak/a4 等 reasons 与 `a4_status` 原样保留。
- **全部绑定对象已知且严格 `< 0.7`** → `low_confidence_only=true`、`confidence_support=low_only`；final decision 至少 `human_review`，追加 reason **`candidate_supported_only_by_low_confidence`**：
  - 原 `rule_reentry_required` → `human_review`（`reason` 主因 = 该 reason）；
  - 原 `human_review` → 保持 `human_review`，原 reasons（含 weak_evidence / a4_divergence 等）全部保留并追加该 reason；不降级；
  - 原 `blocked` → 保持 `blocked`（隔离比人审更严；追加该 reason），`human_review_required=true`。
- **无 `valid_object_ids`**：`confidence_support=no_valid_objects`、`low_confidence_only=false`；若 gateway 误给 reentry 则强制 `human_review`，reason `candidate_no_valid_objects_kept_human`；原 human 保持 human（追加该 reason，不冒充低置信）。无有效对象的候选不会得到 `candidate_supported_only_by_low_confidence`。
- **有绑定 id 但 inventory 缺失 / confidence 非数值**：`confidence_support=evidence_incomplete`、`low_confidence_only=false`；无任一高置信 → 强制 `human_review`，reason `candidate_confidence_evidence_incomplete`（不把未知当高置信）。
- **禁止的 gateway decision**（`confirmed`/`confirm`/`confirmed_finding`/`is_risk`/`verdict` 或 `confirmed=true`）→ 一律改成 `human_review`，追加 `confirmed_blocked_by_invariant`，`confirmed=false`；输出中不出现 `"decision":"confirmed"` 或任何 `confirmed:true`。未知/缺失候选 decision → `human_review` + `gateway_candidate_decision_unrecognized`。`original_decision` 仅输出受控标记（`invalid_forbidden_decision` / `invalid_unrecognized_decision`），不回写原禁止值。

### 2.4 Gate 2：无候选时的弃权上报

- guard status == `ok` 且无候选：任何 `class_checks[*].state == 'unable_to_check'` → `frame_decision='no_candidate_with_abstention'`、`abstention_classes` 为**全部** unable 类排序、`human_review_required=true`；`frame_reasons` 含 `unable_to_check:<classes>`（如 guard 另有 flags 一并列出）。**不是 clean normal。**
- 全部 class 为 `checked_not_found` 且 guard 无 flags/violations → `no_candidate`、`human_review_required=false`、`abstention_classes=[]`、`frame_reasons=[]`（真正干净）。
- 全部 checked 但 guard `needs_human_review=true` 或活跃 violations → `no_candidate_guard_flagged`、人审、`frame_reasons` 列 `guard_needs_human_review` / `guard_violations:<k>`。这是为了不静默吞掉 guard 自己的告警（对应 GLM B1f ehs_044；见 §4.4）。
- `class_checks` 缺失、含未知状态、或 `candidate_objects` 却 `risk_candidates` 为空等不一致 → 同样 `no_candidate_guard_flagged` + 人审，`frame_reasons` 标 `class_checks_missing` / `class_state_unexpected:<rt>=<state>`。
- 说明：Gate 2 的 unable 升级**只对无候选帧**生效；有候选帧若还有别的类 unable，`abstention_classes` 仍如实列出（供审计），但不另行覆盖 Gate 1 的高置信决策（回放中此类帧已因人审候选而为 `human_review_required`，见 A4 ehs_028 / commons_016）。

### 2.5 其余 fail-closed 与保守路径

- guard status 非 `ok`：`frame_decision=abstain`（若 gateway blocked 则 `blocked`）；任何 gateway 候选都强制 `human_review`（`blocked` 保持），reason `guard_not_ok_fail_closed`；绝不确认。
- guard ok 但 gateway 帧级 decision 为 `abstain` 或 `blocked`：保留更严的 `abstain`/`blocked`，`human_review_required=true`；候选原 `blocked` 保持，其余强制 `human_review` 并追加 `gateway_abstain_fail_closed` / `gateway_blocked_fail_closed`，不保留 reentry。
- **`gateway_result=None`**：若 guard 有 `risk_candidates`，保守生成每个候选 `human_review`（reason `gateway_missing_conservative_human`），**不**假设 `rule_reentry_required`；无候选则照常按 Gate 2 看 guard。若 gateway 显式禁用（`enabled=false` 或 `decision=disabled_noop`）→ `gateway_disabled_conservative_human`。
- gateway 报 `no_candidate` / `candidates_processed` 但无可用候选、而 guard 有 `risk_candidates` → 不丢候选，逐个人审（reason `gateway_candidate_mismatch_fail_closed`）。
- gateway 帧级未知 decision → fail-closed `human_review_required`，候选按 fail-closed 人审（`gateway_decision_unrecognized_fail_closed`）。
- 缺失/不完整 conf 的边界用例与 `blocked`/`confirmed` 泄漏由合成测试覆盖（实盘回放未触发这些路径）。

---

## 3. 回放方法（零 API，只读）

脚本 `scripts/guard_abstention_replay.py`，对 3 份 raw 逐帧：

```text
raw → guard_facts_response(raw, finish_reason='stop', risk_types=RISK_TYPES)   # 仓库当前 guard 源码重算
    → gate_fact_candidates(guard, cfg={'enabled': True})                    # 现有 gateway
    → apply_confidence_and_abstention(guard, gateway, min_candidate_confidence=0.7)
```

- `RISK_TYPES`：只读 `configs/strategy_current.json` 的 7 类（与 B1f 脚本同源）；读失败才回退归档 7 类。未写 config。
- **不使用 raw 内存档 guard 做回放**：GLM B1f 的 raw 里存档 guard 是旧 schema（无 `class_checks` / `inventory` / `schema`，只有 `inv_kept`/`cand_weak` 等 11 个字段），无法支撑置信门，故 3 份数据统一按当前源码从 raw 重算。脚本比较了重算与存档的 `risk_candidates`：**20/20 一致**；对照存档 guard 的 `status`/`needs_human_review`/`violations` 亦与重算一致（GLM：needs_human 3 帧 ehs_044/006/042；clean/A4 全 false）；clean v2 与 A4 的存档 schema 即 `facts-v2-guard-v1`。
- 源 raw 的 `finish_reason` 均为 `stop`（源 pilot JSON 记录）；若源记录为截断类（length/max_tokens/truncated），脚本会按截断 fail-closed 传入。本次无截断。
- `before` = gateway 原始输出（候选 decision/reasons/a4_status、`gateway_decision`、gateway 可见人审）；`after` = `apply_confidence_and_abstention` 返回结果。
- `before` 的"有效人审 required" = gateway 可见人审（帧级 abstain/blocked 或有 human/blocked 候选）**或** guard `needs_human_review`；并单列 gateway 可见标记，用于揭示 ehs_044 的静默空隙。
- tokens/延迟：取自源 pilot JSON 的 `samples[].usage` 与 `samples[].elapsed_ms`（`frames_with_usage` 20/20）；GLM 源无 `completion_tokens_details.reasoning_tokens` → 记 `null`。无任何估算/新调用。
- 回放脚本只读文件、输出到 stdout（`--json` 为完整逐帧 before/after JSON；默认可读文本）；`network_calls=0`、`files_written_by_script=0`。
- **并发变更复核**：回放初跑后，队友 `a4-union-review` 对 `src/fact_candidate_gateway.py` 落地了 BUG-1..4 修复（本任务未改该文件；最终回放时该源码 sha256_16=`399943063f5a09fc`）。已用更新后的 gateway 重跑全部 3 份数据：**before/after counts 与逐帧结论逐项不变**（clean 1R/3H + 2 abstention；A4 3R/10H；GLM 5H/2R + 1 guard-flagged；confirmed 0 全部不变）；本报告数字为更新后源码的最终复跑结果。
- 输入文件 sha256_16（回放时只读计算）：clean raw `5c931cdede0da0c3`、clean pilot `54f292676b9e9d5a`；A4 raw `afdeb72ef5fbb612`、A4 pilot `493779f4fd2c3874`；GLM raw `dfe2bc02a87287a9`、GLM shadow `a1f648e3d423b765`。

---

## 4. 预测 vs 实测

### 4.1 总表

| 数据集（帧数） | 回放前预测（依据 postmortem / B1f 结构） | 回放实测（after） | 吻合？ |
|---|---|---|---|
| clean v2 normal（4） | 3/4 候选槽仅由 conf0.5 支撑 → 升 human；006 ppe（conf0.9）仍 reentry；021/042 无候选但 ppe/reagent unable → `no_candidate_with_abstention` | 006 reagent → human；016 ppe → human；016 reagent → human；006 ppe 仍 reentry；021/042 → `no_candidate_with_abstention`；候选槽 1R/3H，0 clean no_candidate，4/4 帧人审/弃权 | **全部吻合** |
| A4 独立 B1f（8） | 13 槽 7R/6H；4 个 low_only 槽（ehs_003 spill、ehs_028 reagent、ehs_014 reagent、016 reagent）R→H；其余高置信 R 保留、原 human 保留；候选帧仍 8/8；有效人审帧 6→8 | 13 槽 → 3R/10H；4 个 low_only 槽全部 R→H；高置信 reentry 保留 3 个；原 human 6 个全保留、0 降级；候选帧 8/8；有效人审帧 8/8 | **全部吻合** |
| GLM B1f shadow（8） | 7 槽全 ≥0.7 → 无置信升级、候选决策不变（5H/2R）；唯一无候选帧 ehs_044 全 checked 但 guard needs_human+violations → guard-flagged 而非 clean | 7 槽保持 5H/2R，0 置信升级；ehs_044 → `no_candidate_guard_flagged`；clean no_candidate 0；gateway 可见人审帧 5→6，有效人审帧 6/8 | **全部吻合** |

### 4.2 clean v2 normal（4 帧；含 postmortem 已给出的 H1 预测）

- **预测**（`prompt_clean_v2_postmortem.md` §7.1 / task-63）：4 个候选槽中 3 个仅由 `conf=0.5` 对象支撑 → `human_review`；006 ppe 由 `o1 conf=0.9` 支撑 → 仍 `rule_reentry_required`；021/042 空候选但 `ppe_missing`/`reagent_management` 为 `unable_to_check` → `no_candidate_with_abstention` + 人审，不能当 clean normal。
- **实测逐槽**：
  - `commons_006`：`ppe_missing` 绑 `o1`（0.9）→ **保留 `rule_reentry_required`**；`reagent_management` 绑 `o3,o4`（0.5,0.5）→ **`human_review`**，reason `candidate_supported_only_by_low_confidence`。帧级因存在 human 候选 → `human_review_required=true`。
  - `commons_016`：`ppe_missing` 绑 `o4`（0.5）、`reagent_management` 绑 `o2`（0.5）→ **两者均 `human_review`**（同一 reason）；帧级 `human_review_required=true`。
  - `commons_021` / `commons_042`：无候选，unable 类均为 `["ppe_missing","reagent_management"]`（排序）→ **`no_candidate_with_abstention`**，`human_review_required=true`，`frame_reasons=["unable_to_check:ppe_missing,reagent_management"]`。
- **计数变化**：候选帧 **2/4 → 2/4**（未减少）；候选槽 **4 → 4**（`rule_reentry` 4/0/0 → 1/3/0 即 R/H/B）；低置信 only 槽 3（不变）；置信升级 **3**；原 human 保留 0；clean `no_candidate` **2→0**；`no_candidate_with_abstention` **0→2**；`human_review_required` 帧 **0/4 → 4/4**；`confirmed_findings` 0→0。
- **解读**：只是把 3 个不可靠的规则重入槽与 2 个静默弃权帧转成人审；**没有消除候选帧**（仍 2/4），006 ppe 仍是高置信候选/规则重入（用户 normal 定义 vs prompt 规则的政策冲突，不在本原型范围）；"0/4 全清"仍不成立。这是人审负担/审计可见性的变化，不是 FPR 或准确率改善。

### 4.3 A4 独立 B1f（8 帧：4 正例 + 4 正常）

- **before**：8/8 帧有候选、13 个候选槽 = 7R/6H；置信支撑 high 9、low_only 4。gateway 可见人审帧 6/8（ehs_014、ehs_044、006、016、021、042），其余 ehs_003、ehs_028 为全 reentry 帧。
- **4 个 low_only 槽全部由 R 升 H**（均原为 `rule_reentry_required`）：
  - `ehs_003` `spill_or_obstruction`：`o12` conf0.5 → human。
  - `ehs_028` `reagent_management`：`o4` conf0.5 → human；帧另有 `container_bulging` unable，`abstention_classes` 如实列出。
  - `ehs_014` `reagent_management`：`o2` conf0.5 → human；同帧 `food_or_drink`（`o5` 0.7）保持 reentry、`spill_or_obstruction`（`o10` 0.7，原 human `candidate_basis_missing`）保持 human。
  - `commons_016` `reagent_management`：`o2` conf0.5 → human；同帧 `spill_or_obstruction`（`o1` 0.7，原 human `candidate_basis_missing`）保持 human；`abstention_classes=["container_bulging","ppe_missing"]` 如实列出。
- **高置信保留**：`ehs_003` reagent（11 个绑定对象含 0.7/0.9，max 0.9；即使含两个 0.5，任一 ≥0.7 即保留）→ reentry；`ehs_014` food（`o5` 0.7）→ reentry；`commons_006` ppe（`o6` 0.9、`o12` 0.7）→ reentry。**原 human 6 个槽全保留**：`ehs_014` spill、`ehs_044` spill（3 个 0.7，`candidate_basis_missing`）、`commons_006` reagent（4 个 0.7，`candidate_basis_missing`）、`commons_016` spill、`commons_021` reagent（高置信，`candidate_basis_missing`）、`commons_042` reagent（高置信，`candidate_basis_missing`）。
- **计数变化**：候选帧 8→8；槽 13→13（7R/6H → **3R/10H**）；低置信升级 4（全部 low_only→human，无 fail-closed 升级）；human kept 6、human downgraded 0；reentry kept 3；人审 required 帧 **6→8**（新增 ehs_003、ehs_028）；after 帧决策全为 `human_review_required` 8/8；`no_candidate_with_abstention` 0（8/8 帧都有候选）；`abstention_classes` 在 2 个候选帧（ehs_028、commons_016）共列出 3 个 unable 类槽（不作为 clean/abstention 帧）；confirmed 0。
- **解读**：多出的人审来自 4 个低置信槽（其中 ehs_003、ehs_028 是整帧新增人审）；原 gateway 的 human 判定（basis missing）全部保留；A4 分歧槽在本次回放中未出现（gateway 调用只传单 guard、无 second guard，`a4_status` 全空；A4 保留规则见合成测试）。

### 4.4 GLM B1f shadow（8 帧：4 正例 + 4 正常）

- **before**：7/8 帧有候选、7 槽全为高置信（confs 0.7/0.9，low_only 0）= gateway 5H/2R；1/8 帧 ehs_044 无候选（guard ok、needs_human=true、violations `evidence_property_mismatch:3`、全部 7 类 `checked_not_found`、0 unable）→ gateway 原判 `no_candidate`、gateway 可见 human=0。gateway 可见人审帧 5/8（ehs_003、commons_006、commons_016、commons_021、commons_042）；guard flags 命中 3 帧（ehs_044、006、042），其中 006/042 已被 gateway 候选判 human，只有 ehs_044 被 `no_candidate` 静默放过。
- **置信门**：7 个候选全部至少一个绑定对象 ≥0.7（例如 ehs_028 reagent `[0.7,0.7]`、ehs_014 reagent `[0.7,0.7]` 均保留 `rule_reentry_required`；其余 5 个原 human 的 weak/basis missing 原因全保留）→ **0 个置信升级**，候选决策保持 5H/2R。
- **弃权/告警消费**：ehs_044 无 unable 类，不走 `no_candidate_with_abstention`；但 guard 明确 `needs_human_review=true` 且有 1 个活跃 violation（`evidence_property_mismatch:3`），原型返回 **`no_candidate_guard_flagged`** + `human_review_required=true`，`frame_reasons=["guard_needs_human_review","guard_violations:evidence_property_mismatch"]`，不再冒充 clean `no_candidate`。这是相对 lead 原始 Gate 2 字面口径（"全部 checked_not_found → no_candidate clean"）的**额外 fail-closed 收紧**，专为避免吞掉 guard 自身告警；回放中只命中 ehs_044 一帧。
- **计数变化**：候选帧 7→7；槽 7→7（2R/5H 不变）；low_only 0，升级 0；clean `no_candidate` 0；`no_candidate_guard_flagged` 0→1；`human_review_required` 帧：gateway 可见 5→6、有效（含 guard flag）6→6；after 帧决策 = `human_review_required` 5、`rule_reentry_required` 2（ehs_028、ehs_014）、`no_candidate_guard_flagged` 1（ehs_044）；abstention 帧 0；confirmed 0。
- **解读**：GLM B1f 的候选槽无需置信门；本原型在该数据上的唯一增量是把 ehs_044 的 guard 告警从静默 no_candidate 转成人审。注意 GLM 的 7 个候选里多个是 `candidate_basis_missing` human（如正例 ehs_003/016/021 的 reagent），本原型不改变它们；这不是"GLM 被修复"或"GLM 更准"的结论。

---

## 5. 逐帧 before / after

> 约定：`R`=`rule_reentry_required`，`H`=`human_review`，`B`=`blocked`；`[conf]` 为绑定对象 confidence（与 `bound_object_ids` 对齐，顺序同 guard `valid_object_ids`）；`high`=任一 ≥0.7，`low_only`=全部已知且 <0.7。`human_required` 的 before 为"gateway 可见人审或 guard needs_human"，after 为新原型字段。`confirmed` before/after 均 0。

### 5.1 clean v2 normal（4 帧；源 `prompt_clean_v2_normal_fp_pilot_work/raw_responses.json`）

| sample | 源 tokens p/c/t (reasoning) | ms | before：gateway 决策 / 候选槽（conf→decision） | after：frame / 候选槽（conf→decision, reason） | abstention_classes | human_required before→after | confirmed |
|---|---:|---:|---|---|---|---|---:|
| commons_006 | 1799/5357/7156 (4963) | 54916 | `candidates_processed`；ppe o1[0.9] high→R；reagent o3,o4[0.5,0.5] low_only→R | `human_review_required`；ppe [0.9]→**R（保留）**；reagent [0.5,0.5]→**H**（`candidate_supported_only_by_low_confidence`） | `[]` | false→**true** | 0 |
| commons_016 | 1804/3557/5361 (2840) | 37012 | `candidates_processed`；ppe o4[0.5]→R；reagent o2[0.5]→R | `human_review_required`；ppe [0.5]→**H**；reagent [0.5]→**H**（均 low-conf reason） | `[]` | false→**true** | 0 |
| commons_021 | 1802/3778/5580 (3334) | 39207 | `no_candidate`；gateway human=0；guard unable：ppe,reagent | **`no_candidate_with_abstention`**；无候选 | `["ppe_missing","reagent_management"]` | false→**true** | 0 |
| commons_042 | 1802/6653/8455 (6005) | 56426 | `no_candidate`；gateway human=0；guard unable：ppe,reagent | **`no_candidate_with_abstention`**；无候选 | `["ppe_missing","reagent_management"]` | false→**true** | 0 |

### 5.2 A4 独立 B1f（8 帧；源 `a4_independent_vision_dev_probe_work/raw_responses.json`）

| sample | group / reference（来源标签） | 源 tokens p/c/t (reasoning) | ms | before 候选槽（conf→decision） | after：frame / 候选槽（conf→decision） | abstention_classes | human_required before→after | confirmed |
|---|---|---|---:|---|---|---|---|---:|
| ehs_003_nefu_20240914_p03_004 | positive / reagent_management | 1366/3537/4903 (2745) | 30132 | reagent 11 objs [0.7,0.7,0.5,0.7,0.7,0.9,0.5,0.7,0.7,0.7,0.7] high→R；spill o12[0.5] low_only→R | `human_review_required`；reagent→**R（高置信保留）**；spill→**H（low-conf 升级）** | `[]` | false→**true** | 0 |
| ehs_028_nefu_20250929_p03_003 | positive / flammable_near_heat | 1369/2435/3804 (1995) | 25437 | reagent o4[0.5] low_only→R | `human_review_required`；reagent→**H（low-conf 升级）** | `["container_bulging"]` | false→**true** | 0 |
| ehs_014_nefu_20240914_p04_018 | positive / food_or_drink | 1366/3390/4756 (2698) | 33962 | reagent o2[0.5]→R；food o5[0.7] high→R；spill o10[0.7] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（low-conf 升级）**；food→**R（保留）**；spill→**H（原因保留）** | `[]` | true→true | 0 |
| ehs_044_bucea_2025_p06_022 | positive / spill_or_obstruction | 1378/4337/5715 (3874) | 46069 | spill o1,o2,o3[0.7,0.7,0.7] high→H（candidate_basis_missing） | `human_review_required`；spill→**H（原因保留）** | `[]` | true→true | 0 |
| commons_006 | normal / normal | 1361/3822/5183 (3102) | 38396 | ppe o6,o12[0.9,0.7] high→R；reagent o2–o5[0.7,0.7,0.7,0.7] high→H（candidate_basis_missing） | `human_review_required`；ppe→**R（保留）**；reagent→**H（原因保留）** | `[]` | true→true | 0 |
| commons_016 | normal / normal | 1366/2823/4189 (2140) | 29149 | reagent o2[0.5] low_only→R；spill o1[0.7] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（low-conf 升级）**；spill→**H（原因保留）** | `["container_bulging","ppe_missing"]` | true→true | 0 |
| commons_021 | normal / normal | 1364/4330/5694 (3709) | 42439 | reagent o3–o10 [0.7,0.7,0.7,0.7,0.9,0.9,0.9,0.9] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（原因保留）** | `[]` | true→true | 0 |
| commons_042 | normal / normal | 1364/3020/4384 (2395) | 29277 | reagent o2–o10 [0.9×8,0.7] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（原因保留）** | `[]` | true→true | 0 |

### 5.3 GLM B1f shadow（8 帧；源 `dev_prompt_guard_shadow_work/raw_responses.json`）

| sample | group / reference（来源标签） | 源 tokens p/c/t (reasoning) | ms | before：gateway 决策 / 候选槽（conf→decision） | after：frame / 候选槽（conf→decision） | abstention_classes | human_required before→after | confirmed |
|---|---|---|---:|---|---|---|---|---:|
| ehs_003_nefu_20240914_p03_004 | positive / reagent_management | 1363/688/2051 (n/a) | 9835 | `candidates_processed`；reagent 6 objs [0.9×6] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（原因保留）** | `[]` | true→true | 0 |
| ehs_028_nefu_20250929_p03_003 | positive / flammable_near_heat | 1267/294/1561 (n/a) | 4474 | `candidates_processed`；reagent o1,o2[0.7,0.7] high→R | `rule_reentry_required`；reagent→**R（保留）** | `[]` | false→false | 0 |
| ehs_014_nefu_20240914_p04_018 | positive / food_or_drink | 1339/293/1632 (n/a) | 4386 | `candidates_processed`；reagent o1,o2[0.7,0.7] high→R | `rule_reentry_required`；reagent→**R（保留）** | `[]` | false→false | 0 |
| ehs_044_bucea_2025_p06_022 | positive / spill_or_obstruction | 1303/367/1670 (n/a) | 6947 | `no_candidate`；gateway human=0；guard ok、needs_human=true、viol `evidence_property_mismatch:3`；全 7 类 checked_not_found；unable 0 | **`no_candidate_guard_flagged`**；无候选；`frame_reasons=["guard_needs_human_review","guard_violations:evidence_property_mismatch"]` | `[]` | true（guard flag，gateway 未显示）→**true** | 0 |
| commons_006 | normal / normal | 1375/461/1836 (n/a) | 10890 | `candidates_processed`；reagent o1–o4[0.9,0.7,0.9,0.9] high→H（weak_evidence 等；guard needs_human、viol） | `human_review_required`；reagent→**H（原 reasons 全保留）** | `[]` | true→true | 0 |
| commons_016 | normal / normal | 1393/346/1739 (n/a) | 6549 | `candidates_processed`；reagent o1,o2[0.9,0.9] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（原因保留）** | `[]` | true→true | 0 |
| commons_021 | normal / normal | 1339/532/1871 (n/a) | 11337 | `candidates_processed`；reagent o1–o5[0.9×5] high→H（candidate_basis_missing） | `human_review_required`；reagent→**H（原因保留）** | `[]` | true→true | 0 |
| commons_042 | normal / normal | 1339/460/1799 (n/a) | 7250 | `candidates_processed`；reagent o2–o4[0.9,0.9,0.9] high→H（weak_evidence 等；guard needs_human、viol） | `human_review_required`；reagent→**H（原 reasons 全保留）** | `[]` | true→true | 0 |

> B1f GLM 的 `reasoning_tokens` 源 usage 无该字段，记 `null`（不估算）；`tokens` 的 prompt/completion 含模型隐藏思考，本表只沿用源记录。A4 `reference` 为来源标签（非金标）；正例 `ehs_028` 的 reference 为 `flammable_near_heat`，与候选类型不同，仅列示不作准确率判断。

---

## 6. Counts（before → after）

| 指标 | clean v2 normal（4 帧） | A4 独立 B1f（8 帧） | GLM B1f shadow（8 帧） |
|---|---|---|---|
| guard ok 帧 | 4/4 | 8/8 | 8/8 |
| guard needs_human_review 帧 | 0 | 0 | 3（ehs_044、006、042；前后相同） |
| guard 有活跃 violation 帧 | 0 | 0 | 3（ehs_044: mismatch3；006: mismatch4+weak1；042: mismatch3+weak1） |
| gateway 帧决策 before | `candidates_processed` 2；`no_candidate` 2 | `candidates_processed` 8 | `candidates_processed` 7；`no_candidate` 1 |
| 候选帧 before → after | 2 → 2 | 8 → 8 | 7 → 7 |
| 候选槽 before → after | 4 → 4 | 13 → 13 | 7 → 7 |
| 候选决策 before（R/H/B） | 4 / 0 / 0 | 7 / 6 / 0 | 2 / 5 / 0 |
| 候选决策 after（R/H/B） | **1 / 3 / 0** | **3 / 10 / 0** | 2 / 5 / 0 |
| 置信支撑 high / low_only / no_valid / incomplete（after 槽） | 1 / 3 / 0 / 0 | 9 / 4 / 0 / 0 | 7 / 0 / 0 / 0 |
| low_only 槽（before→after） | 3→3 | 4→4 | 0→0 |
| 置信升级 R→H（低置信） | **3** | **4** | 0 |
| 其他 fail-closed R→H | 0 | 0 | 0 |
| 原 human 保留 / 降级 | 0 / 0 → 0 / 0 | 6 / 0 → 6 / 0 | 5 / 0 → 5 / 0 |
| 原 blocked 保留 / 降级 | 0 / 0 | 0 / 0 | 0 / 0 |
| R 保留 | 4 → 1 | 7 → 3 | 2 → 2 |
| gateway 可见人审帧（含 abstain/blocked 帧） | 0 → **4** | 6 → **8** | 5 → **6** |
| 有效人审 required 帧（含 guard flag） | 0 → **4** | 6 → **8** | 6 → 6 |
| after `frame_decision` | `human_review_required` 2；`no_candidate_with_abstention` 2 | `human_review_required` 8 | `human_review_required` 5；`rule_reentry_required` 2；`no_candidate_guard_flagged` 1 |
| clean `no_candidate` 帧（before→after） | 2* → **0**（*其中 2/2 是 unable 弃权缺口） | 0 → 0 | 1*（ehs_044，guard flagged）→ **0** |
| `no_candidate_with_abstention` 帧 | 0 → **2** | 0 → 0 | 0 → 0 |
| `no_candidate_guard_flagged` 帧 | 0 → 0 | 0 → 0 | 0 → **1**（ehs_044） |
| `abstain` / `blocked` 帧 | 0 / 0 | 0 / 0 | 0 / 0 |
| abstention_classes 列出帧 | 0 → 2（共 4 个类槽） | 2 → 2（共 3 个类槽：ehs_028 `container_bulging`；016 `container_bulging,ppe_missing`） | 0 → 0 |
| a4_divergence / a4_status 非空槽（before→after） | 0 → 0 | 0 → 0 | 0 → 0 |
| confirmed_findings（before→after） | 0 → **0** | 0 → **0** | 0 → **0** |
| confirmed=true / 禁止 decision 计数 | 0 / 0 | 0 / 0 | 0 / 0 |

> before 的"有效人审"口径见 §3；clean v2 before `human_review_required=0/4`（gateway 对 021/042 的 `no_candidate` human=0，且 guard needs_human 全 false）。GLM before "有效人审 6"含 ehs_044 的 guard flag，但 gateway 自身只可见 5 帧；after 才把 ehs_044 标为 `no_candidate_guard_flagged`。

---

## 7. 候选槽置信数 / 逐槽升级明细

### 7.1 汇总

| 数据集 | 候选槽 | high（任一 ≥0.7） | low_only（全部 <0.7） | 无有效对象 / 证据不完整 | low_only→human（升级） | low_only 但原已 human | R 保留 | 原 human 保留 | human→R 降级 | blocked 降级 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean v2 normal | 4 | 1 | 3 | 0 / 0 | **3** | 0 | 1 | 0 | 0 | 0 |
| A4 独立 B1f | 13 | 9 | 4 | 0 / 0 | **4** | 0 | 3 | 6 | 0 | 0 |
| GLM B1f shadow | 7 | 7 | 0 | 0 / 0 | **0** | 0 | 2 | 5 | 0 | 0 |
| **合计** | **24** | **17** | **7** | **0 / 0** | **7** | **0** | 6 | 11 | **0** | **0** |

### 7.2 全部 7 个 low_only 候选槽（逐槽）

| 数据集 | sample | risk_type | 绑定对象（id:conf） | conf 序列 | max | support | before→after | 追加 reason |
|---|---|---|---|---|---|---|---|---|
| clean v2 | commons_006 | reagent_management | o3:0.5, o4:0.5 | [0.5, 0.5] | 0.5 | low_only | R→**H** | `candidate_supported_only_by_low_confidence` |
| clean v2 | commons_016 | ppe_missing | o4:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |
| clean v2 | commons_016 | reagent_management | o2:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |
| A4 独立 | ehs_003 | spill_or_obstruction | o12:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |
| A4 独立 | ehs_028 | reagent_management | o4:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |
| A4 独立 | ehs_014 | reagent_management | o2:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |
| A4 独立 | commons_016 | reagent_management | o2:0.5 | [0.5] | 0.5 | low_only | R→**H** | 同上 |

- 7 个 low_only 槽全部来自 clean v2（3）与 A4 独立（4），均为原 `rule_reentry_required` → 全部升 `human_review`；GLM B1f 无 low_only 槽。
- **含低置信对象但仍保留 reentry 的槽**（任一高置信即足够，不要求全部高）：clean v2 commons_006 ppe（[0.9]）、A4 ehs_003 reagent（11 个含 [0.7,0.7,0.5,0.7,0.7,0.9,0.5,0.7,0.7,0.7,0.7]）——说明规则是"至少一个 ≥0.7 保原 decision"，不是"平均/全部高置信"。
- **高置信但原 gateway 已 human 的槽**（不被升级，原因保留）：A4 共 6 个（ehs_014 spill 0.7；ehs_044 spill 0.7×3；006 reagent 0.7×4；016 spill 0.7；021 reagent 0.7–0.9×8；042 reagent 0.9×8+0.7）；GLM 共 5 个（ehs_003 [0.9×6]；006 [0.9,0.7,0.9,0.9]；016 [0.9,0.9]；021 [0.9×5]；042 [0.9×3]）——均为 `candidate_basis_missing` / `weak_evidence` 等原因为 human，置信门不降级。
- 合成测试另外覆盖：无有效对象（`no_valid_objects`）、inventory 缺失/非数值（`evidence_incomplete`）、`blocked` 槽（低置信仍保持 blocked）、A4 `a4_status`/`a4_divergence` 保留、`confirmed`/`verdict` 禁止 decision 重写、gateway 缺失/禁用/不一致、guard 非 ok、gateway abstain/blocked 等路径。

---

## 8. Tokens / 延迟（沿用源 pilot JSON）

| 数据集 | 帧 | prompt_tokens | completion_tokens | reasoning_tokens | total_tokens | 延迟 min / mean / median / max（ms） | 来源 |
|---|---:|---:|---:|---:|---:|---|---|
| clean v2 normal | 4 | 7,207 | 19,345 | 17,142 | 26,552 | 37,012 / 46,890.25 / 47,061.5 / 56,426 | pilot JSON `samples[].usage`、`elapsed_ms` |
| A4 独立 B1f | 8 | 10,934 | 27,694 | 22,658 | 38,628 | 25,437 / 34,357.62 / 32,047.0 / 46,069 | pilot JSON |
| GLM B1f shadow | 8 | 10,718 | 3,441 | unavailable（源无该字段） | 14,159 | 4,386 / 7,708.5 / 7,098.5 / 11,337 | shadow JSON |
| **合计** | **20** | **28,859** | **50,480** | 39,800（仅 12 帧有值） | **79,339** | — | 无缺失 usage 帧（20/20） |

- 每帧 tokens/ms 已列于 §5 逐帧表。`frames_with_usage=20/20`；`source_meta_available` 全部 true。
- 口径说明：本报告 `median_ms` 用 `statistics.median`（真中位）；源 pilot 的 summary `elapsed_ms_median` 用 `sorted(ms)[len//2]`（n 偶数时为上中位）：clean 54,916、A4 33,962、GLM 7,250；两者只是中位口径不同，逐帧数值同源。clean v2 的 26,552 total（prompt 7,207 / completion 19,345 / reasoning 17,142）与 postmortem §6.1 复核一致；A4 38,628、GLM 14,159 与各自 summary 一致。
- 新门零 API、纯本地：上表是**源模型成本**，不是本原型的成本/收益；未测原型 CPU 开销（毫秒级、可忽略但未计）。

---

## 9. confirmed=0 与不变式（20/20 帧）

| 不变式 | 观测 | clean / A4 / GLM |
|---|---|---|
| `confirmed_findings == 0`（after） | 20/20 帧为 0；before gateway 同为 0 | 4/4、8/8、8/8 |
| 无 `confirmed=true` / `confirmed_emitted=true`（递归扫描 after） | 0 命中 | 0、0、0 |
| 无禁止候选 decision（confirmed/verdict 等） | 0 命中 | 0、0、0 |
| 输入未修改（`guard_result`、`gateway_result` deep-equal 快照） | 20/20 帧 true | 全部 true |
| `human_review` 未降级（human→reentry 等） | 0 次降级 | human kept 0、6、5；降级 0 |
| `blocked` 未降级 | 0 次降级 | 0、0、0 |
| `rule_reentry`→`human` 仅因新增门原因（低置信或 fail-closed） | 7/7 有新增 gate reason | clean 3、A4 4、GLM 0 |
| 脚本零网络、零文件写入 | `network_calls=0`、`files_written_by_script=0` | true |
| overall `all_invariants_hold` | **true** | — |

- 候选级 `confirmed` 恒为 `false`、`verification_required` 恒为 `true`；`rule_reentry_required` 仍只是"待规则重入/核实"，不是 finding；`human_review` 仍由下游/人审决定，不是确认。
- 输出 JSON 序列化检查：不含 `"confirmed": true`、不含 `"decision": "confirmed"`；`confirmed_findings` 仅以数值 `0` 出现。
- `before` 输入快照的 `gateway` 仍由现有 gateway 产生（`confirmed_findings=0`），脚本未改其任何字段；`after` 只读增强。

---

## 10. 测试与验证

- 新测试 `tests/test_abstention_confidence_gate.py`：**26 passed**（`pytest tests/test_abstention_confidence_gate.py -q`，约 0.23s）。
- 与现有 gateway/guard 测试合跑：`pytest tests/test_abstention_confidence_gate.py tests/test_fact_candidate_gateway.py tests/test_facts_v2_guard.py -q` → **69 passed**（0.27s；未改现有测试/源码）。该合跑在 `a4-union-review` 更新 `src/fact_candidate_gateway.py` 之后重新执行通过；现有 guard 源码 sha256_16=`f5bbb7e0b3535072`（未变）。
- `py_compile`：`src/abstention_confidence_gate.py`、`scripts/guard_abstention_replay.py`、新测试均 OK。
- 回放脚本两种模式均 exit 0：`--json` 输出 20 帧完整结构，`overall.frames=20`、`overall.all_invariants_hold=true`、`overall.confirmed_findings=0`；默认文本模式 318 行（逐帧 + counts + invariants）。
- 26 个合成测试覆盖（≥8 要求，实际 26）：
  1. 高置信保留 reentry（0.9）；
  2. 低置信 only（0.5/0.5）R→H + reason；
  3. 混合置信任一 ≥0.7 保留 + 0.7 边界 + 0.69 低 + 自定义阈值 0.8；
  4. 低置信已 human：保留 weak/a4/a4_status 全部原因，不降级；
  5. A4 分歧高置信保持 human（无低置信 reason）；A4 second-only 并集候选无主 guard 绑定 → human；
  6. 无有效对象 / 缺失或非数值 confidence → human + 对应 reason（不冒充 low_only）；
  7. 006-like 混合帧（1 保留 R + 1 升 H）；
  8. `candidate_confidence_evidence` 直接单测（去重、对齐、缺失、max/min）；
  9. 无候选 + 多 unable → `no_candidate_with_abstention` + 排序 + human true（gateway 缺失同样）；
  10. 全 checked 且无 flags → clean `no_candidate`（gateway 缺失同样）；
  11. 无候选全 checked 但 guard needs_human/violations → `no_candidate_guard_flagged`（不 clean）；
  12. unable + guard flags 同时 → 仍 abstention 且列出两因；
  13. candidate_objects 却无候选 / class_checks 缺失 → guard_flagged；
  14. guard 非 ok `abstain`（含无 gateway）；
  15. gateway 帧级 abstain/blocked 保留 fail-closed，候选不 reentry、不泄漏 confirmed；
  16. gateway None + 候选 → conservative human（不假设 reentry）；gateway 禁用/候选不一致 → 保守 human；
  17. 禁止 `confirmed`/`verdict` decision 重写 human + 标志 `confirmed_blocked_by_invariant`；递归/序列化无 confirmed 泄漏；
  18. 未知 gateway/候选 decision → fail-closed human；
  19. blocked 槽低/高置信均不降级；
  20. 候选帧 unable 仅列出不覆盖 Gate 1；
  21. 输入深拷贝不变 + 输出嵌套修改不回流入参/二次调用；
  22. 非法阈值（1.5/-0.1/True/"0.7"/None/NaN）ValueError；非 mapping guard → abstain；
  23. 必需顶层字段/确定性/不变式汇总。
- 未跑全仓 pytest（改动为纯新增模块 + 脚本，不触现有）；只跑相关三文件合跑 69 passed。

---

## 11. 能说 / 不能说 / 下一步

### 能说（回放证据）

- 在 3 份已有 dev/shadow raw 共 **20 帧**、零 API、只读条件下，原型按预测生效：clean v2 3 个 low_only 槽升 human、006 ppe 保留 reentry、021/042 成为 `no_candidate_with_abstention`；A4 4 个 low_only 槽升 human，高置信与原 human 保留；GLM 0 置信升级、ehs_044 guard-flagged。
- 全部 20 帧 `confirmed_findings=0`，无禁止 decision/`confirmed=true`，输入未被修改，human/blocked 零降级，所有 R→H 均带新增 gate reason（7 次升级全为 `candidate_supported_only_by_low_confidence`）。
- 置信/弃权证据可审计：每个候选有绑定对象 id、conf 序列、max、support 分类、low_only、before/after decision/reasons/a4_status；每帧 tokens/延迟沿用源，缺失标 null。
- 原 gateway 的 weak/a4/basis-missing human 决策全部保留；未改 gateway/guard/default/数据/blind。

### 不能说（明确禁区）

- **不能说** clean v2 候选帧或候选槽减少、FPR 降低、准确率/召回提升：候选帧 2/4→2/4、槽 4→4 未变；只是 3 槽升人审、2 帧上报弃权、人审 required 0→4。006 ppe 仍是 conf0.9 的 `rule_reentry_required`，其"用户 normal vs prompt 规则"的冲突仍未解决，仍可能被规则重入后当风险处理（需用户定义/政策澄清）。
- **不能说** 021/042 已被"核清"：它们只是 `unable_to_check` 被上报为 `no_candidate_with_abstention`，非 clean；0/4 帧真正 clean normal。A4 的 unable 类也只是在候选帧附带列出，不代表已核清。
- **不能说**低置信候选是假/误报：只是"不足以直接规则重入"，交人审；也不能说高置信候选为真/已确认。`rule_reentry_required` 不是 confirmed，`human_review` 不是结论。
- **不能说** A4/clean v2/GLM 之间谁更准/更安全，或正例召回不受影响：n=4/8/8、非盲、单次 temp0、来源标签非金标、正例覆盖不足；本原型未测正例召回/漏报；A4 与 GLM 的 `human_review_required=8/8` vs GLM 6/8 也不可解读为质量差异（候选构成/模型/provider 不同）。
- **不能说** GLM B1f 被修复或更优：GLM 7 个候选全高置信但其中 5 个 gateway 原本就是 basis-missing/weak human；本原型未消除其候选，只新增 ehs_044 guard-flagged 人审。
- **不能说** 把握/置信是概率：VLM 的 0.9/0.7/0.5 是自报锚点，阈值 0.7 未校准；`low_confidence_only` 是规则分类，不是统计置信区间。
- **不能说** tokens/延迟降低或增加：tokens/延迟是源模型成本，回放没有新 API 调用；本原型 CPU 开销未测（可忽略但未计）。
- **不能说**可外推到 blind_v1/blind_v2、真实域或生产；本回放是 shadow-only 建议，未改 gateway/default，不是验收。

### 下一步（不在本任务写入范围内，供 Lead 决定）

1. **评审/验收本原型**：是否接受 `no_candidate_guard_flagged` 这一 fail-closed 收紧（GLM ehs_044）；若需要严格保持 lead 原 Gate 2 字面（全 checked → no_candidate），需明确 guard needs_human/violations 在无候选帧的处置，否则会静默吞 ehs_044 的 guard 告警。
2. **若考虑 shadow 接入（另立任务/评审）**：仅把 `frame_decision=no_candidate_with_abstention` / `no_candidate_guard_flagged` 与 `human_review` 候选送入人审队列（A8/A5 shadow）；保持默认 OFF、不改 gateway、不写 finding、不碰 blind。当前未做任何接入。
3. **政策澄清**：006 ppe（conf0.9、课堂/手持试管是否算 ppe_missing）与 low-conf 候选的"真风险 vs 距离导致看不清"仍属用户风险定义；本原型只能把低置信候选从规则重入改为人审，不能判定其真假。
4. **扩样与正例**：若评估收益，需独立预注册、新帧/扩展正常样本、正例确认标签与双 arm；本报告 n=4/8/8 不作此依据。
5. 可能的小增强（未做）：将 `confidence_support=evidence_incomplete`/A4 union 路径的阈值策略做专门评审；为原型补 `no_candidate_guard_flagged` 的合成场景（已覆盖）与脚本自检断言（已含）。

---

## 12. 文件 / 复现 / 交接

| 文件（新增，未跟踪） | sha256_16 | 说明 |
|---|---|---|
| `src/abstention_confidence_gate.py` | `d15b89186b9118b5` | 纯函数原型 `apply_confidence_and_abstention` + `candidate_confidence_evidence`；shadow-only，零 API |
| `tests/test_abstention_confidence_gate.py` | `6f06ed33a0b05cec` | 26 个合成测试（Gate1/Gate2/fail-closed/不变式/输入隔离/泄漏） |
| `scripts/guard_abstention_replay.py` | `9631799ba31bee24` | 零 API 只读回放 3 份 raw；默认文本 / `--json`；不写文件 |
| `reports/fusion/guard_abstention_confidence_replay.md` | （本文件） | 预测 vs 实测、逐帧 before/after、counts、tokens/延迟、边界 |

复现命令（在 `D:\XHHinfo\projects\lab-safety-agent-v0.1`，Windows，UTF-8）：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_abstention_confidence_gate.py -q
.\.venv\Scripts\python.exe -m pytest tests/test_abstention_confidence_gate.py tests/test_fact_candidate_gateway.py tests/test_facts_v2_guard.py -q
.\.venv\Scripts\python.exe scripts/guard_abstention_replay.py            # 可读逐帧+counts
.\.venv\Scripts\python.exe scripts/guard_abstention_replay.py --json     # 完整机器可读
```

- 未 git commit/push；本任务只新增上述 4 文件（3 个代码/脚本 + 本报告），`git status --short` 中其他改动/未跟踪文件来自其他并发任务（包括队友 `a4-union-review` 对 `src/fact_candidate_gateway.py` 的修复），与本任务写入无关；本任务未改任何现有 tracked 文件。
- 交接：task-63 完成，可接活清单已在团队聊天室 `[完成] task-63` 同步；本报告的 before/after 结论以脚本重跑为准（raw/pilot 输入 sha 已在上方固定；gateway 最终 sha 见 §3）。

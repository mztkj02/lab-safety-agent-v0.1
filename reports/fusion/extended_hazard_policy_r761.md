# 扩展危害口径 r761：7 扩展风险类 + pure_obstruction 非 risk + 杂物除外（独立可调 shadow gate）

> 状态：**shadow-only / 独立扩展口径**。核心 7 类沿用 `config/risk_policy_r746.json` 与 `src/risk_policy_gate.py`，**未被本模块修改、复制或合并**；扩展 gate **未接入默认 pipeline**，不产生 confirmed finding，也不进入核心 7 类指标。本报告是策略口径映射与合成测试记录，**不是真实数据准确率、召回率或安全验收证明**。

- 用户依据：`reports/fusion/user_decisions_r761.md`（2026-12-20 03:02 +08:00 微信原话）
  - 第 1 条：“1.可以新增，不算risk吧” → 新增 `pure_obstruction` 类别，但 **不计 risk**（observation-only）。
  - 第 2 条：“2.扩吧，杂物除外” → 扩展 UPC 暴露风险类，**杂物/内务除外**；核心 7 类口径不动，扩展单独成可调 policy/gate。
- 产物：
  - `config/extended_hazards_r761.json`：用户可调 config profile（schema/version/user_decision/rules/excluded_categories/observation_only_categories/candidate_fields 文档）。
  - `src/extended_hazard_policy.py`：独立扩展 gate + 校验/哈希/不可变覆盖 API（不 import 核心 7 类模块）。
  - `tests/test_extended_hazard_policy.py`：合成测试（无图片、无 API、不改默认 pipeline）。
  - 本报告。
- 默认 policy hash（canonical sha256，仅有效口径）：`73874174df26f69d7f4a9208514e0d4fa6cb14726fa1a8b4e41279775da291e5`
- 合成测试：`109 passed`（`.\.venv\Scripts\python.exe -m pytest tests\test_extended_hazard_policy.py -q`）；不运行全仓 pytest（其他数据/管线不在本任务写范围，避免越权验证）。

## 1. 类别总表（用户 r761 决策）

| 类别 | 分组 | 是否 risk | decision | counts_as_risk | observation_only | reason（固定） |
|---|---|---|---|---|---|---|
| `power_strip_or_plug` | 扩展风险（7 类） | 是（可调 enabled） | `risk_candidate` / `suppressed` / `human_review` | 仅 risk 时 true | false | 依证据 |
| `cable_management` | 扩展风险 | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `chemical_container_storage` | 扩展风险 | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `oil_container_storage` | 扩展风险 | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `dirty_floor` | 扩展风险（用户扩类） | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `gas_cylinder_label_wear` | 扩展风险 | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `open_liquid_container` | 扩展风险 | 是 | 同上 | 仅 risk 时 true | false | 依证据 |
| `pure_obstruction` | 非风险观察（`observation_only_categories`） | **否（始终）** | **`observation`** | **false** | **true** | `pure_obstruction_not_risk_per_user_r761` |
| `clutter_or_housekeeping` | 明确除外（`excluded_categories`） | **否（始终）** | **`suppressed`** | **false** | false | `excluded_clutter_not_expanded_per_user_r761` |
| 未知/缺失/核心 7 类名误入扩展 gate | — | 否 | `human_review` | false | false | `unknown_or_missing_risk_type_fail_closed` |

- `pure_obstruction`：即使候选附带 `unsafe_condition/leaking/obvious_dirt` 等字段，或字段类型异常，仍恒为 `observation`、不计 risk、不计 confirmed；**不并入**核心 7 类 `spill_or_obstruction`（核心规则继续保守：液体 AND 明确阻挡）。
- `clutter_or_housekeeping`：在 config 的 `excluded_categories`；即使候选标记危害字段也恒为 `suppressed`、`counts_as_risk=false`、`excluded_category=true`，不纳入扩展风险指标。
- 两者 `user_editable=false`：变更需新的用户确认并另起版本；`validate_policy` 对 reason/flags 做强校验。

## 2. 7 扩展风险类的判定映射（保守默认字段；全部可调）

| 类别 | 目标可见字段（presence） | 明确危害字段（hazard，任一 true → risk） | 明确正常字段（normal，任一 true → suppressed） | 灰区/冲突 → human_review |
|---|---|---|---|---|
| `power_strip_or_plug` | `visible_power_strip` | `unsafe_condition`（总括）、`overloaded`（过载）、`damaged`（破损/烧焦）、`daisy_chained`（串接）、`overheating_or_burning_smell` | `properly_used`、`intact` | `partially_occluded`、`condition_unclear` |
| `cable_management` | `visible_cable` | `trip_hazard`（绊倒）、`damaged`（破损）、`unsafe_routing`（乱拉）、`crosses_walkway`（横跨走道） | `properly_routed`、`intact`、`secured_or_covered` | `partially_occluded`、`condition_unclear` |
| `chemical_container_storage` | `visible_chemical_container` | `improper_storage`（违规存放）、`exposed`（暴露）、`unlabeled`、`incompatible_storage`、`leaking` | `properly_stored`、`sealed`、`labeled`、`compatible_storage` | `partially_occluded`、`condition_unclear` |
| `oil_container_storage` | `visible_oil_container` | `improper_storage`、`leak_risk`（泄漏风险）、`leaking`、`uncontained`（无二次盛漏）、`near_heat_source` | `properly_stored`、`sealed`、`intact`、`secondary_containment` | `partially_occluded`、`condition_unclear` |
| `dirty_floor` | `floor_visible` | `obvious_dirt`（明显脏污）、`liquid_puddle`（积液/水洼）、`grease_or_oil_residue`、`debris_or_spill` | `clean`、`no_visible_contamination` | `slight_dust`（轻微浮尘）、`old_stain`（陈旧干渍）、`partially_occluded`、`condition_unclear` |
| `gas_cylinder_label_wear` | `visible_gas_cylinder` | `label_worn` / `label_wear`（磨损）、`label_missing`、`label_illegible`、`label_damaged`；或 `label_state ∈ {worn, missing, illegible, damaged}` | `label_intact`、`label_readable`；或 `label_state ∈ {intact, readable, legible}` | `label_partially_visible`、`condition_unclear`；或 `label_state ∈ {partially_visible, unclear, unknown}` 及任何未列枚举值 |
| `open_liquid_container` | `visible_liquid_container` | `open_container`（敞口）、`uncovered`（未覆盖）、`improper_storage`、`exposed_liquid`、`unsealed` | `properly_stored`、`sealed`、`covered`、`closed` | `partially_occluded`、`condition_unclear` |

- 所有字段均为可选；**缺证据 → `human_review`**（不自动判正常或风险）。字段文档（类型、含义、枚举值）在 config 各规则的 `params.candidate_fields`。
- `presence_fields`（如 `visible_power_strip`）只说明对象可见，**单独 true 不构成 risk，也不构成正常**（→ human_review）；显式 false 且无其它证据 → `suppressed`（`target_object_not_visible`）。
- 危害字段显式全为 false（已观察且无危害）→ `suppressed`（`explicit_no_hazard_observed:<fields>`），不视为 risk。
- 布尔字段仅接受 JSON true/false（缺省/null=未观察；字符串/数字等类型异常 → `human_review`，fail-closed）；state 枚举字段非字符串 → `human_review`。

### 判定优先级（`_eval_rule`，逐条落地）

1. 已知字段类型异常 → `human_review`（`malformed_evidence_field_type_fail_closed`）——即使另有危害 true。
2. 危害 true 且 normal true → `human_review`（`conflicting_hazard_and_normal_evidence`）。
3. presence 显式 false 且存在危害/normal 证据 → `human_review`（`conflicting_presence_and_condition_evidence`）。
4. 危害 true 且灰区 true → `human_review`（`hazard_evidence_with_unclear_or_gray_evidence`）。
5. 仅危害 true（无冲突/灰区）→ **`risk_candidate`**，`counts_as_risk=true`，reason `hazard_evidence_observed:<命中字段>`。
6. 仅灰区 true → `human_review`（`gray_or_unclear_evidence_requires_human_review:<命中>`）。
7. 仅 normal true → `suppressed`，reason `clear_normal_evidence:<命中字段>`。
8. 无危害/正常/灰区证据，presence 显式 false → `suppressed`（`target_object_not_visible`）。
9. 无上述命中，但至少一个已观察危害字段显式 false → `suppressed`（`explicit_no_hazard_observed:<fields>`）。
10. 其余（仅 presence true / 无字段 / 只给灰区 false 等）→ `human_review`（`missing_or_ambiguous_evidence_fail_closed` + `missing_fields:...`）。

> 设计取舍：normal 字段与 hazard 字段同时 true、hazard 与“看不清”同时 true 均保守降人审，不自动 risk；若用户希望“危害明确优先”，可通过覆盖 params/灰区字段调整（具体冲突优先级目前写死在 gate 中，见 §5 限制）。

## 3. API 与输出

```python
# 独立模块，不依赖核心 7 类
import sys; sys.path.insert(0, "src")
from extended_hazard_policy import (
    load_policy, validate_policy, effective_policy_hash, get_rule,
    update_rule, set_param, set_rule_enabled, save_policy,
    evaluate_candidate, evaluate_candidates,
)

policy = load_policy()                       # 默认读取 config/extended_hazards_r761.json 并校验
r = evaluate_candidate(policy, {"risk_type": "power_strip_or_plug",
                                "visible_power_strip": True, "unsafe_condition": True})
# r["decision"] == "risk_candidate"; r["counts_as_risk"] == True
r = evaluate_candidate(policy, {"risk_type": "pure_obstruction", "blocks_aisle_or_exit": True})
# r["decision"] == "observation"; r["counts_as_risk"] == False; r["observation_only"] == True
r = evaluate_candidate(policy, {"risk_type": "clutter_or_housekeeping"})
# r["decision"] == "suppressed"; r["counts_as_risk"] == False; r["excluded_category"] == True
batch = evaluate_candidates(policy, [cand1, cand2, ...])  # 可选 context
```

- 单候选返回键（全部恒存在）：`schema="extended-hazard-gate-v1"`、`risk_type`、`routed_risk_type`、`decision`（`risk_candidate|human_review|suppressed|observation`）、`counts_as_risk`、`observation_only`、`reasons`（list[str]）、`evidence_used`（候选字段深拷贝 + context 缺省补入，candidate 优先；不含 risk_type）、`missing_fields`、`policy_hash`、`policy_version="r761"`、`policy_revision`、`excluded_category`、`audit`、`shadow_only=true`、`extended_only=true`、`separate_from_core7=true`、`in_core7_metrics=false`、`auto_confirm_allowed=false`、`confirmed=false`、`confirmed_findings=0`；异常 fail-closed 时另有 `error`（截断 ≤200 字符）。
- `evaluate_candidates` 返回：`schema="extended-hazard-gate-v1-batch"`、`policy_hash`、`policy_version`、`policy_revision`、`n_candidates`、`summary`、`results`、`confirmed_findings=0`、`confirmed=false`、`auto_confirm_allowed=false`、`shadow_only=true`、`extended_only=true`、`separate_from_core7=true`、`in_core7_metrics=false`。
  - `summary`：`risk_candidate`、`human_review`、`suppressed`、`observation` 四类计数 + `n_candidates`、`counts_as_risk`、`observation_only`、`excluded_category`、`auto_confirm_allowed=false`。
- **永不 confirmed**：任何路径 `confirmed_findings=0`、`confirmed=false`、`auto_confirm_allowed=false`；`risk_candidate` 只是影子候选，不等于确认告警。
- **不 mutate 入参**：`evaluate_candidate(s)` / `set_param` / `update_rule` / `set_rule_enabled` / `get_rule` 均不修改传入的 policy/candidate/context（deepcopy + 合成测试断言）；context 以 `setdefault` 方式合并（候选显式字段优先），context 里的 `risk_type` 被忽略。
- **fail-closed**：未知/缺失 risk_type、核心 7 类名误入、非 mapping 候选/policy/context、policy 结构非法、规则字段重复/类型异常、gate 内异常 → `human_review`，`counts_as_risk=false`；不自动 risk、不自动正常、不自动确认。合法 policy 异常时 `policy_hash` 用有效投影计算；非法 policy 时为 `"invalid_policy"`。

## 4. 可调配置与覆盖（不可变 API）

- config 的 `all_user_tunable=true`，7 类规则 `user_editable=true`；候选字段文档在 `params.candidate_fields`，有效判定参数为 `presence_fields` / `hazard_fields` / `normal_fields` / `gray_fields` / `state_fields`。
- `set_param(policy, risk_type, param, value)` / `update_rule(policy, risk_type, {param: value}, ...)`：
  - 只接受已有 param 名（`presence_fields, hazard_fields, normal_fields, gray_fields, state_fields, candidate_fields`）；未知参数、非法值/重复项/互斥重叠 → `PolicyValidationError`，入参不变。
  - 成功返回**新**且已校验 policy：rule `user_modified=true`、rule `revision+1`、top-level `revision = 各 rule revision 之和`、top-level `user_modified=true`、`updated_by`（默认 `user-wechat`）与 `updated_at` 更新；入参不被修改。
- `set_rule_enabled(policy, risk_type, enabled)`：关闭某扩展风险类 → 该类的危害证据返回 `suppressed`（`rule_disabled_by_policy`，`counts_as_risk=false`、`observation_only=false`），不删除规则；重新 enable 可恢复。`risk=true` 不可改（category 归属不变）。
- `effective_policy_hash(policy)`：canonical JSON（sort_keys、无多余空白、UTF-8）sha256；只覆盖 `schema/version/all_user_tunable`、各 rule 的 `risk/enabled/user_editable` + 五个有效判定参数、`excluded_categories` 与 `observation_only_categories` 的语义字段。**不含**时间戳、`updated_by`、`revision`、`user_modified`、notes、summary、`candidate_fields` 文档；改任一有效参数或 enabled 会改变 hash（合成测试覆盖）。每个结果带 `policy_hash` 供审计。
- `save_policy(policy, path)` 可另存新版本；本任务未改仓库默认 config/旧数据（保持 revision 0，user_modified false）。
- 示例：`set_param(policy, "dirty_floor", "gray_fields", ["old_stain","partially_occluded","condition_unclear"])` 后再把 `slight_dust` 加入 `hazard_fields` → 原来 `slight_dust:true` 为 `human_review`，调整后为 `risk_candidate`，原 policy 与 hash 不变（测试 `test_policy_tunable_reclassify_gray_field_to_hazard`）。

## 5. 限制与未决（务必如实转述）

1. **不是核心 7 类的一部分**：核心 7 类口径、`config/risk_policy_r746.json`、`src/risk_policy_gate.py`、默认 pipeline、blind/旧标签/旧报告均未改；扩展结果 `in_core7_metrics=false`，**不得**混入核心 7 类验收数或宣称已接入自动告警。orchestrator 如需使用，须显式调用本模块并单独统计。
2. **未做真实数据验证**：本任务零 API、零真实图片/事件；测试为合成候选。未证明视觉提取能产出这些字段，也没有任何准确率/召回率/误报率结论。
3. **候选字段与阈值属保守默认**：用户只确认类别归属（7 类 + pure 非 risk + 杂物除外），未逐项确认字段名、正常/灰区口径（config `param_sources` 标 `default_assumption_r761`）；可按需覆盖。字段抽取（从 Kimi 事实/检测框/OCR 到布尔与枚举字段）不在本模块范围，需要适配层。
4. **与核心 7 类的边界**：如 `dirty_floor` 的积液/泄漏与核心 `spill_or_obstruction`、`chemical_container_storage` 与 `reagent_management`/`container_bulging`、`power_strip_or_plug` 与热源/易燃物可能语义相邻；本模块**不做跨 policy 仲裁或互斥去重**，仅拒收核心 7 类名（`spill_or_obstruction` 等误入 → `human_review`）。调用方需决定路由/口径或后续整合。
5. **冲突优先级固定**：hazard+normal、hazard+灰区、presence=false+条件证据都降 `human_review` 是保守实现；可通过调整字段归属规避，但无法仅靠 params 把“危害优先”改成自动 risk（需改 gate 代码并另测）。
6. **pure_obstruction 与 clutter 不可调**：按用户 r761 固化；若后续用户改口，需新版本 config + 新用户决策依据，不应直接覆盖 r761。
7. **压测边界**：`evaluate_candidates` 期望可迭代的候选序列（list/tuple 推荐）；`risk_type` 非字符串会按 `str()` 处理成未知类型 → human_review；候选字段深拷贝假定为可 JSON/深拷贝的普通数据。未做并发/大吞吐基准。
8. **报告与 config 的 hash**：`source_report` 即本文件；测试断言该文件与 `user_decisions_r761.md` 存在。测试通过 `.venv\Scripts\python.exe`（含 pytest）运行；系统默认 `python` 无 pytest。

## 6. 合成测试覆盖（109 用例）

命令：`.\.venv\Scripts\python.exe -m pytest tests\test_extended_hazard_policy.py -q` → **109 passed**。

- config 结构/用户决策引用/7 类精确成员/候选字段文档一致性/与核心 7 类完全不相交（读 `config/risk_policy_r746.json` 只读校验，不改）。
- 每扩展类：正例（risk）、明确正常（suppressed）、缺证据/仅目标可见（human）、全部危害字段显式 false（suppressed）、对象不可见（suppressed）、额外危害字段变体（risk）。
- 脏地面灰区（`slight_dust/old_stain/partially_occluded/condition_unclear` → human）；气瓶 `label_state` 11 种取值映射 + 5 个布尔标签字段 + 部分可见/可读；敞口液体 4 个正常变体；冲突证据 4 种 → human。
- `pure_obstruction` 5 组载荷恒为 observation/非 risk/observation_only；`clutter_or_housekeeping` 4 组载荷恒为 suppressed/非 risk/除外；未知/缺失/核心 7 类名共 8 种 → human_review。
- context 合并与候选优先；字段类型异常 5 组 → human；非法 policy/非 mapping 候选/context → fail-closed。
- 可调性：灰区改危害、normal 缩窄、state 枚举重映射、禁用/重启用规则、非法覆盖拒绝且不 mutate、get_rule 深拷贝、hash 仅随有效口径变化、保存/重载往返。
- 不 mutate policy/candidate/context；所有结果/batch `confirmed_findings=0` 与不变式；batch summary 精确计数、pure/clutter 永不计 risk/confirmed、空 batch、`save_policy` 往返。

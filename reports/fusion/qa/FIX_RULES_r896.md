# FIX_RULES_r896 — RULES-01/02 + POLICY-01/02 修复报告

- 修复人：`audit-rules`（子 agent；不 commit、不重启、不删数据、不打印 key、未联网调模型）
- 时间：2026-12-21（Asia/Shanghai）
- 范围：`src/risk_rules.py`、`src/risk_policy_gate.py`（`src/risk_policy_profile.py` 本修复未改）、新增 `tests/test_fix_rules_r896.py`
- 原始 pytest 输出：`reports/fusion/qa/fix_rules_r896_pytest.txt`

## 1. 修复清单

| ID | 改法（最小） | 代码锚点 | 回归测试 | 修前→修后 |
|---|---|---|---|---|
| RULES-01 | 试剂多候选选主结论从 `max(SEVERITY_RANK)` 改为 `min(...)`（high=0 才是最高） | `src/risk_rules.py:1675` | `test_rules01_multiple_confirmed_reagent_candidates_pick_high_severity` | 三条 confirmed 时曾输出 `RR-REAGENT-LABEL-001 medium` → 现 `RR-REAGENT-OPEN-001 high`，三条 `matched_rule_ids` 保留 |
| RULES-02 | 新增 `_NEGATED_FLAME_RE` / `_without_negated_flame_cues`，`_is_heat` 与 `_heat_active` 在正向词匹配前剔除“无明火/没有明火/无火焰/没有火焰”；电热板“无明火”仍按热源但 active 为未知 | `src/risk_rules.py:399-445` | `test_rules02_negated_flame_text_is_not_a_heat_source`（4 个参数化）、`test_rules02_heat_source_with_negated_open_flame_is_not_auto_active`、`test_rules02_affirmative_flame_is_still_a_heat_source` | 曾把烧杯“旁边无明火”+纸巾10cm 报 `RR-FLAMMABLE-HEAT-001 confirmed high` → 现无 confirmed；肯定句“正在燃烧，明火可见”仍正常 |
| POLICY-01 | 给 gate 的 7 个 evaluator 补齐 26 个此前未消费（或不可达）的决策参数分支 | `src/risk_policy_gate.py:82-370`（详见 §2） | `test_policy01_each_decision_param_has_a_real_effect`（26 个参数逐一断言 default→changed decision 翻转 + policy_hash 变化）；`test_policy01_every_profile_param_except_schema_constant_is_read_by_gate` | 修前 26 个参数分别 26×failed；修后逐个参数均有真实决策影响 |
| POLICY-02 | 新增 `_policy_decision()`：`risk→risk_candidate`、`normal→suppressed`、`human_review→human_review`；替换 3 个 `HUMAN if pol=="human_review" else SUPPRESSED` 及同类分支 | `src/risk_policy_gate.py:82-93, 143-153, 240-243, 273-280, 335-340` | `test_policy02_decision_policy_values_are_honored`、`test_policy02_normal_value_suppresses` | 修前枚举 `risk` 被当 `SUPPRESSED` → 现返回 `risk_candidate`；`normal` 仍 suppressed、`human_review` 仍人审 |
| POLICY-02 同类补齐 | `case_006` 的 `risk`/`human_review` 也不再落入普通 PPE 流程；`case_006` 早返回按枚举翻译 | `src/risk_policy_gate.py:99-104` | `test_policy02_*[ppe_missing.case_006]` | `case_006=True` 时 `normal→suppressed`、`risk→risk_candidate`、`human_review→human_review`，既有 normal 用例不变 |

修复前首轮（未改源码、只加新测试）运行 `tests/test_fix_rules_r896.py`：**43 failed, 10 passed in 0.30s**（当时尚未把 case_006 枚举用例加进参数化）；改完源码后 **56 passed in 0.75s**。

## 2. POLICY-01 具体接线（41 个参数 → 41 个均有真实消费者）

`configurable` 是 `validate_policy` 强制为 true 的 schema 常量（`set_param(..., False)` 会直接 PolicyValidationError），不是运行时旋钮，故不在 gate 的决策分支里；其余 **40 个** 参数全部被 gate 读取或验证。此前无消费者 / 不可达的 26 个按 r746 文档口径逐项落下：

- **reagent_management（1）**
  - `clearly_visible_unlabeled_bottle_in_cabinet`：柜内清晰可见、label_state ∈ defects 时，true→`RISK`；false→`HUMAN`（不静默确认，也不直接 suppress），不再无条件 RISK。
- **flammable_near_heat（7）**
  - `active_option`：`"A"` 忽略余热窗口（仅当前 active）；`"B"` 保留 `residual_heat + window` 行为。`used` 审计中带 active_option。
  - `require_active_heat_source`：判断移到 active==False 的提前 return **之前**；false 时即使 heat_active=False/None 仍继续判余火候选（修掉原分支“在 return 后永远到不了”）。
  - `require_distinct_identifiable_flammable`：false 时不再强制 distinct_flammable/identity。
  - `require_same_bench`：false 时跳过 same_bench=False 的 suppress 和 None 的 human。
  - `require_no_barrier`：false 时跳过 no_barrier=False 的 suppress 和 None 的 human。
  - `unknown_liquid_counts_as_flammable`：true 时 `unknown_liquid=True` 不再直接 suppress（`distinct_flammable` 为 None/False 也可继续）。
  - `heat_source_only_counts`：true 时允许 `distinct_flammable=False` 的“仅热源”候选继续（默认仍与原逻辑一致）。
- **spill_or_obstruction（5）**
  - `visible_liquid_or_leak_counts`：false 时可见液体不计入 `liquid`（原 liquid-only/block-only 分支照旧，所以只液体→human、纯阻塞→human）。
  - `blocks_aisle_or_exit_counts`：false 时 block 不计入。
  - `bio_cabinet_brown_residue_policy`：`bio_cabinet_brown_residue=True` 改用**本参数**走 `_policy_decision`（此前总错用 `old_stain_policy`）。
  - `reflection_shadow_texture_counts`：读取候选 `reflection_shadow_texture`；false（默认）→`SUPPRESSED`，true→按 liquid 继续判。
  - `liquid_contained_in_tray_counts`：读取候选 `liquid_contained_in_tray`；false（默认）→`SUPPRESSED`，true→按 liquid 继续判。
- **packaging_damage（6）**
  - `rupture_required`：false 时不再要求 rupture=True。
  - `barrier_breach_or_content_exposed_required`：false 时不再要求 breach/exposed。
  - `crease_counts`、`stale_counts`、`label_damage_only_counts`、`exterior_box_only_counts`：各自的候选 flag 为 True 时，param=False→`SUPPRESSED`（排除），param=True→作为 counted damage 返回 `RISK`；不再固定视为排除。
- **container_bulging（7）**
  - `applies_to`：读取候选 `container_kind`/`container_type`（兼容 `reagent_container`、`reagent_or_chemical_container`、`sealed_package` 布尔）；`reagent_or_chemical_containers_only` / `sealed_packages_only` 下类别不符→`SUPPRESSED`，类别未知→`HUMAN`（fail-closed）；默认 any 行为不变。
  - `obvious_bulge_counts`、`severe_deformation_counts`：false 时不再算 risk。
  - `slight_dent_counts`、`natural_wrinkle_counts`：true 时轻微凹陷/自然褶皱升为 `RISK`（原恒 `SUPPRESSED`）。
  - `commons035_frame_policy`：读取候选 `commons035_frame=True` 时按枚举决定整帧（默认 human_review→HUMAN；risk→RISK；normal→SUPPRESSED）。
  - `unclear_or_occluded_policy`：`occluded=True` 时走 `_policy_decision`（默认 HUMAN）。
- **新增候选字段约定（调用方须知）**：`container_kind` / `container_type`（或 `reagent_container` / `reagent_or_chemical_container` / `sealed_package`）、`commons035_frame`、`reflection_shadow_texture`、`liquid_contained_in_tray`。这些分支此前 gate 没有对应输入，本次按 r746 文档引入并在回归测试中固定；若上游 orchestrator 不填，相关参数会落到 `HUMAN`/默认分支（不会误确认）。

## 3. 回归结果

原始输出见 `reports/fusion/qa/fix_rules_r896_pytest.txt`：

| 套件 | 结果 |
|---|---|
| 新回归 `tests/test_fix_rules_r896.py`（修前首轮） | 43 failed, 10 passed in 0.30s |
| 新回归 `tests/test_fix_rules_r896.py`（修后，含后加 case_006） | **56 passed in 0.75s** |
| 之前 391 个：test_risk_rules + test_risk_policy_profile + test_risk_policy_gate + test_risk_rules_integration | **391 passed in 2.72s** |
| 上述 391 + 新回归 | **447 passed in 2.87s** |
| 额外 17 个依赖套件（active_evidence / autonomous_risk_orchestrator / autonomous_risk_shadow / chemeq25 / crop_ocr_reentry / events / extended_hazard / facts_v2 / heat_activity / lab_memory / orchestrator_cacheguard_r895 / reviewloop_fix_r841 / risk_registry / router_fallback / second_opinion_facts_bridge / sensor_fusion / shadow_evidence_store） | **394 passed in 6.94s** |

默认行为未变：391 个既有测试与额外 394 个依赖测试全绿；所有新参数分支只在非默认覆盖时改变决策，旧有 `qualified`/`invalid`/`malformed`/`shadow_only` 断言保留。

## 4. 边界 / 未做

- 未改 `src/risk_policy_profile.py`（POLICY-01/02 的问题在未被 gate 消费/枚举处理，profile 的 schema 与校验本身保持原样）。
- 未改 `app/`、`ui/`、`src/agents.py`；未 commit、未重启服务、未删数据。
- 本次是对 r746 文档口径的保守实现：`heat_source_only_counts` 与 `require_distinct_identifiable_flammable` 在合成候选上语义有交集（都放宽 distinct 要求），以候选 `distinct_flammable=False` + 对应 param=true 验证；后续若接真实 orchestrator，应由候选生成方明确这两个字段的来源，并补端到端影子验收测试。
- 没有触碰准确率/benchmark；修复范围仅限上表。

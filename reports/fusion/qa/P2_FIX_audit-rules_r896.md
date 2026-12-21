# P2_FIX_audit-rules_r896 — audit-rules 11 条逐条处置

- 处置人：`audit-rules`；时间：2026-12-22；不 commit、不重启、不删数据、未设 `PYTHONIOENCODING`。
- 来源：`reports/fusion/qa/P2_TRIAGE_r896.md:349-362`（`## audit-rules — 11 条`）
- 写范围：`src/risk_rules.py`、`src/risk_policy_profile.py`、新增 `tests/test_p2_rules_r896.py`；并更新 `tests/test_risk_rules.py` 一条过时参数化期望。**未改** `src/agents.py`、`src/pipeline.py`、`app/server.py`、`ui/`、`src/risk_policy_gate.py`。
- 状态明细：`reports/fusion/qa/p2_status_audit-rules.json`；原始输出：`reports/fusion/qa/p2_tests_audit-rules.txt`。

## 0. 汇总

| 状态 | 数 | ID |
|---|---:|---|
| fixed | 9 | RULES-03, 04, 05, 06, 07, 08, 10; POLICY-03（§5 限定范围 8 wired / 33 shadow-only）, POLICY-04 |
| already_fixed | 1 | RULES-09（audit-pipeline 按方案②废弃旧 local/cloud 接口，外部解决，见 §2/§4） |
| handoff | 0 | —（POLICY-03 于 §5 收尾为 fixed；§4 的 partial 是历史） |
| wontfix | 1 | POLICY-05（r746 文档明定“来源=初始来源”，非缺陷） |
| 合计 | **11** | 0 条静默丢弃 |

## 1. 已修项（9 条 fixed，均先红测试后最小修；POLICY-03 见 §5）

### R896-RULES-03 — fixed
- 位置：`src/risk_rules.py:734,749-757`（共用 `_merge_reagent_check_rows`；`_link_ocr` 先在 :606-607 写入 OCR 文本）。
- 改法：合并 `label_row` 前保存 target 已有的可读 OCR `label_text`；`label_row.label_text` 空/不可读时不覆盖 OCR 正文；`positive` 判定纳入 OCR 可读文本。OCR 可读文本 + precheck `missing/illegible` → `label_status=conflict`，走 `_reagent_rule` 的 conflict 分支输出 uncertain。
- 红→绿：`tests/test_p2_rules_r896.py::test_rules03_ocr_readable_label_conflicts_with_missing_precheck`（修前 confirmed medium；修后 uncertain，uncertainty 含“冲突”）。

### R896-RULES-04 — fixed
- 位置：`src/risk_rules.py:1028-1032`。
- 改法：`_distance_verified()` 只要行里存在 `distance_verified` 就严格按 `is True`，不满足即 False；仅字段缺省时才用 `_source(row) in TRUSTED_DISTANCE_SOURCES`。
- 红→绿：`test_rules04_explicit_distance_verified_false_overrides_source`（`distance_verified=False, source=manual`：修前 confirmed high → 修后 uncertain“缺少可靠…”）。

### R896-RULES-05 — fixed（附一条子例复核撤回）
- 位置：`src/risk_rules.py:1995-1996`（包装）、`:2125-2134`（洒漏）、`:703-726,1901-1906`（多行状态冲突）。
- 改法：
  - `packaging_intact=True` 且 `contents_exposed`/`sterile_barrier_broken`=True → `uncertain`（原 rejected“包装完整”）。
  - `reflection_only=True` 且 `liquid_visible=True` 或 `bounded=True` → `uncertain`（原 rejected“反光”）。
  - `liquid_visible=False` 且 `bounded=True` → `uncertain`（原 rejected“看不到液体”）。
  - 同一容器多条 `reagent_checks` 对同一 `open/sealed/container_state` 取值不同 → `reagent_open_state_conflict`，`RR-REAGENT-OPEN-001` 输出 uncertain（原后写赢）。
- 红→绿（5 个新测试，其中 4 个属于本条）：
  - `test_rules05_package_intact_vs_content_exposed_is_uncertain`
  - `test_rules05_reflection_only_vs_visible_bounded_liquid_is_uncertain`
  - `test_rules05_liquid_invisible_vs_bounded_is_uncertain`
  - `test_rules05_conflicting_multirow_open_state_is_uncertain`
- 旧测试调整：`tests/test_risk_rules.py:438-446` 原 `parametrize` 把 `{"reflection_only": True}` + `liquid_visible=True,bounded=True` 期待为 rejected。这与“矛盾→uncertain”的契约相反，已把该参数从旧的 rejected 用例移出，改在新回归中断言 uncertain；`appearance=shadow/floor_texture` 仍 rejected。因此旧的 4 个套件由 391 → 390（减 1 个过时参数化条目），总数见 §3。
- **子例复核撤回**：单行 `open=False & sealed=False` 不再按矛盾修（原审计把它列为子例）。现有 `tests/test_risk_rules.py::test_material_evidence_marks_small_glass_cup_for_open_reagent_rule` 明确定义 `sealed=False` = 未封即敞口；`open=False` 只是“未掀盖”字段，不必然等于拧紧密封。因此只对**同一 state 键多行取值冲突**新增 uncertain；不改变 open/sealed 既有语义。

### R896-RULES-06 — fixed
- 位置：`src/risk_rules.py:703-776,779-805,808-857`。
- 改法：抽出 `_merge_reagent_check_rows()`，attached 与 orphan 两条路共用：合并全部 state 行；按 `(label_check_complete, label_region_visible, confidence)` 选 `label_row`；检测多行状态冲突；合并 label 字段并保留可读 OCR 文本。`_adopt_orphan_reagent_checks()` 先合并 group、再用合并后的 `source/placement` 做信任及 placement 判断（不再由 group[0] 定一切）。
- 红→绿：
  - `test_rules06_orphan_group_uses_complete_row_not_only_first`（原本只有首行 complete=False → uncertain；现 confirmed）。
  - `test_rules06_orphan_placement_from_later_row_is_not_dropped`（原本 late row 才有 placement → 无 finding；现 confirmed）。

### R896-RULES-07 — fixed
- 位置：`src/risk_rules.py:156-160`（`RR-PPE-MISSING-001` 的 `RULE_CARDS`）。
- 改法：按实现与既有测试（`test_ppe_missing_confirmed_with_severity`、`test_chemical_task_type_escalates_goggles_only_to_high`、`test_lab_coat_missing_without_chemical_task_confirmed`）重写 trigger/exclusions：实验区内仅护目镜缺失=warning low；实验区内**仅实验服缺失=confirmed medium 且不要求化学操作上下文**；active_chemical 下缺失护目镜/手套=high；明确非化学上下文仅手套缺失 rejected；上下文未知时不确认。
- 红→绿：`test_rules07_rule_card_matches_ppe_behavior`（修前卡片含“手套/实验服缺失要求化学操作上下文”；修后与实现一致）。未改 `_ppe_rule` 行为。

### R896-RULES-08 — fixed
- 位置：`src/risk_rules.py:2079-2081`。
- 改法：障碍物 `object_text` 取键由 `(id, kind, evidence)` 扩为 `(id, kind, name, evidence, observation)`，与 liquid 分支 `solid_text` 口径一致；object_cues 命中后照旧走路径上下文与专项预检 corroboration。
- 红→绿：`test_rules08_obstruction_generic_kind_with_name_box_is_confirmed`（修前 rejected“观测对象不属于纸箱…” → 修后 confirmed high）。

### R896-RULES-10 — fixed
- 位置：`src/risk_rules.py:1513-1539`（`_ppe_rows` 尾部）。
- 改法：合并 `ppe_checks` 与 `ppe_precheck.people` 后按 `person_id`（或 `id`）去重；无 id 时按整行 payload 去重（保留先出现的 ppe_checks 行）。
- 红→绿：`test_rules10_duplicate_person_in_both_ppe_structures_is_counted_once`（修前 2 条 confirmed：第 1 人/第 2 人 → 修后 1 条，location=第 1 人）。

### R896-POLICY-04 — fixed
- 位置：`src/risk_policy_profile.py:562-596`（`save_policy`）；新增 import `shutil`/`tempfile`。
- 改法：改为同目录 `mkstemp` → write + flush + `os.fsync` → 若目标存在先 `shutil.copy2` 到 `<name>.bak` → `os.replace`；异常时 finally 清理临时文件，旧目标保持。仍先 `validate_policy`；CLI `--out` 复用该函数。
- 红→绿：
  - `test_policy04_save_policy_atomic_on_replace_failure`（修前未触发 os.replace → DID NOT RAISE；修后 OSError 时旧文件原样保留）。
  - `test_policy04_save_policy_backs_up_existing_file_before_overwrite`（修前无 .bak；修后 .bak == 首份 profile）。

## 2. 外部解决 / handoff / wontfix（不静默丢）

### R896-RULES-09 — 已由 audit-pipeline 外部解决（原 handoff）
- 问题仍在：`src/pipeline.py:418-422` 仅在 `perception.get("arbitration")` 是 dict 时调用 `arbitrate_findings`；当前 `src/agents.py:1241-1252` 的 `output` 只有 `scene_description/facts/findings/rule_findings/model_findings/tool_requests`，没有 `arbitration`；全库 `src/*.py` 搜索也没有生产者给 `perception["arbitration"]` 赋值。
- 为什么不在本轮改：修复必须动 `src/agents.py`/`src/pipeline.py`（本轮写范围外）。
- handoff 草图：`PerceptionAgent` 输出添加 `arbitration={"local": rule_findings, "cloud": model_findings, "review": ...}`（或由上层调度注入）；pipeline 现有消费端已可用；补一条 pipeline 端到端测试断言 trace 含调度仲裁及 `finding.arbitration.selected_source` 合法。若产品决定只做 shadow/不做，应另由 owner 清理 pipeline 死分支并标 deprecated。JSON 中附同内容。
- **后续（已由 audit-pipeline 解决，本项改记 already_fixed）**：`p2-handoff-rules09` 按方案②废弃旧 local/cloud 接口：删除 pipeline/agents 中从未执行的调用分支、`arbitrate_findings` import，docs §3 标 DEPRECATED；4 条回归，24 文件 629 passed。证据：`P2_FIX_audit-pipeline_r896.md §9`、`p2_status_audit-pipeline.json` item `RULES-09`（status=fixed）。本文件未自行改该代码。

### R896-POLICY-03 — handoff → server/UI（第二轮已部分接默认阈值，见 §4）
- 问题仍在：默认 `src/pipeline.py:395,502` 直接 `evaluate_risk(facts)`，不读取 profile；`src/risk_policy_profile.py:400-402` 的 `validate_policy` 还强制 `wired_into_default_pipeline is False`；`app/server.py` 与 `ui/` 搜索 `risk_policy_profile|risk_policy_r746` 零引用。即 CLI 可改 profile、hash 会变，但默认主分析完全不变、产品无入口。
- 为什么不在本轮改：需要 pipeline/agents 接 effective params 与阈值、server 加 endpoint、ui 加入口；或产品明确“仅 shadow-only”并下架“全部可调”的对外承诺（同时改 validator 的 wired 约束）。本轮未改这些 owner 的文件。
- handoff 草图：pipeline 的 evaluate_risk 接收可选 policy / 从 profile 取 `same_bench_max_distance_cm` 等；server 增 GET/PUT `/api/risk-policy` 并 validate；UI 显示 effective hash、wired 状态；README/UI 明确边界。若维持现状，应由 docs/UI owner 明确标注。
- **第二轮进展（2026-12-22）**：见 §4。已把 `same_bench_max_distance_cm` 接入默认 `evaluate_risk`（默认行为 50cm 不变；非法 profile fail-closed），状态 `handoff` + `substatus=partial_fixed_default_threshold_wired`。原问题中“主分析完全不变”已部分解决；其余 40 参数仍仅 shadow gate，API/UI 入口仍 handoff。

### R896-POLICY-05 — wontfix（有据）
- `reports/fusion/risk_policy_profile_r746.md:60` 明定：`param_sources` / `default_assumption_notes` 记录的是**初始 profile** 的来源；覆盖后用 `user_modified`、`revision`、`updated_by`、`updated_at` 标识“已被用户改过”，**不重写来源标注**。`validate_policy` 还要求 notes 键集合与 `default_assumption` 精确一致（`src/risk_policy_profile.py:350-370`）。因此这是文档化的设计，不是漏改；原审计也标了“疑点”。若以后希望显示“当前来源”，应另设计 per-param override history，属于契约变更。本轮不改。

## 3. 测试与证据

- 新回归：`tests/test_p2_rules_r896.py`，**修前 13 failed in 0.40s → 修后 13 passed in 0.23s**。
- 4 个风险原套件（`test_risk_rules.py`、`test_risk_policy_profile.py`、`test_risk_policy_gate.py`、`test_risk_rules_integration.py`）现在 **390 passed**（原 391；减掉 §1 RULES-05 里从旧 rejected 参数化移出的 1 条；该场景改由新回归断言 uncertain，不是丢测）。
- 上述 4 个套件 + 首轮 `test_fix_rules_r896.py`（56 条）+ 新 P2（13 条）：**459 passed in 3.35s**。
- 额外 17 个依赖套件（active_evidence / autonomous_risk_orchestrator / autonomous_risk_shadow / chemeq25 / crop_ocr_reentry / events / extended_hazard / facts_v2 / heat_activity / lab_memory / orchestrator_cacheguard_r895 / reviewloop_fix_r841 / risk_registry / router_fallback / second_opinion_facts_bridge / sensor_fusion / shadow_evidence_store）：**394 passed in 7.51s**。
- 并发复核注：02:00 之后其他 owner 又修改了 `src/events.py`（01:51:55）与 `app/server.py`（02:00:55）；随后同一 17 文件套件复跑为 **393 passed / 1 failed**：`tests/test_events.py::test_event_api_does_not_rescan_reports_on_each_request`（`assert 1 == 0`）。`test_events.py` 单跑同样失败，只涉及 `app/server.py` + `src/events.py`，不是本写范围；本线 4 个风险套件 + 首轮 56 + P2 13 在 dispatcher 其他 owner 的临时缩进错误修复后复跑仍为 **459 passed in 4.07s**。详见 `p2_tests_audit-rules.txt` 的 [4]/[5]。
- 原始输出：`reports/fusion/qa/p2_tests_audit-rules.txt`（含修前 13 failed 的摘要；完整逐项红输出留在 `D:\XHHinfo\tmp\p2_rules_r896_prefix_red.txt`）。
- `pytest` 未设 `PYTHONIOENCODING`。
- 未改写范围外文件：本轮 diff 仅 `src/risk_rules.py`、`src/risk_policy_profile.py`、`tests/test_risk_rules.py`（1 个 parametrize 条目）与新增 `tests/test_p2_rules_r896.py`；同前轮保留的 `src/risk_policy_gate.py` / `tests/test_fix_rules_r896.py` 未在本轮触碰。

## 4. POLICY-03 handoff 第二轮（2026-12-22 02:xx，partial 收口）

**状态从 handoff 推进为 `substatus=partial_fixed_default_threshold_wired`（仍为 handoff）**：默认确定性规则现在真实消费 profile 的 `flammable_near_heat.params.same_bench_max_distance_cm`，其余参数与 API/UI 入口仍未接（如实列在下方 handoff_remaining）。

### 4.1 改法（先红后绿）

- `src/risk_rules.py:2176-2201` 新增 `_heat_distance_threshold(risk_policy)`：`None` → `risk_policy_profile.load_policy()`（读取 `DEFAULT_POLICY_PATH`）；显式传入 → `validate_policy()`；从中取 `same_bench_max_distance_cm`（再防御性检查 finite positive）。非法/损坏 profile 抛 `PolicyValidationError`（fail-closed，不回退 50）。
- `evaluate_risk(facts, risk_policy=None)`（`:2203-2221`）：每次评估调用该函数；默认路径全部 `evaluate_risk(facts)` 调用（PerceptionAgent 内、pipeline、API 等）都自动消费默认 profile 文件，因此改 `config/risk_policy_r746.json` 后主分析阈值生效；无需改 pipeline.py（本轮未改）。
- `_flammable_rule(..., max_heat_distance_cm=MAX_HEAT_DISTANCE_CM)`（`:1307, :1437`）：阈值比较、拒绝 evidence 中的数值都从该参数来。默认 profile 值 50.0 与既有常量一致，默认行为不变。
- `RULE_CARDS`（`:136-141`）两处硬编码 “50 cm” 改为 `same_bench_max_distance_cm（默认 50 cm）`，避免改阈值后规则卡过期。
- `src/risk_policy_profile.py:1-12` 模块定位与 `wired_into_default_pipeline` 的校验错误文案（`:400-410`）改为如实说明：“默认仅消费 same_bench_max_distance_cm；其余仍只由 shadow gate/heat_activity_state 消费；not fully wired”。`wired_into_default_pipeline` 仍 False（没有宣称整个 profile 已完成接入），未改 config JSON。

### 4.2 红→绿（`tests/test_p2_policy03_r896.py`，6 条）

- 修前（首轮 5 条时）：**5 failed**（显式 `risk_policy=` 尚未支持 TypeError；改 DEFAULT_POLICY_PATH 后 evaluate_risk 仍 rejected；非法 policy 不抛；perception/pipeline 主链无 confirmed flammable）。
- 修后（补上真实 pipeline e2e 共 6 条）：**6 passed in 1.63s**：
  - `test_policy03_explicit_profile_threshold_changes_evaluate_risk`：阈值 50→10，同一 30cm 事实 confirmed→rejected。
  - `test_policy03_default_profile_file_threshold_flows_into_evaluate_risk`：`set_param` 写临时 profile + monkeypatch `DEFAULT_POLICY_PATH`，70cm 事实 rejected→confirmed。
  - `test_policy03_invalid_policy_argument_is_rejected` 与 `..._invalid_default_profile_file_fails_closed`：非法 profile 抛 `PolicyValidationError`。
  - `test_policy03_perception_rule_findings_use_modified_profile_threshold`：PerceptionAgent 内部 rule_findings 使用新阈值。
  - `test_policy03_full_pipeline_rule_finding_uses_modified_profile_threshold`：真实 `SafetyAnalysisPipeline.analyze()`（force_mock、CombinedLLM 假数据，无模型调用）最终 report finding 为 confirmed `RR-FLAMMABLE-HEAT-001`；默认阈值下同距离 70cm 为 rejected。

### 4.3 回归

- 4 个风险套件 + 首轮 56 + P2 13 + POLICY-03 6：**465 passed in 3.39s**（此前 459，+6）。
- 17 个更广依赖文件：**394 passed in 7.03s**（此前 02:00 并发 edit 导致的 test_events 单条失败已由 server owner 更新旧契约后恢复）。
- 原始输出追加在 `reports/fusion/qa/p2_tests_audit-rules.txt` 的 [6]-[8]；本轮 diff 只含 `src/risk_rules.py`、`src/risk_policy_profile.py`、新增 `tests/test_p2_policy03_r896.py`。

### 4.4 当时未完成（§4 的 partial 状态；已由 §5 最终收尾取代）

1. **其余 40 个 profile 参数**仍只由 shadow `risk_policy_gate`（以及 `heat_activity_state` 窗口）消费；默认 `evaluate_risk` 目前仅接 `same_bench_max_distance_cm`。没有再把“全部可调、全部会生效”写成事实。
2. **产品入口/API 仍缺**：本轮不动 `app/server.py`（正被 server4 改）和 `ui/`，没有 GET/PUT `/api/risk-policy`、没有 UI 展示 current hash/wired 参数。用户目前只能直接改 `config/risk_policy_r746.json`（下次 evaluate_risk 调用的新 pipeline 会生效；长驻 PipelinePool 旧实例待重建）。handoff：server4 加只读/可写 API（validate + save_policy 原子保存 + effective hash），UI owner 展示“默认主规则已消费 same_bench_max_distance_cm；其余仅 shadow gate”。
3. `wired_into_default_pipeline` 仍 False（未全部接入；validate 仍要求 false）。

## 5. POLICY-03 最终收尾（fixed，限定范围：8 wired / 33 shadow-only）

**最终状态：fixed + `substatus=fixed_bounded_scope_8_wired_33_shadow_only`。** 默认 `risk_rules.evaluate_risk` 现在真实消费 8 个用户可调参数，并逐项有先红后绿；其余 33 个明确列为 shadow-only、逐组给原因，并用 `default_pipeline_wiring()` + 测试锁住“不假称全部可调会生效”。UI/API 只读展示为可选 follow-up（不改 server/ui），contract 在 §5.5。

### 5.1 最终生效的 8 个参数（risk_policy_profile.DEFAULT_PIPELINE_WIRED_PARAMS）

| risk_type | 参数（全部已真消费） |
|---|---|
| `flammable_near_heat` | `same_bench_max_distance_cm`, `require_active_heat_source`, `require_same_bench`, `require_no_barrier` |
| `spill_or_obstruction` | `visible_liquid_or_leak_counts`, `blocks_aisle_or_exit_counts` |
| `container_bulging` | `obvious_bulge_counts`, `severe_deformation_counts` |

- 布尔为 false 时：`require_active_heat_source=false` 不再因热源未 active 拒绝/要求 active；`require_same_bench=false` 不再以不同台面拒绝/要求同台面事实；`require_no_barrier=false` 不再以隔挡拒绝/要求无隔挡。evidence 文案也按实际条件生成（默认路径文案不变）。
- `visible_liquid_or_leak_counts=false`：液体分支输出 rejected“当前风险口径不把可见液体/泄漏计入”；`blocks_aisle_or_exit_counts=false`：障碍分支同一逻辑 rejected（不计入）。默认 true = 旧行为。
- `obvious_bulge_counts=false` / `severe_deformation_counts=false`：忽略对应异常；若因口径忽略则输出 rejected“当前风险口径不把该鼓胀/变形计入容器风险”。默认 true = 旧行为。
- `risk_rules.py` 锚点：`_flammable_rule` 1302（policy_params 1308；flag 分支）、`_container_rule` 2024、`_spill_rule` 2064、`_risk_policy_params` 2217、`evaluate_risk` 2230。默认 profile 下与旧行为完全一致（回归 473 passed 证明）。

### 5.2 仍 shadow-only 的 33 个参数及原因（risk_policy_profile.DEFAULT_PIPELINE_SHADOW_ONLY_REASONS）

| risk_type | 仍 shadow-only 的参数 | 原因 |
|---|---|---|
| `ppe_missing` | `required_ppe`, `applies`, `exemptions`, `case_006`, `configurable`（5） | evaluate_risk 没有任务/角色适用性、豁免、006 场景的结构化事实；required_ppe 的 face_shield/respirator 也无对应字段，未接。 |
| `reagent_management` | `close_visible_label_defects`, `distant_or_cabinet_unclear_label_policy`, `clearly_visible_unlabeled_bottle_in_cabinet`, `require_nonordinary_or_non_teaching`（4） | 缺远距/柜内标签政策、非普通/教学条件、damaged 等标签缺陷类型的事实，默认 risk_rules 未消费。 |
| `flammable_near_heat` | `active_option`, `residual_heat_active_window_s`, `require_distinct_identifiable_flammable`, `unknown_liquid_counts_as_flammable`, `heat_source_only_counts`（5） | 余热时间窗需要时序事实；未知液体计数、可识别易燃物、仅热源计数属于定义性开关，需另定事实语义，未接。 |
| `food_or_drink` | `qualifying_states`, `food_in_reagent_cabinet_risk_type`, `empty_or_packaging_only_policy`（3） | qualifying_states 与既有 sealed 食品低风险分支冲突（旧测试明确 sealed → low confirmed）；柜内归属与空包装政策无对应结构化事实。 |
| `spill_or_obstruction` | `old_stain_policy`, `bio_cabinet_brown_residue_policy`, `reflection_shadow_texture_counts`, `liquid_contained_in_tray_counts`（4） | 陈旧干渍/生物安全柜残留缺事实；反光纹理与接液盘例外会与 RULES-05 矛盾分支交互，未接。 |
| `packaging_damage` | `rupture_required`, `barrier_breach_or_content_exposed_required`, `crease_counts`, `stale_counts`, `label_damage_only_counts`, `exterior_box_only_counts`, `puffy_bag_risk_type`（7） | 压皱/陈旧/仅标签损坏/仅外盒破损/胀袋改派缺少独立结构化事实；rupture/barrier 两个条件耦合，未接。 |
| `container_bulging` | `applies_to`, `slight_dent_counts`, `natural_wrinkle_counts`, `commons035_frame_policy`, `unclear_or_occluded_policy`（5） | applies_to 需可靠容器/密封包装分类；轻微凹陷、自然褶皱、遮挡/commons035 整帧人审无结构化事实。 |

总数核对：8 wired + 33 shadow-only = 41；`fully_wired` is False；`wired_into_default_pipeline` 仍 False（未全部接入）。

### 5.3 `default_pipeline_wiring()` 只读契约（代码事实，不是 UI 文案）

位置：`src/risk_policy_profile.py:69` `DEFAULT_PIPELINE_WIRED_PARAMS`、`:87` `DEFAULT_PIPELINE_SHADOW_ONLY_REASONS`、`:563` `default_pipeline_wiring(policy=None)`；返回：
`wired_params`（3 组列表）、`shadow_only_params`（7 组完整列表）、`shadow_only_reasons`（7 组原因）、`wired_count=8`、`shadow_only_count=33`、`total_param_count=41`、`fully_wired=False`、`source`。
`policy=None` 时读取默认 profile 并校验；传入的 policy 一样 validate。`default_pipeline_wiring` 是“当前代码实际消费哪些参数”的可审计声明，避免后续 UI/报告再次把 user_editable 误写成全部生效。

### 5.4 新增测试（先红→绿）

文件 `tests/test_p2_policy03_final_r896.py`，8 条：3 个 flammable flag（活跃热源/同台面/隔挡分别关闭后 rejected→confirmed）、2 个 container flag（bulge/deformed 分别关闭后 confirmed→rejected）、2 个 spill 计数门（液体可见/通道阻塞分别关闭后 confirmed→rejected）、1 条 wiring contract（精确 wired map；wired_count==8；shadow_count==33；total==41；fully_wired is False；shadow_only 列表与原 JSON 参数精确对应；每组原因非空）。

- 修前：**8 failed in 2.86s**（3+2+2 结果不变；`default_pipeline_wiring` 不存在）。
- 修后：**8 passed in 0.33s**；两个 POLICY-03 文件 **14 passed in 2.03s**。
- 含 4 个风险套件 + 首轮 56 + P2 13 + 两个 POLICY-03 14：**473 passed in 3.43s**（465 → 473，新增 8）。
- 17 个更广依赖文件：**394 passed in 6.77s**。
- 原始输出追加在 `reports/fusion/qa/p2_tests_audit-rules.txt` [10]-[14]；本轮 diff 只含 `src/risk_rules.py`、`src/risk_policy_profile.py`、`tests/test_p2_policy03_r896.py`、新增 `tests/test_p2_policy03_final_r896.py`。未改 pipeline.py/server.py/ui。

### 5.5 UI/API 只读展示 contract（给 lead 转 server4；本轮未改 server/ui，不阻塞）

- 建议 `GET /api/risk-policy`（只读，不要暴露 `raw_answer` / 私有 notes）。可 import `risk_policy_profile` 的 `load_policy()[或者读 DEFAULT_POLICY_PATH]`、`effective_policy_hash(policy)`、`to_effective_rules(policy)`、`default_pipeline_wiring(policy)`。
- payload 键：`effective_policy_hash`、`all_user_tunable`、`wired_into_default_pipeline`、`wired_params`、`shadow_only_params`、`wired_count`、`shadow_only_count`、`total_param_count`、`fully_wired`、`shadow_only_reasons`、`rules`（即 `to_effective_rules()`）。
- UI 只读文案必须是：“默认确定性规则已消费 8/41 个参数；其余 33 个仅 shadow gate；不代表全部可调都会生效。” 不得写“全部可调/全部会生效”。
- 若以后需要写接口：必须 `validate_policy` 校验、`save_policy` 原子保存（已有 `.bak`），但不在本任务范围。
- `wired_into_default_pipeline` 目前仍 False（表示未全部接入，语义已在 docstring 与错误信息说清）。

**最终计数**：fixed 9 / already_fixed 1 / wontfix 1 / handoff 0（total 11，partial_handoff 0）。POLICY-03 的 §4 partial 状态已被本节 fixed 取代。

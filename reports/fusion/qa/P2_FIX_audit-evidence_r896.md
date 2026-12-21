# P2_FIX_audit-evidence_r896

- 日期：2026-12-22（Asia/Shanghai）；任务：P2 清零，`P2_TRIAGE_r896.md` 的 `## audit-evidence — 12 条` 逐条处置。
- 唯一写者范围：`src/fact_candidate_gateway.py`、`src/active_evidence.py`、`src/extended_hazard_policy.py`、`src/facts_v2_guard.py`、`src/facts_v2_rule_adapter.py` + tests。未碰其他 owner 文件；未 commit、未重启、未删数据、未打印 key。
- 处置结果：**12/12 fixed**（均先红后修）；already_fixed 0 / wontfix 0 / handoff 0；无静默丢项。
- 新增 `tests/test_p2_evidence_r896.py`：修前 **25 failed, 3 passed** → 修后 **28 passed**；最终 17 个 evidence 相关测试文件 **626 passed in 2.88s**；原始输出 `reports/fusion/qa/p2_tests_audit-evidence.txt`。

> 前轮已修（不在本轮 12 条中）：EV-01 / EV-04（`FIX_EVIDENCE_r896.md`，已有回归 test_evidence_fix_r896.py）与 EV-09（`FIX_EV09_r896.md`）。本轮 EV-10 在 EV-09 的 unsupported/guard_rejected 分支基础上再加 conclusion_field_leak 阻断。

## 1. 总表

| ID | 状态 | 改法 | 文件:line | 测试 |
|---|---|---|---|---|
| `R896-EV-02` | fixed | context 合并从 merged.setdefault(k, ...) 改为 if k not in merged or merged[k] is None: merged[k] = copy.deepcopy(v)。候选显式 True/False 仍优先；null 占位按「未观察」让 context 填。 | `src/extended_hazard_policy.py:865-871` | `test_ev02_context_fills_null_placeholder_but_does_not_override_explicit_value` |
| `R896-EV-03` | fixed | save_policy 改为同目录唯一 tempfile.mkstemp → os.fdopen 写入 → flush + os.fsync → os.replace 原子替换；异常路径 os.unlink 清理临时文件。validate_policy 仍在写前调用。 | `src/extended_hazard_policy.py:540-561` | `test_ev03_save_policy_atomic_temp_replace` |
| `R896-EV-05` | fixed | confidence 解析改为 float 后校验 math.isfinite 且 0<=conf<=1；无效（含字符串 nan/inf、越界）置 conf=0.0 并增加 violations['confidence_invalid']，不再计入 confidence_offanchor；有限但不属锚点仍按旧规则计  | `src/facts_v2_guard.py:10,133-147` | `test_ev05_guard_invalid_confidence_never_enters_inventory` |
| `R896-EV-06` | fixed | 新增 _valid_object_ids(cell)：只有 list/tuple 才返回，否则 []；_candidate_signals/_semantic_basis_reasons/_category_consistency_reasons/_stub 全部使用它。_stub 里 cell 非 Mapping 置 | `src/fact_candidate_gateway.py:85-88,139-143,164-168,221-224,302-316` | `test_ev06_gateway_malformed_primary_cell_fails_closed_without_crash` |
| `R896-EV-07` | fixed | 新增 _KNOWN_RISK_TYPES（core 7）。候选 rt 不在其中（未知/大小写/前后空格）→ unknown_rt=['unknown_risk_type:{rt}']，加入 reasons 与 weak_signals，必定 human_review；不再因 _semantic_basis_reason | `src/fact_candidate_gateway.py:79-84,412-425,433-440,448-450` | `test_ev07_unknown_or_case_mismatched_risk_type_is_human` |
| `R896-EV-08` | fixed | except 降级分支先解析 limit=max(0,int(c.get('max_items',20)))，对 stubs[:limit] 建队；candidates=len(limited)，truncated=max(0,len(stubs)-len(limited))，ranks 随之截断。 | `src/fact_candidate_gateway.py:288-300` | `test_ev08_triage_fallback_honours_max_items` |
| `R896-EV-10` | fixed | guard status ok 之后、unsupported/binding 之前，若 guard_result['violations']['conclusion_field_leak'] 为真 → outcome='guard_blocked_conclusion_field_leak'，空 patch，加入 _E | `src/facts_v2_rule_adapter.py:97-104,155-164` | `test_ev10_conclusion_field_leak_blocks_adapter_before_evaluator` |
| `R896-EV-11` | fixed | 新增 _reported_usage_total(raw)：解析字符串/映射后取 _usage_tokens。run 中每次 attempt 记 attempt_t0；拿到权威 usage total 时 budget.tokens=attempt_t0+reported（替换本次 prompt 预扣，而不是在预扣后再 | `src/active_evidence.py:172-180,257-270` | `test_ev11_usage_total_replaces_prompt_precharge_not_adds_to_it` |
| `R896-EV-12` | fixed | 新增模块级 threading.BoundedSemaphore(_MAX_INFLIGHT_LLM_CALLS=4) 与 _MAX_INFLIGHT_LLM_CALLS；_call_with_timeout 启动线程前 acquire(blocking=False)，拿不到立即 TimeoutError（fail-c | `src/active_evidence.py:16-18,142-160` | `test_ev12_timeout_threads_are_bounded_and_release_slots` |
| `R896-EV-13` | fixed | run_active_evidence 新增 keyword-only budget=None：可传共享 EvidenceBudget，同 sample 分多次（分块/重试）调用跨调用累计 requests/calls/tokens；不传仍按 cfg 新建（单次调用预算）。非法 budget 抛 TypeError。同 | `src/active_evidence.py:3,116-121,228-232` | `test_ev13_shared_budget_survives_multiple_run_calls` |
| `R896-EV-14` | fixed | 去掉 category 单独放行：ppe_missing 需 evidence 同时有 PPE 词（护目镜/手套/实验服/口罩/防护镜/防护用品…）和缺失词（未戴/未穿/没有戴/未佩戴/缺失…）；food_or_drink 需食物/饮料词；packaging_damage/container_bulging 需破损/鼓 | `src/fact_candidate_gateway.py:190-214` | `test_ev14_category_alone_is_not_a_risk_fact` |
| `R896-EV-15` | fixed | 写回层新增排序表 _RULE_STATUS_RANK/_RULE_SEVERITY_RANK；候选 status/severity 低于 finding 或 conf_value < 原 confidence 即 ValueError('rule candidate weaker')；rule 提供 rule_id/r | `src/active_evidence.py:195-228` | `test_ev15_apply_rule_reentry_rejects_downgrades_and_cross_rule` |

## 2. 逐条详情（修前证据 → 修法 → 测试）

### R896-EV-02 · fixed

**扩展危害 gate：候选里的 null 占位会压掉 context 已给的事实（setdefault 把 None 当已给）**

- 文件/行：`src/extended_hazard_policy.py:865-871`
- 改法：context 合并从 merged.setdefault(k, ...) 改为 if k not in merged or merged[k] is None: merged[k] = copy.deepcopy(v)。候选显式 True/False 仍优先；null 占位按「未观察」让 context 填。
- 修前证据：修前 tests/test_p2_evidence_r896.py::test_ev02_context_fills_null_placeholder_but_does_not_override_explicit_value FAILED：同一 context 带 null 占位候选得到 human_review，不带占位候选得到 risk_candidate（复现脚本 D:\XHHinfo\tmp\audit_evidence_repro_r896.py 旧实验）。
- 测试：`tests/test_p2_evidence_r896.py::test_ev02_context_fills_null_placeholder_but_does_not_override_explicit_value`
- 结论：空占位不再吞 context；显式 false 仍覆盖 context 并走 EV-01 human/partial-false 路径，两项行为同一测试锁定。

### R896-EV-03 · fixed

**save_policy 直接 write_text 覆盖可编辑 policy 文件：崩溃/磁盘满/并发保存会留下截断的 JSON**

- 文件/行：`src/extended_hazard_policy.py:540-561`
- 改法：save_policy 改为同目录唯一 tempfile.mkstemp → os.fdopen 写入 → flush + os.fsync → os.replace 原子替换；异常路径 os.unlink 清理临时文件。validate_policy 仍在写前调用。
- 修前证据：修前 test_ev03_save_policy_atomic_temp_replace FAILED：monkeypatch os.replace 抛错也从不被调用（旧实现直接 write_text），无法证明原子替换/旧文件保留。
- 测试：`tests/test_p2_evidence_r896.py::test_ev03_save_policy_atomic_temp_replace`
- 结论：测试在 os.replace 注入失败后断言旧内容完整、临时文件已清理。

### R896-EV-05 · fixed

**facts_v2_guard：confidence 用裸 float() 转换，NaN/Inf/越界值原样进入 normalized inventory，guard 仍 status=ok/accepted**

- 文件/行：`src/facts_v2_guard.py:10,133-147`
- 改法：confidence 解析改为 float 后校验 math.isfinite 且 0<=conf<=1；无效（含字符串 nan/inf、越界）置 conf=0.0 并增加 violations['confidence_invalid']，不再计入 confidence_offanchor；有限但不属锚点仍按旧规则计 confidence_offanchor。
- 修前证据：修前 test_ev05_guard_invalid_confidence_never_enters_inventory 参数 7 组全部 FAILED：NaN/Inf/负数/>1 原样在 inventory，guard violations 只有 confidence_offanchor。
- 测试：`tests/test_p2_evidence_r896.py::test_ev05_guard_invalid_confidence_never_enters_inventory`
- 结论：坏 confidence 不再进入 normalized inventory，guard needs_human_review=True；有限锚点 0.85 的旧 offanchor 测试仍通过。

### R896-EV-06 · fixed

**fact_candidate_gateway：主 guard 的 class_checks cell 不是 Mapping 时 _stub 抛 AttributeError，违背 fail-closed 且直接崩调用方**

- 文件/行：`src/fact_candidate_gateway.py:85-88,139-143,164-168,221-224,302-316`
- 改法：新增 _valid_object_ids(cell)：只有 list/tuple 才返回，否则 []；_candidate_signals/_semantic_basis_reasons/_category_consistency_reasons/_stub 全部使用它。_stub 里 cell 非 Mapping 置 {}；confidence 只接受有限数值（过滤 bool/nan），max 不再可能 TypeError。
- 修前证据：修前 test_ev06_gateway_malformed_primary_cell_fails_closed_without_crash 失败：cell='candidate_objects:o1' 在 _stub :269 AttributeError；valid_object_ids=7 在 _candidate_signals 迭代 int TypeError。
- 测试：`tests/test_p2_evidence_r896.py::test_ev06_gateway_malformed_primary_cell_fails_closed_without_crash`
- 结论：3 种 malformed cell 现在不崩，decision=candidates_processed 且该候选 human_review/confirmed=False。

### R896-EV-07 · fixed

**fact_candidate_gateway：未知或大小写不一致的 primary risk_type 会跳过语义依据/类别一致性检查，直接 rule_reentry_required**

- 文件/行：`src/fact_candidate_gateway.py:79-84,412-425,433-440,448-450`
- 改法：新增 _KNOWN_RISK_TYPES（core 7）。候选 rt 不在其中（未知/大小写/前后空格）→ unknown_rt=['unknown_risk_type:{rt}']，加入 reasons 与 weak_signals，必定 human_review；不再因 _semantic_basis_reasons 的空分支而拿到 rule_reentry_required。已知小写 7 类仍走原门。
- 修前证据：修前 test_ev07_unknown_or_case_mismatched_risk_type_is_human 三组均 FAILED（decision=rule_reentry_required，reasons=[]）；已知小写对照 passed。
- 测试：`tests/test_p2_evidence_r896.py::test_ev07_unknown_or_case_mismatched_risk_type_is_human`、`tests/test_p2_evidence_r896.py::test_ev07_known_lowercase_type_still_can_reentry`
- 结论：未知类型现在显式 unknown_risk_type 原因进 human；不因 reject 误伤正常 7 类。

### R896-EV-08 · fixed

**fact_candidate_gateway._triage：human_triage 异常降级 fallback 完全忽略 max_items，队列可无上限膨胀**

- 文件/行：`src/fact_candidate_gateway.py:288-300`
- 改法：except 降级分支先解析 limit=max(0,int(c.get('max_items',20)))，对 stubs[:limit] 建队；candidates=len(limited)，truncated=max(0,len(stubs)-len(limited))，ranks 随之截断。
- 修前证据：修前 test_ev08_triage_fallback_honours_max_items FAILED：monkeypatch human_triage=None 时 25 stubs/max_items=3 得到 queue=25、candidates=25、truncated=0。
- 测试：`tests/test_p2_evidence_r896.py::test_ev08_triage_fallback_honours_max_items`
- 结论：降级路径现在与正常 build_triage_queue 的 max_items 语义一致。

### R896-EV-10 · fixed

**facts_v2_rule_adapter 无视 guard 的 conclusion_field_leak / needs_human_review：仍构建 patch 并调用 rule evaluator（与 gateway 的 D_BLOCKED 隔离不一致）**

- 文件/行：`src/facts_v2_rule_adapter.py:97-104,155-164`
- 改法：guard status ok 之后、unsupported/binding 之前，若 guard_result['violations']['conclusion_field_leak'] 为真 → outcome='guard_blocked_conclusion_field_leak'，空 patch，加入 _EXCLUDED_OUTCOMES → 不调用 evaluator。对象级 needs_human_review（evidence_missing 等）仍由既有 _exclusion_reason 逐对象排除（保留 all_candidates_excluded 语义，不破坏 test_weak_candidate_without_evidence_excluded）。
- 修前证据：修前 test_ev10_conclusion_field_leak_blocks_adapter_before_evaluator FAILED：同时含对象+verdict:'confirmed' 的 raw 使 patch_built、evaluator 被调用（outcome no_rule_candidate）/返回 []; guard needs_human_review=True, violations.conclusion_field_leak=1。
- 测试：`tests/test_p2_evidence_r896.py::test_ev10_conclusion_field_leak_blocks_adapter_before_evaluator`
- 结论：与 gateway D_BLOCKED 对齐：泄漏结论的 VLM 输出连规则引擎都不进。

### R896-EV-11 · fixed

**active_evidence 的 token 预算重复计 prompt：charge_call(prompt_tokens) 之后又把 usage.total_tokens（已含 prompt）整笔加进来**

- 文件/行：`src/active_evidence.py:172-180,257-270`
- 改法：新增 _reported_usage_total(raw)：解析字符串/映射后取 _usage_tokens。run 中每次 attempt 记 attempt_t0；拿到权威 usage total 时 budget.tokens=attempt_t0+reported（替换本次 prompt 预扣，而不是在预扣后再加 total）；无 usage 时才 charge_tokens(estimated resp_tokens)。同时把旧 test_active_evidence.py:130 的 '>42' 期望改成 ==42（旧测试固化了重复计费）。
- 修前证据：修前 test_ev11_usage_total_replaces_prompt_precharge_not_adds_to_it FAILED：mock usage {prompt:50,completion:10,total:60}、prompt_est=148 → budget.tokens=208，期望 60。旧 test_... 的 >42 也正好暴露重复计数。
- 测试：`tests/test_p2_evidence_r896.py::test_ev11_usage_total_replaces_prompt_precharge_not_adds_to_it`
- 结论：有 usage.total_tokens 时预算与真实账单一致；无 usage 保留估算路径；没有超支方向。

### R896-EV-12 · fixed

**active_evidence._call_with_timeout 超时后线程继续跑：daemon 线程不取消、晚到的 LLM 请求继续执行并随重试累积**

- 文件/行：`src/active_evidence.py:16-18,142-160`
- 改法：新增模块级 threading.BoundedSemaphore(_MAX_INFLIGHT_LLM_CALLS=4) 与 _MAX_INFLIGHT_LLM_CALLS；_call_with_timeout 启动线程前 acquire(blocking=False)，拿不到立即 TimeoutError（fail-closed）；runner finally 释放；thread.start 失败也释放。超时线程仍会自然结束（线程不能强制取消），但同刻未结束 LLM 线程上限 4，不再每次重试/样本累积。
- 修前证据：修前 test_ev12_timeout_threads_are_bounded_and_release_slots FAILED（AttributeError 无常量；旧逻辑循环 N 次会新建 N 个活线程）。D:\XHHinfo\tmp\audit_evidence_repro4_r896.py 旧实验：timeout 后 active thread 1→2，无上限。
- 测试：`tests/test_p2_evidence_r896.py::test_ev12_timeout_threads_are_bounded_and_release_slots`
- 结论：新测试 event 阻塞后发 limit+3 个调用，全部 TimeoutError 但新建同名线程<=limit；event.set 后线程可 join 且名额释放。

### R896-EV-13 · fixed

**active_evidence 的「每样本硬预算」只活在单次 run_active_evidence 内：同 sample 再调一次即重置，budget_key 只是标签**

- 文件/行：`src/active_evidence.py:3,116-121,228-232`
- 改法：run_active_evidence 新增 keyword-only budget=None：可传共享 EvidenceBudget，同 sample 分多次（分块/重试）调用跨调用累计 requests/calls/tokens；不传仍按 cfg 新建（单次调用预算）。非法 budget 抛 TypeError。同步模块/函数 docstring 与 EvidenceBudget 说明：budget_key 只是审计标签，不会自动共享计数。
- 修前证据：修前 test_ev13_shared_budget_survives_multiple_run_calls FAILED：TypeError: unexpected keyword argument 'budget'；连续两次同 cfg run 每次各发 1 次 LLM（总 2 次 > max_calls=1）。
- 测试：`tests/test_p2_evidence_r896.py::test_ev13_shared_budget_survives_multiple_run_calls`
- 结论：第二次调用 budget.requests 已满 → result.status=skipped/reason_code=max_requests、总 llm 调用=1；文档不再宣称自动每样本（需调用方传共享 budget）。

### R896-EV-14 · fixed

**gateway 的语义依据门把「必要条件」当「充分条件」：ppe 只要 category=person，food 只要 category=food_drink，包装/鼓胀只要 category=container**

- 文件/行：`src/fact_candidate_gateway.py:190-214`
- 改法：去掉 category 单独放行：ppe_missing 需 evidence 同时有 PPE 词（护目镜/手套/实验服/口罩/防护镜/防护用品…）和缺失词（未戴/未穿/没有戴/未佩戴/缺失…）；food_or_drink 需食物/饮料词；packaging_damage/container_bulging 需破损/鼓胀/变形/泄漏/暴露等词。无这些事实 → candidate_basis_missing:* → human_review。
- 修前证据：修前 test_ev14_category_alone_is_not_a_risk_fact 4 组均 FAILED（ppe person、food food_drink、packaging container、bulging container 在只有类别/中性证据时都 decision=rule_reentry_required）。
- 测试：`tests/test_p2_evidence_r896.py::test_ev14_category_alone_is_not_a_risk_fact`、`tests/test_p2_evidence_r896.py::test_ev14_ppe_missing_evidence_still_passes_basis`
- 结论：正常“人物未戴护目镜和手套”/食品饮料证据/既有 a4 回放样例仍能过 basis；仅类别不再够。

### R896-EV-15 · fixed

**active_evidence.apply_rule_reentry 不校验 rule_id/risk_type/只升不降：任意 rule_authoritative=True 的 evaluator 都能把 finding 降级为 rejected/uncertain 或跨规则写回**

- 文件/行：`src/active_evidence.py:195-228`
- 改法：写回层新增排序表 _RULE_STATUS_RANK/_RULE_SEVERITY_RANK；候选 status/severity 低于 finding 或 conf_value < 原 confidence 即 ValueError('rule candidate weaker')；rule 提供 rule_id/risk_type 且 finding 也有时，必须相等否则 ValueError；之后才更新。原有 status/severity/confidence 校验与 confidence clamp 保留。
- 修前证据：修前 test_ev15_apply_rule_reentry_rejects_downgrades_and_cross_rule FAILED：base confirmed/high/0.92 被 rejected/uncertain/0.0 原样覆盖；跨 rule_id/risk_type、降 severity/confidence 也被接受。test_ev15_downgrade_attempt_via_run... FAILED（run 接受 evaluator 的 rejected 结果并 changed）。
- 测试：`tests/test_p2_evidence_r896.py::test_ev15_apply_rule_reentry_rejects_downgrades_and_cross_rule`、`tests/test_p2_evidence_r896.py::test_ev15_downgrade_attempt_via_run_is_invalid_rule_result_and_unchanged`
- 结论：直接写回与 run_active_evidence 两条入口都拒绝降级/跨规则；正常升级（原 test_apply_rule_reentry_contract_and_validation 的 1.5 clamp、official evaluator）仍通过。

## 3. 顺手加固（同一批 P2 范围）

- EV-06 的 `_valid_object_ids` 同时用于 `_candidate_signals` / `_semantic_basis_reasons` / `_category_consistency_reasons` / `_stub`，并过滤 `_stub` 的 conf（bool/nan/非数值）；避免 malformed guard 在别的路径抛 TypeError。
- EV-11 同时修正旧 `tests/test_active_evidence.py:130`：`res['tokens'] > 42` → `== 42`；旧的“>42”断言正是 EV-11 重复计费的可疑行为。
- EV-13 同步清掉 `EvidenceBudget` 的“每样本硬预算”旧表述：现在写清默认单次调用、跨调用需传共享 `budget=`，`budget_key` 仅为审计标签。
- EV-15 的只升不降比较用未四舍五入的 clamp 后 confidence（写回仍 round 3），避免 rounding 把同级候选误判为弱；status/severity rank 表含 finding 侧的 candidate。

## 4. 回归/验证

```
pre-fix:  .venv\Scripts\python.exe -X utf8 -m pytest tests\test_p2_evidence_r896.py -q --tb=short
          → 25 failed, 3 passed in 0.40s
post-fix: (同命令) → 28 passed
17 files: tests\test_p2_evidence_r896.py tests\test_evidence_fix_r896.py tests\test_ev09_adapter_r896.py tests\test_extended_hazard_policy.py tests\test_facts_v2_guard.py tests\test_fact_candidate_gateway.py tests\test_facts_v2_rule_adapter.py tests\test_active_evidence.py tests\test_active_evidence_rule_evaluator.py tests\test_a4_union_review.py tests\test_second_opinion_facts_bridge.py tests\test_abstention_confidence_gate.py tests\test_claim_disagreement.py tests\test_human_triage.py tests\test_selective_escalation.py tests\test_prelabel_guard.py tests\test_second_opinion_review.py
          → 626 passed in 2.88s
```

原始 pytest 输出（含最终 626 passed）见 `reports/fusion/qa/p2_tests_audit-evidence.txt`；JSON 见 `reports/fusion/qa/p2_status_audit-evidence.json`。

## 5. 改动文件

- `src/extended_hazard_policy.py`（EV-02 context null 合并、EV-03 原子 save_policy）
- `src/facts_v2_guard.py`（EV-05 confidence 有限性/范围校验）
- `src/fact_candidate_gateway.py`（EV-06 malformed cell、EV-07 risk type allowlist、EV-08 triage fallback 截断、EV-14 语义依据）
- `src/facts_v2_rule_adapter.py`（EV-10 conclusion_field_leak 阻断）
- `src/active_evidence.py`（EV-11 token 计数、EV-12 线程上限、EV-13 共享 budget、EV-15 只升不降/跨规则校验）
- `tests/test_p2_evidence_r896.py`（新增 28 条）；`tests/test_active_evidence.py:130`（旧 token 期望同步）

未改动：`app/`、`ui/`、`config/`、`src/agents.py`、`src/risk_rules.py`、evaluation/calibration/lab_items/evidence_rules 等其他 owner 文件。未 commit、未重启、未删数据。

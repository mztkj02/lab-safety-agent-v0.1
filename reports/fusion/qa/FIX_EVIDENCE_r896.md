# FIX_EVIDENCE_r896 — 修 EV-01 / EV-04，EV-09 只写方案

- 任务：lead 派发「修你报的 P1：EV-01、EV-04；EV-09 若可合理范围补就补，否则报告写清方案不改」。
- 日期：2026-12-21（Asia/Shanghai）。未 commit、未重启服务、未删数据、未打印 key、未联网调模型。
- 写入范围：`src/extended_hazard_policy.py`、`src/facts_v2_guard.py`、`src/fact_candidate_gateway.py`、`tests/test_extended_hazard_policy.py`、新增 `tests/test_evidence_fix_r896.py`；`reports/fusion/qa/FIX_EVIDENCE_r896.md`、`reports/fusion/qa/fix_evidence_r896_pytest.txt`。**未改** `app/`、`ui/`、config、其他 src 文件。
- 基线证据：`code_audit_r896_evidence.md/.json` 的 R896-EV-01（P1）、R896-EV-04（P1）、R896-EV-09（P1）。

## 1. 改动总览

| 发现 | 处理 | 改法（一行） | 文件 |
|---|---|---|---|
| **EV-01** | **已修** | `hazard_false` 不再「任一 false 即 suppressed」；必须 **所有** hazard 字段都显式观察到 False 才 suppressed，部分 false 落回 human_review | `src/extended_hazard_policy.py:813-818` |
| **EV-04** | **已修（guard + gateway 防线）** | guard 对所有 inventory 对象要求 evidence：`evidence_missing = not ev`（原先只有声明了 flags/label 才要求）；gateway `_candidate_signals` 再兜底：绑定对象没有 evidence/ev → 追加 `evidence_missing` | `src/facts_v2_guard.py:149-153`、`src/fact_candidate_gateway.py:137-140` |
| **EV-09** | **未改代码，写清方案** | B1e compact schema 缺 ppe/package/container/flammable 所需字段，补映射必须先在 prompt+guard 增加这些事实，否则就是造事实；方案见 §4 | 不改 |

## 2. EV-01：部分 hazard=false 不再判「无危害」

### 改前 / 改后

改前（`src/extended_hazard_policy.py`）：

```python
# 8) at least one hazard field explicitly false and none true -> observed no hazard
if hazard_false:
    return suppressed(["explicit_no_hazard_observed:" + ",".join(hazard_false)])
```

改后（当前 `:813-818`）：

```python
# 8) only when EVERY hazard field was explicitly observed false -> observed no hazard.
# A single false (e.g. overloaded=false) must not clear the other unobserved hazard
# fields (damaged / daisy_chained / overheating); those stay fail-closed human_review.
if hazard and all(values.get(field) is False for field in hazard):
    return suppressed(["explicit_no_hazard_observed:" + ",".join(hazard_false)])
```

- 复现过的错：`{visible_power_strip: True, overloaded: False}` → 改前 `suppressed` + `missing_fields` 还列着 `unsafe_condition/damaged/daisy_chained/overheating_or_burning_smell`；改后同一个候选用 `human_review` + `missing_or_ambiguous_evidence_fail_closed`，missing_fields 明示未观察字段。
- 保留：`hazard_fields` 全为显式 false → 仍 `suppressed`（原 `test_each_extended_class_all_hazard_fields_explicit_false_is_suppressed` 109 个相关用例继续通过）；hazard true → risk / 冲突→human 等分支不动。
- 说明：`gas_cylinder_label_wear` 的 state_fields（label_state）未作为「必须全观察」的新条件；该规则全部 hazard 布尔字段显式 false 时仍按既有测试 suppressed。EV-01 只修「任一 hazard 布尔字段 false 就压制其余未观察 hazard」的漏洞，未改状态枚举口径。

### 测试

- 新增 `tests/test_evidence_fix_r896.py::test_ev01_partial_hazard_false_is_human_review_not_suppressed`：7 个扩展类，每类只给第一个 hazard=False → 必须 HUMAN、reasons 不得含 explicit_no_hazard_observed、其余 hazard 必须在 missing_fields。
- 新增 `::test_ev01_candidate_partial_false_does_not_confirm_context_but_does_not_suppress_either`：context 给 trip_hazard=True，candidate 只给 trip_hazard=False → candidate 的 false 仍覆盖 context（不是 risk），但不再 suppressed，而是 HUMAN；同时验证 candidate 的 false 生效。
- 新增 `::test_ev01_all_hazard_fields_explicit_false_is_still_suppressed`：全 false 行为回归。
- 更新旧测试 `tests/test_extended_hazard_policy.py::test_context_merge_and_candidate_precedence`（:485-498）：原「只给 trip_hazard=False 即 suppressed」的旧预期与新安全口径冲突，已改成两个断言——部分 false → HUMAN；全部 hazard 字段 false → SUPPRESSED（并断言完整 reason）。

## 3. EV-04：裸对象（无 evidence/flags/label、无 conf）必须 fail-closed

### 改前 / 改后

`src/facts_v2_guard.py`（当前 `:149-153`）：

```python
# Every inventory object needs a visible basis, even when it declares no flags/label:
# a candidate_objects binding to a bare object (e.g. category=person with no ev) must
# become weak evidence instead of a clean, strong rule_reentry candidate.
evidence_missing = not ev
```

- 改前 `evidence_missing = bool((flags or label) and not ev)`：没有 flags/label 的对象（如 `category=person` 的 ppe_missing 候选）不要求 evidence；`conf` 缺省 0.5 还被当作合法锚点 → guard status=ok / needs_human_review=false → gateway 给最强档 `rule_reentry_required`。
- 改后：任何 inventory 对象 `ev` 为空即 `evidence_missing=True` 且 `violations["evidence_missing"] += 1`，被 class_checks 绑定的 valid 对象使 `weak_evidence=True`、`needs_human_review=True`；gateway 看到 `guard_needs_human_review` + `guard_violations:evidence_missing` 落 HUMAN。**注意**：没有要求 flags/label（有 ev 的 `category=person` 对象仍通过，不误伤正常无误报场景）。
- 第二道防线：`src/fact_candidate_gateway.py:137-140` 的 `_candidate_signals` 现在即使持久化/手拼 guard 的 `evidence_missing` 标志错了或缺失，`evidence`/`ev` 为空也会追加 `evidence_missing`，避免这类 guard 被推向 rule_reentry。

### 测试

- 新增 `::test_ev04_guard_bare_object_is_weak_evidence_and_needs_human`：裸 `{'id':'p1','category':'person','region':'center'}` + `cls ppe_missing candidate_objects:p1`（`risk_types=['ppe_missing']`）→ `inventory[0].evidence_missing is True`、`violations['evidence_missing']==1`、cell `weak_evidence is True`、`needs_human_review is True`。
- 新增 `::test_ev04_gateway_does_not_promote_bare_object_to_rule_reentry`：guard 输出 → gateway → 候选 `decision == human_review`、reasons 含 `evidence_missing`、`guard_needs_human_review`、`confirmed is False`。
- 新增 `::test_ev04_gateway_detects_missing_evidence_even_if_flag_is_false`：手拼 guard 的 `evidence_missing=False` 但 `evidence=''` → gateway 仍追加 `evidence_missing` → HUMAN（防线测试）。
- 新增 `::test_ev04_object_without_flags_label_but_with_evidence_is_not_flagged`：有 ev 的 person（未提 flags/label）→ 不被新的 evidence 规则误伤（`evidence_missing False`、needs_human_review False）。
- 既有 `tests/test_facts_v2_guard.py` 205 行的用例（含 `evidence_missing_flags_weak_candidate_not_silent` 期望 violations==1）全部通过；没有新增对「对象必须有 flags/label」的要求。

## 4. EV-09：不改代码的理由与落地计划

**结论：不在本次「最小修」里改 adapter 映射。** `facts_v2_rule_adapter.build_facts_patch` 对任何 risk_type 只产 `items`（id/instance_id/kind/name/location/confidence/source/evidence/bbox/liquid_visible）和 reagent 的 `reagent_checks`，而 risk_rules 的真实规则需要：

| risk_type | 规则必需事实（risk_rules RULE_CARDS.required_facts / 代码分支） | B1e compact guard 是否提供 |
|---|---|---|
| `ppe_missing` | `ppe_checks`/`ppe_precheck` 行：`visible`/`face_visible`/`hands_visible`/`body_visible`、`goggles`/`gloves`/`coat`、`chemical_handling`/`task_type` | 否（只有对象 category/evidence 文本） |
| `flammable_near_heat` | `active`、`verified_identity`、`hazard_class`、`distance_cm`、`distance_verified`、`same_surface`、`protective_barrier` | 否（只有 flags heat/comb） |
| `packaging_damage` | `package_checks` 行：`packaging_intact`、`sterile_barrier_broken`、`contents_exposed` | 否 |
| `container_bulging` | `container_checks` 行：`bulging`/`deformed` | 否 |

此外 `reagent_management`/`spill_or_obstruction` 的 A1 当前也只是 untrusted `second_opinion_vlm`/`active_evidence` 来源，规则最多 uncertain；`food_or_drink` 需要可信 `zones`，adapter 不造。此前实测（`D:\XHHinfo\tmp\audit_evidence_repro2_r896.py`）用真实 `evaluate_risk`：`ppe_missing`/`flammable_near_heat`/`packaging_damage`/`container_bulging` → `no_rule_candidate`，reagent/spill/food → `rule_candidate_not_adoptable`（uncertain），全部 `applied=False`。

**为什么不能在 adapter 里直接补**：B1e compact facts 只有 `inv{id,region,category,flags,label,ev,conf,bb}` + `cls{state,object_ids}`；要写 `ppe_checks` 的 goggles=false 就得从 evidence 文本猜出布尔值（这正是规则信任门禁止的「自由文本 → 结论」）；adapter 文档自己也说 B1e 不提供 identity/distance/zone 等，属预期。硬补等于造事实，会绕过 EV-04 的教训。

**建议实施顺序（需另开任务 + 改 prompt/guard 数据结构，不在本次范围）**：

1. **先扩展数据契约**：在 B1e facts-v2 prompt/guard 增结构化字段（可只给 `unknown` 缺省）：`ppe_checks` 的可见性/布尔项、`package_checks` 的包装完整性/内容暴露、`container_checks` 的鼓胀/变形；`flammable_near_heat` 的 active/hazard_class/distance_cm/same_surface/barrier。guard 对每项做白名单/取值/证据线索校验，不能由 free-text 直接推。
2. **adapter 只映射已验证字段**：`build_facts_patch` 按 `risk_type` 分支把这些字段映射为对应 `*_checks` 行（带不可信 source）；缺任何 required_fact 就不产生候选，返回明确 `adapter_unsupported_risk_type`/`candidate_basis_missing:*`，不要让调用方看到 `no_rule_candidate` 误以为是规则判无候选。
3. **回归**：对 7 个 risk_type 用真实 `evaluate_risk` 各造 guard strong 输入，断言 outcome/patch shape；再重跑相关 587 测试。
4. **在此之前**：用报告/注释明确标出这 4 类在本 adapter 中「不支持」；评估表不要把它们的 `no_rule_candidate` 计为规则结论（当前先人工标注，未改代码）。

## 5. 测试与验证

- 先写测试（`tests/test_evidence_fix_r896.py`），**修前**：`6 failed, 1 passed in 1.15s`（EV-01 partial 2 条 + EV-04 4 条）。
- 修后第一次相关 8 文件：`475 passed in 6.00s`（含新旧 EV-01/EV-04 用例、a4_union 1610 行回归、gateway、adapter、active_evidence 等）。
- 追加 7 个关联文件：`112 passed in 1.17s`。
- **最终 15 文件：587 passed in 2.73s**；原始输出 `reports/fusion/qa/fix_evidence_r896_pytest.txt`。
- 命令：
  ```
  .venv\Scripts\python.exe -m pytest tests\test_evidence_fix_r896.py tests\test_extended_hazard_policy.py tests\test_facts_v2_guard.py tests\test_fact_candidate_gateway.py tests\test_facts_v2_rule_adapter.py tests\test_active_evidence.py tests\test_active_evidence_rule_evaluator.py tests\test_a4_union_review.py tests\test_second_opinion_facts_bridge.py tests\test_abstention_confidence_gate.py tests\test_claim_disagreement.py tests\test_human_triage.py tests\test_selective_escalation.py tests\test_prelabel_guard.py tests\test_second_opinion_review.py -q --tb=short
  ```
- 改动文件 SHA256（16 位前缀）：`src/extended_hazard_policy.py` FFA66B37BC7CB425；`src/facts_v2_guard.py` D741D7ECBEB441F6；`src/fact_candidate_gateway.py` 5067BEDAF49FDE7D；`tests/test_extended_hazard_policy.py` 3154586AFB4FF8C9；`tests/test_evidence_fix_r896.py` A9F243025DAD4F9D。
- `git diff --stat`：extended_hazard_policy.py +6/-2；facts_v2_guard.py +4/-1；fact_candidate_gateway.py +4；test_extended_hazard_policy.py +10/-2（新测试文件未跟踪）。

## 6. 未做 / 限制

- 未改 `facts_v2_rule_adapter.py`（EV-09 只给方案）；未修 EV-01/EV-04 之外的其他 12 条 P2。
- 未动 `app/`、`ui/`、`config/`、`src/agents.py` 等其他文件；未 commit、未重启、未删数据、未调模型、未查准确率。
- line 号是修后当前工作树；EV-01 的修后行号相对审计报告整体 +3。

## 附：EV-09 后续修复（2026-12-21 23:5x）

后续任务 `fix-ev09-r896` 已实施 §4 方案 1：无法映射的 risk_type 现在返回 `outcome='adapter_unsupported_risk_type'` + `unsupported_reason`，不产 patch、不调用 evaluator；详见 `FIX_EV09_r896.md`。

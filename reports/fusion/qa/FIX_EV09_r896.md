# FIX_EV09_r896 — adapter 对无映射 risk_type 显式失败

- 任务：lead 派发「修 R896-EV-09；优先做方案 1：无法映射的 risk_type 返回显式 outcome（如 adapter_unsupported_risk_type + 原因，不调 evaluator，不同 no_rule_candidate），并核对文档口径；若能在不造事实前提下补真实映射也可补」。
- 日期：2026-12-21（Asia/Shanghai）。未 commit、未重启服务、未删数据、未打印 key、未联网调模型。
- 写入范围：`src/facts_v2_rule_adapter.py`、`tests/test_facts_v2_rule_adapter.py`、新增 `tests/test_ev09_adapter_r896.py`；文档 `reports/fusion/facts_v2_rule_adapter.md`、`reports/fusion/qa/FIX_EVIDENCE_r896.md`（追加 EV-09 后续）；新增 `reports/fusion/qa/FIX_EV09_r896.md`、`reports/fusion/qa/fix_ev09_r896_pytest.txt`。
- 未改 `app/`、`ui/`、config，未碰 evaluation/calibration/lab_items/evidence_rules 等别人文件；未改 guard/policy 行为。

## 1. 改了什么

### 1.1 支持集白名单 + 显式 unsupported outcome

`src/facts_v2_rule_adapter.py` 新增（当前 `:77-103`）：

```python
SUPPORTED_RISK_TYPES = frozenset({"reagent_management", "spill_or_obstruction", "food_or_drink"})
UNSUPPORTED_RISK_TYPE_REASONS = {
    "ppe_missing": "B1e compact facts 没有 ppe_checks 字段（visible/face_visible/hands_visible/body_visible、goggles/gloves/coat、chemical_handling/task_type）；category=person 不等于 PPE 缺失事实",
    "flammable_near_heat": "B1e compact facts 没有 active/verified_identity/hazard_class/distance_cm/distance_verified/same_surface/protective_barrier 字段；flags heat/comb 不足以证明规则前提",
    "packaging_damage": "B1e compact facts 没有 package_checks 字段（packaging_intact/sterile_barrier_broken/contents_exposed）",
    "container_bulging": "B1e compact facts 没有 container_checks 字段（bulging/deformed）",
}

def _unsupported_risk_type_reason(risk_type):
    ...  # 已知 4 类：adapter_unsupported_risk_type:<rt>: <缺的事实>
        # 未知类型：... no verified B1e compact fact mapping for this risk_type; supported=[...]
```

`build_facts_patch`（`:158-163`，在 guard status 检查之后、class/binding 之前）：

```python
if risk_type not in SUPPORTED_RISK_TYPES:
    audit["outcome"] = "adapter_unsupported_risk_type"
    audit["unsupported_reason"] = _unsupported_risk_type_reason(risk_type)
    return audit
```

- `adapter_unsupported_risk_type` 已加入 `_EXCLUDED_OUTCOMES`（`:102`）→ `run_rule_reentry_shadow` **不会调用 evaluator**，`patch={}`、`patch_keys=[]`、`applied=False`、`rule=None`。
- `build_facts_patch` 的 audit 新增 `unsupported_reason`（`:152`）；`run_rule_reentry_shadow` 顶层新增 `unsupported_reason` 与 `supported_risk_types`（`:314-315`），调用方不再只能看到含糊的 `no_rule_candidate`。
- 优先级：guard 非 ok（截断/解析失败等）仍先返回 `guard_rejected`，不会被 unsupported 分支遮蔽（已有测试 `test_guard_failure_keeps_guard_rejected_priority_for_unsupported_type`）。
- `__all__` 导出 `SUPPORTED_RISK_TYPES`、`UNSUPPORTED_RISK_TYPE_REASONS`；模块 docstring 增补该纪律。

### 1.2 为什么这 4 类不补真实映射

仍按 `FIX_EVIDENCE_r896.md` §4：B1e compact schema 没有 `ppe_checks`、`package_checks`、`container_checks`，也没有 `active`/`verified_identity`/`hazard_class`/`distance_cm`/`same_surface`/`protective_barrier` 等字段。要映射就得从 `category`/`evidence` 文本猜 `goggles=false`、`active=true`、`distance_cm`——这正是规则信任门禁止的「自由文本 → 结论」，所以本次不造字段。真补全映射需先扩 prompt + guard 数据结构，另开任务。

支持的 3 类按现有映射保持原行为：`reagent_management`（items+reagent_checks）、`spill_or_obstruction`（items，仅 liquid_visible）、`food_or_drink`（items，需 base `zones` 等）。未知 risk_type 一律显式 unsupported。

## 2. 测试（先红后绿）

- **修前**：`tests/test_ev09_adapter_r896.py + tests/test_facts_v2_rule_adapter.py` → **9 failed, 16 passed**。
  - 4 个 unsupported 类型（ppe_missing / flammable_near_heat / packaging_damage / container_bulging）的端到端 outcome 旧为 `no_rule_candidate`，期望 `adapter_unsupported_risk_type`；
  - `build_facts_patch` 旧 `patch_built`，期望 unsupported + `unsupported_reason` + 空 patch；
  - 未知 `mystery_risk` 旧 `no_rule_candidate`；
  - 4 类有 evaluator spy 调用断言（期望 0 次）。
- **修后**：`tests/test_ev09_adapter_r896.py + tests/test_facts_v2_rule_adapter.py` → **25 passed in 0.57s**。
- **最终 16 个 evidence 相关测试文件：598 passed in 4.05s**；原始输出 `reports/fusion/qa/fix_ev09_r896_pytest.txt`。
- 16 文件列表（也是 pytest 命令）：`tests/test_evidence_fix_r896.py tests/test_ev09_adapter_r896.py tests/test_extended_hazard_policy.py tests/test_facts_v2_guard.py tests/test_fact_candidate_gateway.py tests/test_facts_v2_rule_adapter.py tests/test_active_evidence.py tests/test_active_evidence_rule_evaluator.py tests/test_a4_union_review.py tests/test_second_opinion_facts_bridge.py tests/test_abstention_confidence_gate.py tests/test_claim_disagreement.py tests/test_human_triage.py tests/test_selective_escalation.py tests/test_prelabel_guard.py tests/test_second_opinion_review.py`。

### 2.1 既有测试的同步修改

`tests/test_facts_v2_rule_adapter.py::test_rule_upgrade_disabled_by_default_and_honoured_when_allowed` 原来用 `ppe_missing` + 手写 evaluator 来测 allow_rule_upgrade 开关；EV-09 后 ppe_missing 在调用 evaluator 前就 unsupported，无法再覆盖该开关。已改为支持的 `reagent_management`（`_compact()` + `RR-REAGENT-LABEL-001`），仍断言默认 `rule_upgrade_disabled`、allow=True `rule_upgrade_applied`，`base` 未被改写。`_authoritative_row` 随之按 risk_type 选择规则号（原硬编码 `RR-PPE-MISSING-001`）。

## 3. 后续（未做）

若要做真实映射（方案 2），按建议顺序先改 B1e prompt/guard 数据契约（增 ppe_checks/package_checks/container_checks/flammable 的 active/hazard_class/distance 等可验证字段），再在 adapter 中逐类映射并补 7 类 `evaluate_risk` 表测。本次仅做方案 1，不冒充已完成真实映射。

## 4. 改动文件 / 哈希

- `src/facts_v2_rule_adapter.py`（A0C83B60D255BF76…）：+40 行。
- `tests/test_facts_v2_rule_adapter.py`（88949E23C74F9D89…）：+21/-7 附近；仅上述旧测试适配。
- 新增 `tests/test_ev09_adapter_r896.py`（B073943805A4B72E…）：11 个新用例（4+4+1+1+1）。
- 文档：`reports/fusion/facts_v2_rule_adapter.md`（追加 r896/EV-09 更新，注明这 4 类不再静默 no_rule_candidate）、`reports/fusion/qa/FIX_EVIDENCE_r896.md`（追加后续说明）。
- 未 commit、未重启、未删数据。

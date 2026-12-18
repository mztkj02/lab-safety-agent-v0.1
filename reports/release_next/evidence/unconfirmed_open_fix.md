# 未确认试剂 open 分支候选被吞 — 最小修复验证

- 分支/基线：`1218noon`, HEAD `ac47666`；未提交。
- 改动：仅 `src/risk_rules.py` 与 `tests/test_risk_rules.py`。

## 根因与修复

`_reagent_rule` 原在“name 含未确认 + open/sealed 尚未确认”分支：

```python
add("RR-REAGENT-OPEN-001", "uncertain", "uncertain", ..., state_confidence)
continue
```

`add()` 只把 candidate 放进 `candidates`，而 `candidates → 主候选/out.append(_make_finding(...))`
的 flush 在 for-item 循环底部才执行；`continue` 直接跳过 flush，整条 finding 被吞。

修复：把原有底部候选选择/flush 逻辑**原样抽取**为同循环内的 `emit_candidates()`，
底部改为调用 `emit_candidates()`；未确认 open 分支在 add 后先 `emit_candidates()` 再 `continue`。
保留原流程“该分支跳过后面的 placement / 同柜 storage 逻辑”，不扩大结论；
未改窄豁免条件，未改 `open` 以外的规则。

## 测试

新增/更新的回归（`tests/test_risk_rules.py`）：

- `test_unconfirmed_open_reagent_is_uncertain_not_swallowed`：
  `open=True`、`sealed=False`、`container_state="open"` 三种触发；断言
  `rule_id == RR-REAGENT-OPEN-001`、`status == uncertain`、`matched_rule_ids == ["RR-REAGENT-OPEN-001"]`。
- `test_unconfirmed_open_reagent_stays_uncertain_when_narrow_exemption_conditions_fail`：
  env on 但 complete/region/ghs/conf 任一不满足 → findings 无 confirmed，open 仍在 matched 且整体 uncertain。
- `test_unconfirmed_open_reagent_does_not_expand_placement_or_storage`：
  即使带 on_floor/in_aisle/aisle/storage+同柜饮料，也只产出 `RR-REAGENT-OPEN-001 uncertain`，
  不产生 `RR-REAGENT-PLACEMENT-001` / `RR-REAGENT-COSTORAGE-001`。
- `test_unconfirmed_open_reagent_emits_narrow_exempt_confirmed_label_when_conditions_met`（lead 裁决 B 后补）：
  env off + 全 narrow 条件 + `open=True` → `RR-REAGENT-LABEL-001 uncertain`（matched 含 LABEL+OPEN）；
  env on + 全 narrow 条件满足 + `open=True` → `RR-REAGENT-LABEL-001 confirmed`（matched 含 LABEL+OPEN）。
- 既有 `-k unconfirmed_reagent_label_exemption` 19 项在修复后通过（原门控未变）。

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py -q -k 'unconfirmed_open_reagent or unconfirmed_reagent_label_exemption'
# 28 passed, 146 deselected in 0.15s
.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py -q
# 174 passed in 0.72s
.\.venv\Scripts\python.exe -m pytest -q --tb=short
# 842 passed, 2 xfailed, 3 warnings in 20.39s
git diff --check  # 通过
```

日志：`reports/fusion/unconfirmed_open_fix_pytest.txt`、
`unconfirmed_open_fix_tests_targeted.txt`、`unconfirmed_open_fix_tests_risk_rules.txt`。

### Lead 裁决 B（DS-A 合成反例口径）

DS-A 复核时发现：**env `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION=1` + `未确认试剂` + `open=True`
+ 同时满足全部 narrow_exempt 条件** 的合成组合，HEAD ac47666 返回 []，修复后返回
`RR-REAGENT-LABEL-001 confirmed`（matched_rule_ids 含 RR-REAGENT-LABEL-001 与 RR-REAGENT-OPEN-001）。
lead 裁决 B：这是**已批准 narrow 豁免的合法 label confirmed 从被 continue 吞掉后恢复，属预期，
不算豁免条件外新增 confirmed；勿改窄豁免条件**。该组合已补回归测试。

- 口径：**off（默认）不新增 confirmed**；**on 不新增窄豁免条件之外的 confirmed**。
  env off 同组合 = `RR-REAGENT-LABEL-001 uncertain`（非 confirmed）；env on 任一 narrow 条件失败仍 uncertain；
  `label_status=present,label_text=""` + open（无合格 label candidate）只有 OPEN uncertain。
- 未为此改窄豁免条件/未改 add_label 的 narrow_exempt 计算；只是 open 分支 continue 前 flush 原有候选。

## 140 final dev facts 重放（旧 = git HEAD ac47666；新 = 工作树）

数据：`clean_synthetic_dev_eval_final/multi/*_report.json` 140 份，facts =
`config.risk_facts[0].facts`，只读 `evaluate_risk`，未重跑 pipeline/模型。

| 指标 | 修前 | 修后 |
|---|---:|---:|
| positive samples | 17 | 17 |
| confirmed samples | 17 | 17 |
| normal_confirmed_FP | 7 | 7 |
| positive_target_confirmed | 9 | 9 |
| abstain samples | 59 | 59 |
| warning samples | 1 | 1 |

- 环境 off 与 on 两种开关状态下均：**changed samples = 0**，无新增/丢失 confirmed（因此也无豁免外新增 confirmed）。
- 该 140 facts 集原本没有“名称含未确认且 open/sealed 开”的条目，因此修复只命中合成回归；
  140 回放证明其它已确认样本结论未变。
- 明细日志：`reports/fusion/unconfirmed_open_fix_replay.txt`。

## 改动文件

- `src/risk_rules.py`（抽取 emit_candidates；分支在 continue 前 flush）
- `tests/test_risk_rules.py`（新增 open/sealed 回归与 lead 裁决 B 的 env-on 组合回归；更新原先记录 bug 的 on==off[] 断言）
- diff：`reports/fusion/unconfirmed_open_fix.diff`

# 未确认试剂 open 分支 continue-before-flush 修复复核

日期：2026-12-18
复核人：DS-A
基线：`HEAD = ac47666`（已含默认 off 窄豁免版本）
复核对象：工作区未提交 diff，`src/risk_rules.py` +22/-18、`tests/test_risk_rules.py` +44/-9（合计 +66/-27）。

## 结论

**通过，可提交到 1218noon。** 该 diff 只把既有候选汇总逻辑抽成 `emit_candidates()` 并在“未确认 + open/sealed 开”的 `continue` 前调用，从而恢复被吞的 `RR-REAGENT-OPEN-001` uncertain 输出；不改窄豁免条件，不进入 placement/storage 分支，140 份 final dev facts 在 env off/on 下都 changed=0。按 lead 裁决 B，env on 且该条目同时满足全部 narrow_exempt 条件时，原本被 continue 吞掉的 `RR-REAGENT-LABEL-001` confirmed 会随 `LABEL+OPEN` 一起恢复——这是已批准窄豁免的合法 confirmed，属预期，不算“豁免条件之外新增 confirmed”；本报告特此明示。

## 1. Diff 范围审查

- `src/risk_rules.py`：
  - 把 `_reagent_rule` 循环底部原有的 `if not candidates: continue` → `confirmed/uncertain/rejected` 选择 → `out.append(_make_finding(...))` 整段原样抽为同循环闭包 `emit_candidates()`；循环底部改为调用它。逐行内容相同（候选项分组、`SEVERITY_RANK` 选择、min confidence、`_join`、`_make_finding` 参数均未变）。
  - 在 `if open_state is True or item.get("sealed") is False:` 的 `if "未确认" in name:` 分支里：原有 `add("RR-REAGENT-OPEN-001", "uncertain", "uncertain", ...)` 之后插入 `emit_candidates()`，然后仍 `continue`（不执行后面的 placement/storage/costorage 等逻辑）。
  - 未改 `narrow_exempt` 的任一条款（env、label_source、label_trusted、checked、label_region_visible、ghs_visible is False、_enough、容器 evidence、not fuel-like 全保持原样）；未改 `open` 规则阈值/来源/身份门；未改其他规则或 helper。
  - 未新增 placement/storage 路径；`continue` 依旧跳过后文；新增 test 也验证即使带 `on_floor/in_aisle/aisle/storage` + 同柜饮料，也只出现 OPEN uncertain，没有 PLACEMENT/COSTORAGE。
- `tests/test_risk_rules.py`：更新/新增“未确认 open 不再静默为空”的 8 个 parametrization：
  - `open=True` / `sealed=False` / `container_state="open"` → 非空、`rule_id=RR-REAGENT-OPEN-001`、`status=uncertain`、`matched_rule_ids=["RR-REAGENT-OPEN-001"]`、evidence 含身份未确认；
  - env on 但 complete/region/ghs/conf 任一不满足 → 无 confirmed、open 仍在 matched、整体 uncertain；
  - `on_floor/in_aisle/placement=aisle/storage=柜A + 同柜饮料` → 仅 OPEN uncertain，不产生 placement/costorage finding。
  - 旧记录 `on==off==[]` 的测试已更新为新行为。
- 无样本 id/path 特判；`git diff --check` 通过。

## 2. 独立验证

### 2.1 140 份 final dev facts 回放（只读）

对象：`reports/risk_parallel/clean_synthetic_dev_eval_final/multi/*_report.json` 的 140 份 `config.risk_facts[0].facts`；旧=`git show HEAD:src/risk_rules.py`（ac47666），新=当前工作树；分别 env 未设置（默认 off）与 env=1：

- **env 未设置：off 的 full findings 与 HEAD baseline 140/140 完全相等；env=1 的 full findings 与 baseline 也 changed=0（140 份全部完全相同）。**
- 独立核对：normal confirmed FP **7→7**、positive target confirmed **9→9**、normal warning **1→1**、abstain **59→59**、confirmed samples **17→17**；无新增/丢失 confirmed。
- 原因与 DS-B 一致：140 facts 中没有“名称含未确认 + open/sealed 开”的条目，所以该修复在 dev 集上是严格 no-op；这 **不证明** 所有合成路径不变，见 §3。

### 2.2 测试

- 我独立跑 `pytest -k 'unconfirmed_open_reagent or unconfirmed_reagent_label_exemption'`：**27 passed**。
- 独立全量 `pytest tests`：**841 passed, 2 xfailed, 3 warnings in 15.80s**。
- 复核期间工作树只有 `src/risk_rules.py`、`tests/test_risk_rules.py` 两个 modified；DS-A 未改代码，只写本报告。

## 3. 必须披露的反例（lead 裁决 B）

合成 facts：未确认试剂（label_precheck trusted、label_status=illegible、complete=true、region_visible=true、ghs_visible=false、conf=.8、容器证据通过）+ `open=True`，同时 env on：

| 状态 | HEAD ac47666 | 当前工作树 |
|---|---|---|
| env off | reagent_management `[]` | `RR-REAGENT-LABEL-001` **uncertain**，matched 含 LABEL+OPEN |
| env on | `[]`（被旧 continue 吞掉） | `RR-REAGENT-LABEL-001` **confirmed**，matched 含 LABEL+OPEN；evidence 是 label confirmed |
| env on + 任一 narrow 条件失败 | `[]` | uncertain（无 confirmed） |
| label_status=present, label_text="" + open | `[]` | 仅 `RR-REAGENT-OPEN-001` uncertain |

即：env on 且该条目**已满足窄豁免全部条件**时，新 flush 会把本来合法的 label confirmed 显示出来；相对基线这是 `[] → confirmed`，但它是已批准 narrow_exempt 的合法结果，不是放宽了新条件。**lead 已裁决 B：env 默认 off 相对基线不新增 confirmed（新行为只多 OPEN uncertain）；env on 时不新增“豁免条件之外”的 confirmed；上述 open + 全条件命中的 LABEL+OPEN confirmed 属预期。** 必须在报告披露；不对该组合再加门/改窄豁免语义。

补充：env 未设置时同一合成 facts 从 `[]` 变为 `RR-REAGENT-LABEL-001 uncertain`（非 confirmed）——这是本 bugfix 的目标恢复（unknown label candidate + open 均 uncertain）。`open=True` 原有“无 finding”的异常行为已在修复后变为 uncertain。

## 4. 最终意见

**DS-A 复核通过，可按当前工作区 diff 提交 1218noon。** 唯一必须随提交/验收记录保留的说明是以上反例与裁决 B：
- 开关仍默认 off、opt-in；不得默认启用；
- 不修改 narrow_exempt 条件、不扩大到 placement/storage、其他规则不动；
- 140 facts 结果与 841 tests 由我独立复算；
- blind_v1 未重跑；不能用此修复或 blind_v1 saved facts 重新调参。

签署：DS-A（2026-12-18）

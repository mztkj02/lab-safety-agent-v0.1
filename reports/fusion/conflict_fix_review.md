# DS-B conflict 归一化修复复核

日期：2026-12-18
复核人：DS-A
复核对象：工作区未提交 diff（相对 `652e63d`）`src/risk_rules.py` +7 行、`tests/test_risk_rules.py` +20 行。
状态：**通过（仅就此 conflict 归一化修复）**。复核过程仅读代码/运行现有测试与离线重放；DS-A 未修改任何代码。

## 1. 结论

- **diff 范围正确**：只在 `_link_reagent_checks` 的 `statuses` 进入 `positive`/`negative` 判定前补了 slash-combined 状态归一化；没有改 `_reagent_rule`、没有删/改 `confirmed and "未确认" → uncertain` 身份门（当前 `src/risk_rules.py:1620-1625` 仍在）、没有动 `open` 门、没有动其它 rule、threshold、prompt 或 pipeline。
- **risk_068 已从“身份门挡住的 uncertain”变为“冲突不确认的 uncertain”**：`label_check_conflict=True`、`label_status="conflict"`，`evaluate_risk` 仍为 `uncertain`（不是 confirmed）。
- **140 份 final dev facts 独立重放：confirmed 预测相对修复前逐样本零变化，normal confirmed FP 7 → 7，无新增，positive target confirmed 9 → 9。**
- **身份门保持不动，仍不能移。** 本次只清除了 DS-B 指出的前置阻塞（conflict 未归一化）；这不是对“未确认身份门窄豁免”的批准。后续若做窄豁免，仍需独立 feature flag、影子 A/B，且 `open`/位置/化学身份不得放宽。

## 2. Diff 逐行审查

`git diff -- src/risk_rules.py tests/test_risk_rules.py` 仅 27 行新增：

- `src/risk_rules.py:673-680`（新增 7 行）：
  ```python
  statuses = {
      {
          "present/readable": "present", "readable/present": "present",
          "missing/detached": "missing", "detached/missing": "missing",
      }.get(status, status)
      for status in statuses
  }
  ```
  位于 `_link_reagent_checks()` 计算 `positive` / `negative` 之前；只是将已有的 slash 形式映射到单词形式后再参与冲突判定。`positive` 仍看 `present/readable/clear` 或可读 `label_text`，`negative` 仍看 `missing/detached/illegible/unreadable`；当两者同时有 → 原逻辑设置 `label_status="conflict"`、`label_check_complete=False`、`label_check_conflict=True`、取最小 confidence。无其它语义变化。
- `tests/test_risk_rules.py:931-950`：新增 `test_reagent_label_conflict_present_vs_missing_detached`，对 `missing/detached` 与 `detached/missing` 两种 slash 形式循环：同一容器一条 present/可读 + ghs=true 与一条 missing/detached/ghs=false，断言 `_link_reagent_checks` 后 `label_check_conflict is True`、`label_status == "conflict"`，`evaluate_risk` 的唯一 reagent finding 为 `uncertain` 且 uncertainty 含“冲突”。覆盖了本次 bug 的两个原始写法。
- `git diff --numstat` 确认为 `src/risk_rules.py 7/0`、`tests/test_risk_rules.py 20/0`。我确认 `risk_rules.py:1620` 的 `if status == "confirmed" and "未确认" in _norm(item.get("name")):` 与 1680 附近的 open 未知身份门均原样保留；也没有碰 `_material_combustible_claim`、`near_heat_ok` 等后续候选。

**判定：只修冲突归一化；没有越权放宽身份门或其它规则。**

## 3. risk_068 复核

`reports/risk_parallel/clean_synthetic_dev_eval_final/multi/risk_068_report.json` 的 `inst_5f557be22f4d7dc5` 原有两条冲突检查：

- `label_status="present"`, `label_text="Sigma-Aldrich Sodium ethoxide"`, `ghs_visible=true`, `confidence=.99`
- `label_status="missing/detached"`, `label_text=""`, `ghs_visible=false`, `confidence=1.0`

修复前 link 后 `label_check_conflict=None`、`label_status="missing/detached"`（取 conf 1.0 的 missing 行）；修复后实测 link 后 `label_check_conflict=True`、`label_status="conflict"`。`evaluate_risk` 的 reagent 结果：

- 修复前：`uncertain`，evidence `容器试剂身份未确认，不能确认标签管理风险`
- 修复后：`uncertain`，evidence `同一容器的标签预检查结果互相冲突，不能确认标签问题`，uncertainty `present/readable 与 missing/detached/illegible 冲突，需二次复核`

即 risk_068 现在挂在**冲突**分支（`src/risk_rules.py:1630`），而不是靠身份门兜底；即使假设去掉身份门，它也不会被 confirmed（见 §4 的影子检查）。

## 4. 独立重放 140 份 final dev facts

口径：读取 `reports/risk_parallel/clean_synthetic_dev_eval_final/multi/*_report.json` 的 `config.risk_facts[0].facts`（140 份都有 facts；标签 `reports/risk_parallel/clean_synthetic_dev_labels.csv`：118 normal、22 risk），分别调用：

- 修复前：`git show 652e63d:src/risk_rules.py` 的 `evaluate_risk(facts)`
- 修复后：当前工作区 `src/risk_rules.py` 的 `evaluate_risk(facts)`

结果（只读离线重放，不是重跑模型，也不涉及 blind_v1）：

- **confirmed 集合逐样本零变化**：140/140 相同；没有任何新 confirmed，也没有丢已有 confirmed。
- normal 样本中有任意 confirmed 的样本：**7 → 7（无新增 normal FP）**。
- positive 样本中 target class confirmed：**9 → 9（无丢失）**。
- 有变化的只有 2 个 normal 样本，且只是**新增 `reagent_management` 的 `uncertain`**（不是 confirmed、不是 warning）：`commons_054`、`risk_105` ——它们同样含 present + `missing/detached` 多条标签检查，修复后正确进入冲突分支。若之后跑 abstain 指标会有 +2 的 normal uncertain，但不是 FP。
- 额外影子检查（**未改代码，只在内存中去掉身份门**）：在已包含本次 conflict 修复的规则上模拟 `未确认试剂` 身份门被移除，140 份 facts 的 confirmed 集合与当前**零差异**（`diffs=[]`）；修复前同样模拟会额外把 `risk_068` 变 confirmed。说明本次 conflict 修复确实先封住了 risk_068 这个反例。**这不等于同意移门**：身份门仍必须保留，后续窄豁免另议。

## 5. 测试

- `tests/test_risk_rules.py -k conflict`：5 passed（含新用例）
- `tests/test_risk_rules.py`：**146 passed**
- 全量 `tests`：**814 passed, 2 xfailed, 3 warnings in 22.24s**
- 测试运行前后 `git diff --numstat` 仍只有 DS-B 的 `src/risk_rules.py 7/0`、`tests/test_risk_rules.py 20/0`；DS-A 未改代码。

## 6. 最终意见与保留

**通过**。conflict 归一化修复最小、方向正确，且 `risk_068` 已变冲突 uncertain；140 dev facts 无新增 normal confirmed FP。
**但（1）身份门必须保持原样，不能因这次通过而移门**：本次只是清理了“前置阻塞”，不是对未确认身份门窄豁免的实现或批准。（2）如以后做窄豁免，需独立开关/影子 A/B、只针对 `RR-REAGENT-LABEL-001`、满足 trusted precheck + complete + region_visible + ghs=false + conf≥.7 + 容器证据 gate 全部条件，**绝不碰 open/位置/化学身份**；并且先补足 regression。（3）非阻塞的后续观察：`_adopt_orphan_reagent_checks` 的 statuses 判定（约 730-735 行）仍用原始字符串，未复用本次归一化（目前 140 facts 未出现新的 confirmed 异常）；可作为下一小修单独处理，不要混进本 diff。（4）`blind_002/013` 的 7→5 挽回仍是离线假设，不是新 blind 结果，不得重跑 blind_v1 调参。

DS-B 补充统计的确认：其 140 facts 回放报告 abstain 57→59 与我独立观察到的 `commons_054`、`risk_105` 两个 normal 样本各新增 1 条 `RR-REAGENT-LABEL-001` uncertain 完全一致；这两条是更保守的冲突 abstain，不是 confirmed、不是 warning、不计 normal FP。**+2 abstain 可接受**；不改变“仅通过 conflict 归一化、身份门仍不能移”的结论。

签署：DS-A（2026-12-18）

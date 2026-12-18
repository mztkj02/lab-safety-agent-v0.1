# 未确认试剂窄豁免（默认 off）复核

日期：2026-12-18
复核人：DS-A
复核基线：1218noon `HEAD = ba4f4dc`（冲突归一化已合入）
复核对象：工作区未提交 diff，`src/risk_rules.py` +75/-4、`tests/test_risk_rules.py` +117（`git diff --stat` 合计 +188/-4）。

## 结论

**通过，可从 DS-A 复核角度提交到 1218noon；但必须保持默认 off、opt-in，不得据此宣称已启用或已泛化。** 本次通过只覆盖“未确认试剂窄豁免草案”的实测 diff；blind_v1 不重跑，不因 blind_v1 saved facts 新增 3 条或重复 confirmed 再加任何条件。

## 1. 范围/默认开关审查

- 新增 `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`，只有值 ∈ `{1,true,on,yes}` 为 true；代码其余位置未出现该 env（仅 `_unconfirmed_label_exemption_enabled()` 读取），没有 config/默认值开启它。
- 唯一行为改动在 `_reagent_rule.add_label` 原有的 `if status == "confirmed" and "未确认" in _norm(item.get("name")):` 身份门内：满足 `narrow_exempt` 才保留 confirmed；否则原样走 uncertain/原 evidence。`add_label` 仅用于 `RR-REAGENT-LABEL-001`。
- 没有改 `_reagent_rule` 的 `RR-REAGENT-OPEN-001`、位置、化学身份、conflict、GHS 分支；没有改其他 rules、thresholds、prompt、pipeline。新增 helper/cue 只在 narrow_exempt 中调用（`_reagent_container_evidence(item)`、`not _fuel_like_container(item)`），不改变 off 路径。
- 新增测试/代码没有样本 id、路径或 blind 样本串（grep 无 `blind_`/`risk_068`/`commons_054`/`risk_105`/path），无样本特判。

`narrow_exempt` 实际条件全部具备且为 AND：`env on` + `label_source == "label_precheck"` + `label_trusted` + `checked (complete/all_sides)` + `label_region_visible`（内部已 `is True`）+ `ghs_visible is False` + `_enough(label_confidence)`（≥.7）+ `_reagent_container_evidence(item)` + `not _fuel_like_container(item)`。ghs None/True、未完整、region 不可见、conf<.7、非 label_precheck/untrusted、烧杯/量筒/洗瓶/喷雾瓶/酒精喷壶/塑料桶等均被测试为 uncertain；`risk_068` conflict 仍 uncertain。

## 2. 独立回放（只读、未重跑 blind_v1）

- 基线：`git show HEAD:src/risk_rules.py`（`ba4f4dc`，含 conflict 归一化，不含本 narrow diff）。
- 对象：`reports/risk_parallel/clean_synthetic_dev_eval_final/multi/*_report.json` 的 140 份 `config.risk_facts[0].facts`；标签 `reports/risk_parallel/clean_synthetic_dev_labels.csv`。
- **env 未设置（默认 off）的 140 份 `evaluate_risk` 结果与 HEAD 基线逐样本 full findings 完全相等：True（140/140）。**
- **env=1 的 140 份 findings 与基线逐样本 full findings 仍完全相同，changed = 0。** 独立统计：normal confirmed FP 7→7、positive target confirmed 9→9、normal warning 1→1、normal abstain 50→50、positive abstain 9→9（总 abstain 59→59）。无新增 confirmed、无删除 confirmed、无新增 warning；`risk_068`/`commons_054`/`risk_105` 的 conflict 仍 uncertain。
- 结论：在 140 份 final dev facts 上该豁免是严格 no-op，符合此前 dev 预注册条件、无 normal FP 新增；不构成“dev 召回提升”，只是安全性门限成立。dev 仅 1 个 reagent 正例，统计功效有限，所以继续默认 off/opt-in。

**blind_v1 saved facts 仅事后诊断（已看过，不得用于再加条件或调参；未重跑）：** 规则-only confirmed 3→8；新增 `RR-REAGENT-LABEL-001` confirmed 5 个 `blind_002/010/011/013/016`（均 GT reagent），无丢失。`blind_010/011/016` 的已存 full report 原本已有 FOCUSED-DS-REAGENT_MANAGEMENT confirmed，所以已存 full report 层面只有 `blind_002`、`blind_013` 从阴性变阳性（8→6 FN）；`blind_006/009` 保持。**DS-A 明确接受这 5 条 rules-only 新增，不把它限缩成只 002/013，也不因重复 confirmed 加 gate。** 该诊断不是新 blind 结果，不改变原 blind_v1/验收结论。

## 3. 重复 confirmed 证据与 sample-level 指标

`src/evaluate.py::load_predictions` 把同一报告的 findings 转为 `positive/abstain/...` 的 **set**（`positive.add(risk_type)`），后续逐类/sample-level 指标按集合比较；同一 risk_type 出现多条 confirmed（如既有 focused + 新增 rule）不会重复计 TP，也不改变 positive/negative 判定。故这 5 条 rules-only 新增对 sample-level 指标只体现为 002/013 的 2 个 FN 变 TP；010/011/016 只是多一条 confirmed 证据，**无需“仅记录”标志或额外过滤**。若 UI 展示嫌重复，可在展示层按 risk_type 去重，属另案，不能写进本豁免条件或依据 blind_v1 结果调整。

## 4. `open=True` 的既有行为

DS-B 报告指出：对合成 `未确认试剂` + `open=True`，当前 baseline 在 open 分支 `add(...)` 之后 `continue`（早于候选汇总）返回 `[]`，off/on 逐对象相等；不是本 diff 引入。我已用独立合成 facts 复现（off/on 均 `[]`）。**同意不在本窄豁免 diff 修它，另案处理**；不能把它当作本 diff 的回归，也不能因此改变 narrow_exempt 条件。说明：这使“open 仍 uncertain”在 *未确认试剂 name* 的合成路径不是实际 baseline 形态（实际是无 finding）；但 open 分支代码未变、无 confirmed 新增，符合“只影响 RR-REAGENT-LABEL-001”。

## 5. 测试

- `pytest -k unconfirmed_reagent_label_exemption`：20 passed（DS-B 日志；我也跑了该子集为 20 passed）。
- `tests/test_risk_rules.py`：166 passed（DS-B 报告）。
- 独立全量 `pytest tests`：**834 passed, 2 xfailed, 3 warnings in 16.85s**；`git diff --check` 通过。
- git status 仅 `src/risk_rules.py`、`tests/test_risk_rules.py` 两个 modified；DS-A 未改代码，只写本复核报告。

## 6. 最终意见

**DS-A 通过本 diff，可提交 1218noon。** 交付必须是默认关闭的 opt-in 草案；`SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION` 不得在默认配置启用。后续若要在 blind_v2/新 dev 上评估，应单独立项做影子 A/B；不得重跑 blind_v1 调参，不得根据 blind_v1 saved facts 的 5 条新增或 3 条重复 confirmed 改门。`open=True` 返回 `[]` 的既有问题另案记录，不阻塞本窄豁免。

签署：DS-A（2026-12-18）

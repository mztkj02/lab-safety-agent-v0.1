# Default-off 未确认试剂标签窄豁免 — 实现/验证记录

- 分支/基线：`1218noon`, HEAD `ba4f4dc`（含 slash conflict 归一化修复）；工作树修改，未提交。
- 改动：`src/risk_rules.py`、`tests/test_risk_rules.py`（2 files, 188 insertions, 4 deletions）。
- 开关：`SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`，默认 **off**；仅 `1/true/on/yes` 打开；未改默认配置/策略。
- 已获 DS-A 方案同意；本文件记录落盘后的实际代码与数字，等 DS-A 审实际 diff。

## 生效范围

仅在 `_reagent_rule()` 内 `add_label()` 的原有
`status == "confirmed" and "未确认" in name` 身份门，新增 `narrow_exempt` 才允许保留 confirmed：

必须同时满足：

1. env `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION` on
2. `label_source == "label_precheck"` 且 `label_trusted`
3. `checked`（`label_check_complete is True` 或 `all_sides_checked is True`）
4. `label_region_visible is True`
5. `ghs_visible is False`（`None`/`True` 均不通过）
6. `_enough(label_confidence)`（≥ 0.7）
7. `_reagent_container_evidence(item)` 通过，且 `not _fuel_like_container(item)`

未改 `open`/位置/化学身份/conflict/GHS 分支；只作用于 `RR-REAGENT-LABEL-001`。

新增本地 helper（按 v0.13 同名函数逻辑移植，供窄门使用）：`_REAGENT_STRONG_CUES`、
`_REAGENT_WEAK_VESSELS`、`_FUEL_LIKE_CUES`、`_item_text`、`_reagent_container_evidence`、
`_fuel_like_container`、`_unconfirmed_label_exemption_enabled`（env 读取）。未整文件引入 v0.13。

## 测试（落盘后）

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py -q -k 'unconfirmed_reagent_label_exemption'
# 20 passed, 146 deselected in 0.37s
.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py -q
# 166 passed in 0.29s
.\.venv\Scripts\python.exe -m pytest -q --tb=short
# 834 passed, 2 xfailed, 3 warnings in 23.07s
```

新测试覆盖：默认 off（含 `0`）、on 且全满足（illegible / missing-detached / all_sides）、
source 非 label_precheck / manual 等 trusted 但非此 source、untrusted、complete false、
region false、ghs true、ghs None、conf .69、烧杯/量筒/洗瓶 weak vessel、
喷雾瓶/酒精喷壶/塑料桶 fuel-like、open 不变、risk_068 conflict 仍 uncertain。
`git diff --check` 通过。日志：`reports/fusion/narrow_exemption_pytest.txt`、
`narrow_exemption_tests_targeted.txt`、`narrow_exemption_tests_risk_rules.txt`。

**open 备注**：现有代码在“名称含未确认 + open=True”的 open 分支 `add()` 后 `continue`（先于
候选汇总），本合成用例 off/on 都为 []（on==off 逐对象相等）；本次未改 open，未产生 confirmed，
也未尝试修复既有 open 行为。该行为符合“不改 open”的范围。

## 140 final dev facts 实际开关 off/on 回放

方式：读取 140 份 `clean_synthetic_dev_eval_final/multi/*_report.json` 的
`config.risk_facts[0].facts`，分别以 env off/on 调当前 `risk_rules.evaluate_risk`；
off 与 `git show HEAD:src/risk_rules.py`（修复 baseline）逐样本 full findings 完全相等。

| 指标 | baseline/off | on |
|---|---:|---:|
| confirmed samples | 17 | 17 |
| normal confirmed FP | 7 | 7 |
| positive target confirmed | 9 | 9 |
| abstain samples | 59 | 59 |
| warning samples | 1 | 1 |

- changed samples = **0**（无新增/丢失 confirmed）。on 无任一数字变化。
- `risk_068` on: `RR-REAGENT-LABEL-001` 仍 uncertain，evidence 为标签冲突分支；`commons_054`、`risk_105` 同样仍为 conflict/uncertain，未误 confirmed。
- dev 仅 1 个 reagent 正例，低功效；继续默认 off，不宣称泛化已验证。

## blind_v1 事后诊断（不是新盲测、未用于调参）

只对已存 19 份 `real_ehs_blind_v1/multi/*_report.json` 的 facts 做离线
`evaluate_risk`（不是重跑 pipeline；未重跑 blind_v1）：

- baseline/off：confirmed 3 样本 → on：8 样本；新增 `RR-REAGENT-LABEL-001` confirmed 5 个：
  `blind_002, blind_010, blind_011, blind_013, blind_016`；无丢失。
- 5 个均 GT reagent_management；`blind_010/011/016` 的已存 full report 本来已有
  `FOCUSED-DS-REAGENT_MANAGEMENT` confirmed 的 reagent finding（已阳性样本），
  `blind_002/013` 是之前 full report 未报出的两个样本。
- 本次影子/诊断是 post-hoc diagnostic，not used for tuning，not a new blind result；
  未因此加/减条件。`blind_006/009` 原 confirmed 保持。
- 回放明细日志：`reports/fusion/narrow_exemption_replay.txt`。

## 复核要点

1. 默认 off，无配置默认开启；off output == baseline。
2. 只改 `add_label` 身份门 + 新开关 + v0.13 容器 helper + 新测试。
3. 任一条件不满足 → 原路径仍 uncertain；open/conflict/GHS 等不被豁免绕过。
4. 140 dev：confirmed 17→17 / normal FP 7→7 / positive target 9→9 / abstain 59→59 / warning 1→1，
   0 changed。
5. blind_v1 只作为事后诊断披露，不作调参依据。

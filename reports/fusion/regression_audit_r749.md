# Regression Audit r749 — task-109

**结论（仅回归测试层面）：PASS** — 最新 HEAD `79896c7` 工作树全量 pytest：**2178 passed, 2 skipped, 2 xfailed, 0 failed, 0 error**；同 HEAD clean worktree：**2177 passed, 3 skipped, 2 xfailed, 0 failed, 0 error**。差异恰为 clean checkout 缺少被忽略的 `yolo11n.pt` 导致 1 个额外 skip（`tests/test_benchmark_streaming.py:37`）。**测试通过 ≠ 模型精度/验收**。

- 审计人：`regression-r749`（CommandCode）；任务：`task-109`
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`（branch `1218noon`）
- 报告生成时间：2026-12-19T22:18:19+08:00（审计约 21:49–22:18 +08:00）
- 写入边界：仅写本报告 `reports/fusion/regression_audit_r749.md`、`reports/fusion/regression_audit_r749.json`；日志/脚本在 `D:\XHHinfo\tmp\regression_audit_r749\`。**未改 src/tests/scripts/configs，未 git commit，未动主工作树内容；两个临时 worktree 已安全移除。**
- 并发：审计期间其他队友继续提交，HEAD 从 `834143d` → `23881d2` → `79896c7`；最新工作树与 clean worktree 都已在最终 `79896c7` 复跑。状态清单是 `2026-12-19T22:12:25+08:00` 的快照。

## 1. 全量 pytest 结果

| 目标 | HEAD | 命令（工作区/工作树为 cwd） | exit | wall | pytest 计时 | 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| 工作树初跑 | `834143d` | `.venv\Scripts\python.exe -m pytest -q` | 0 | 46.53s | 44.88s | **2161 passed, 2 skipped, 2 xfailed**, 3 warnings |
| 工作树初跑复跑 | `834143d` | 同上 `-q -rs` | 0 | 36.22s | 34.88s | 2161 passed, 2 skipped, 2 xfailed, 3 warnings |
| clean worktree 首轮 | `834143d` | `PYTHONPATH=<tmp>\wt ... -m pytest -q` | 0 | 37.99s | 36.17s | 2160 passed, 3 skipped, 2 xfailed, 3 warnings |
| clean worktree 首轮复跑 | `834143d` | 同上 `-q -rs` | 0 | 35.87s | 34.46s | 2160 passed, 3 skipped, 2 xfailed, 3 warnings |
| clean worktree 中间复跑 | `23881d2` | 同上 `-q -rs` | 0 | 34.73s | 33.39s | 2160 passed, 3 skipped, 2 xfailed, 3 warnings |
| **工作树最新（含 heatstate 17 tests）** | **`79896c7`** | `.venv\Scripts\python.exe -m pytest -q -rs` | 0 | 44.45s | 42.80s | **2178 passed, 2 skipped, 2 xfailed**, 3 warnings |
| **clean worktree 最新** | **`79896c7`** | `PYTHONPATH=<tmp>\wt ... -m pytest -q -rs` | 0 | 41.52s | 39.67s | **2177 passed, 3 skipped, 2 xfailed**, 3 warnings |

- 所有运行 `failed=0, errors=0`。收集总数：`834143d`/`23881d2` 为 2165（2161+2+2 或 2160+3+2）；`79896c7` 为 2182（2178+2+2 / 2177+3+2）。
- 时间：初始工作树 run1 21:58:01 完成；final 工作树 rerun 22:09:17 完成；final clean rerun 22:11:27 完成。

### skip / xfail / warning 明细

- **skip（工作树 2 项，所有运行相同）**：`tests/test_server_api.py:246` — `test_report_frame_rejects_file_symlink_outside[media]`、`[correction]`；Windows 无创建符号链接权限（`WinError 1314`），环境限制，未实际执行该断言。
- **clean 额外 skip（1 项）**：`tests/test_benchmark_streaming.py:37` — `local yolo11n.pt is unavailable`；该 ignored 模型只在主工作树存在，clean checkout 没有；主工作树中此测试实际运行并通过。
- **xfail（2 项，strict，既有）**：`tests/test_combined_expert_audit.py:217::test_error_is_cleared_after_successful_expert_retry`（`LabYoloDetector._error` 在后续 expert 成功后未清除）、`:233::test_hard_override_is_applied_on_expert_success_path`（expert 成功路径未调用 `apply_override`，hard override 仅单模型路径生效）。该文件在 `43d7a48..HEAD` 未被改动，属既有已知工程 bug，仍按预期 xfail。
- **warning（3 项）**：`src/calibration.py:134` 的 `np.trapz` DeprecationWarning（来自 `tests/test_iter_forecast_evolution.py`）；非阻塞、与本次无关。

## 2. HEAD 与 git log

审计开始时 `git log --oneline -8`：

```
834143d Add KimiCode AI weak bboxes for 13 missing human-confirmed containers (not human GT)
fc01db9 Fix per-tag frame rollup in policy-gate-on-A4 adapter and regenerate outputs/docs
4c8306d Add object GT v2 (17 imgs/GT85), GT243 scene metrics, and policy gate adapter on A4 (20/22 Kimi agreement)
ef9f740 Update docs for AI risk labels v1; inspect gt243/objectGT outputs
909f1f5 Add structured AI risk labels v1 from Kimi 45-image audit (AI not gold) and review list
71f1e39 Add heat specialist round2 negative result and executable shadow risk policy gate (57 tests)
a8239da Add KimiCode normal30 policy review under user definitions (4 true/12 false/6 human; AI not gold)
95adb5b Add KimiCode 45-image 7-risk-type visual audit (19 yes/17 images; AI not gold) and docs
```

审计结束（报告生成时）`git log --oneline -8`：

```
79896c7 Add user-3B 15s residual active-heat state machine (17 tests) and policy-gate integration
23881d2 Add KimiCode AI weak bboxes for 19 missing Kimi-reviewed containers (not human GT)
834143d Add KimiCode AI weak bboxes for 13 missing human-confirmed containers (not human GT)
fc01db9 Fix per-tag frame rollup in policy-gate-on-A4 adapter and regenerate outputs/docs
4c8306d Add object GT v2 (17 imgs/GT85), GT243 scene metrics, and policy gate adapter on A4 (20/22 Kimi agreement)
ef9f740 Update docs for AI risk labels v1; inspect gt243/objectGT outputs
909f1f5 Add structured AI risk labels v1 from Kimi 45-image audit (AI not gold) and review list
71f1e39 Add heat specialist round2 negative result and executable shadow risk policy gate (57 tests)
```

| HEAD | 何时/变化 | pytest 覆盖 |
| --- | --- | --- |
| `834143d` | 审计起点（21:57 初跑）；KimiCode 13 张 missing 人工确认容器的 AI 弱框（非人工 GT） | 工作树初跑 2161 pass；clean 首轮 2160 pass |
| `23881d2` | 约 21:58 由队友提交；`834143d..23881d2` = 6 个 `reports/fusion` 文件（+330/-1），**无 src/tests/scripts/configs 变化** | clean worktree 在 `23881d2` 复跑：2160 pass/3 skip；与 `834143d` 完全一致 |
| `79896c7` | 约 22:08 由 heatstate 队友提交；`23881d2..79896c7` = 6 文件（+425/-1）：`src/heat_activity_state.py`(+204)、`tests/test_heat_activity_state.py`(+187, 17 tests)、`reports/fusion/heat_activity_state_r749.md`(+25) 及 3 个状态/文档更新 | 工作树 22:09 复跑 2178 pass/2 skip/2 xfail；clean 22:11 复跑 2177 pass/3 skip/2 xfail |

## 3. 新测试与既有行为核对

| 新测试文件 | 收集数 | 最后改动提交 | 状态/结果 |
| --- | --- | --- | --- |
| `tests/test_risk_policy_profile.py` | 73 | `ff85e15` | present at 43d7a48? no; added before 834143d; all passed |
| `tests/test_risk_policy_gate.py` | 57 | `71f1e39` | present at 43d7a48? no; added before 834143d; all passed |
| `tests/test_record_heat_annotations.py` | 57 | `a137243` | present at 43d7a48? no; added before 834143d; all passed |
| `tests/test_autonomous_risk_shadow.py` | 43 | `8f56dd3` | present at 43d7a48? no; added before 834143d; all passed |
| `tests/test_heat_activity_state.py` | 17 | `79896c7` | appeared mid-audit as untracked; committed mid-audit; not in initial 2161/test total; included in latest 79896c7 working-tree run (2178 passed) and clean run (2177 passed) |

- 关联新源码：`src/risk_policy_profile.py`（`ff85e15`）、`src/risk_policy_gate.py`（`71f1e39`）、`src/autonomous_risk_shadow.py`（`8f56dd3`）、`src/heat_activity_state.py`（`79896c7`）。
- 另有 2 个既有 bbox 测试文件也纳入定向子集：`tests/test_record_bbox_confirmations.py` 13、`tests/test_lab_items_bbox_fail_closed.py` 7。
- **定向子集**：6 文件一起跑 `pytest -q` → **250 passed in 2.15s**（退出 0，wall 3.25s；`tmp/new_tests_subset.txt`）。250 = 230 新测试 + 20 既有 bbox 测试，全部通过。
- **总数演进**：`43d7a48` collect-only = **1935**（退出 0，5.96s）；`23881d2` = 2165；`79896c7` = **2182**。增量 247 = 四个先增测试文件 230（73+57+57+43）+ heatstate 17。
- **结论**：新增/相关测试全部通过（无新 skip/xfail）；既有 skip 都是环境原因，xfail 是既有 strict 预期失败；工作树与 clean worktree 均无失败，未见新测试对既有行为造成回归。注意 `tests/test_risk_policy_profile.py` 归属测试文件提交 `ff85e15`，`policy gate` 为 `71f1e39`，heat ingest 为 `a137243`，autonomy shadow 为 `8f56dd3`，heatstate 为 `79896c7`。

## 4. Clean worktree 结果与差异

- 创建：`git -C <workspace> -c advice.detachedHead=false worktree add --detach D:\XHHinfo\tmp\regression_audit_r749\wt <HEAD>`；首次在 `834143d`，后检出 `23881d2`，最后重建于 `79896c7`。使用主工作区 `.venv` 解释器 + `$env:PYTHONPATH=<worktree>`，在 worktree cwd 运行。
- **结果对比**：
  - 初始（`834143d`）：工作树 2161 passed / 2 skipped vs clean 2160 passed / 3 skipped；xfail 2、warning 3、failed 0 相同。clean 多 1 个 `test_benchmark_streaming.py:37`（缺 ignored `yolo11n.pt`）。
  - 最终（`79896c7`）：工作树 2178 passed / 2 skipped vs clean 2177 passed / 3 skipped；xfail 2、warning 3、failed 0 相同；差值同样只是该 yolo11n.pt 测试。clean 的 2177 = 2160 + 17 heatstate tests，说明两端都包含 heatstate。
- **cleanliness 观察**：
  - 早期 worktree（`834143d`/`23881d2`）曾出现 `git status` 35 个 tracked `.py` 显示 ` M`，逐行为 CRLF-only；`git diff --ignore-cr-at-eol --numstat` 为 0 行，内容等价。系全局 `core.autocrlf=true` 下的换行转换产物。
  - 最终 fresh worktree（`79896c7`）：`git status --porcelain` 为 **0 条**，`git diff --ignore-cr-at-eol --numstat` 为 0 行；无内容差异。
- **安全清理**：`git -C <ws> worktree remove --force D:\XHHinfo\tmp\regression_audit_r749\wt`（及 `...\rollback_wt`）均退出 0，路径确认不存在；`git worktree prune` 后 `git worktree list` 仅剩主工作区 `79896c7 [1218noon]` 和既有 `D:/XHHinfo/tmp/lab-v013-core 30c1e9e (detached)`。主工作区 HEAD 保持 `79896c7`。

## 5. 回滚抽查证据

`git rev-parse --verify <short>^{commit}` + `git cat-file -t` + `git rev-parse <short>^{tree}` 结果：

| short | full commit | type | tree | 时间 | subject | 是 HEAD 祖先 |
| --- | --- | --- | --- | --- | --- | --- |
| `b5dcab7` | `b5dcab76d22e9aa06e54c9a12840e8d43a66a4dc` | commit | `faa56fc27b11...` | 2026-12-19 13:44:02 +0800 | Add guard confidence and abstention reporting replay prototype with tests | True |
| `e0f8757` | `e0f87573131be68868d1b586778129481ebd1eb5` | commit | `c550a9ba9953...` | 2026-12-19 15:37:59 +0800 | Add distilled student confidence sweep: best F1 still below COCO-s baseline | True |
| `43d7a48` | `43d7a48aaf5f03950e036bedafa136414642661b` | commit | `1241001e95f9...` | 2026-12-19 18:52:53 +0800 | Add object-level human GT v1, GT245 eval, and dual-path async prototype results | True |
| `834143d` | `834143dba3ebb8846130ed0368bccdf363e59f09` | commit | `26bc006147be...` | 2026-12-19 21:53:51 +0800 | Add KimiCode AI weak bboxes for 13 missing human-confirmed containers (not human GT) | True |
| `23881d2` | `23881d281d5387ac312821a38e9405a0bc521296` | commit | `fcb799d20e99...` | 2026-12-19 21:58:19 +0800 | Add KimiCode AI weak bboxes for 19 missing Kimi-reviewed containers (not human GT) | True |
| `79896c7` | `79896c7accc782e54fc8eaaab722ad211e2d5ccc` | commit | `968168b62a5a...` | 2026-12-19 22:08:54 +0800 | Add user-3B 15s residual active-heat state machine (17 tests) and policy-gate integration | True |

- `git merge-base --is-ancestor <c> HEAD`：`b5dcab7`、`e0f8757`、`43d7a48` 均为 true；`git branch -a --contains` 均显示在 `1218noon`。`79896c7` 为当前 HEAD；`23881d2`、`834143d` 也在历史链上。
- **旧点 smoke**：临时 worktree `rollback_wt` 在 `43d7a48` 检出；运行 `pytest -q tests/test_repo_sanity.py tests/test_reagent_storage_rules.py tests/test_safety_agent.py` → **73 passed in 5.03s**（退出 0，wall 6.12s）。
- **旧点基线收集**：同 worktree `pytest --collect-only -q` → **1935 tests collected in 5.96s**（退出 0）。
- **文件级 restore 往返**（一次性 `rollback_wt` 基于 `43d7a48`，脚本 `tmp/roundtrip_check.py`）：
  - `src/risk_policy_profile.py` 在 `43d7a48` 不存在（`at_43d7a48_file_exists=False`）。
  - `git checkout 23881d2 -- src/risk_policy_profile.py` → 返回 0、文件存在；内容按 CRLF→LF 归一后的 sha256 前缀 `0e886a6c8b7ee7bf`，等于 blob `23881d2:src/risk_policy_profile.py` 的同前缀 → `match=True`。
  - `git rm -f --quiet src/risk_policy_profile.py` → 返回 0、文件不存在、`git ls-files` 空、该路径 cached diff 空；rollback worktree status 仍为 35 个 M（与创建时一致的 checkout 换行产物），该路径无残留内容改动。
  - 说明：`b5dcab7`、`e0f8757` 与 `43d7a48` 的 `src/` 相同；`43d7a48..HEAD` 的 `src/` 只新增 3 个模块（autonomous_risk_shadow / risk_policy_gate / risk_policy_profile），`tests/` 新增 4 个文件（230 tests）。本次回滚演练只在一次性 worktree 做，未 reset/clean 主工作区。

## 6. 快照 v2.0–v2.3 存在性与校验

位置 `reports/real_ehs_blind_v2_snapshots`；`git ls-files` 显示 21 个 tracked 文件（4 个快照目录 × 5 文件 + ERRATA）。主工作区逐文件校验：

| 目录 | manifest.version | snapshot_id | created_at | labels 行 | SHA256SUMS（主工作树） | is_gold | blind_metric_eligible |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `v20261219_provisional_human_override` | 2026-12-19.1 | `blind_v2_v20261219_provisional_human_override` | 2026-12-19T13:13:34+08:00 | 147 | 4/4 OK | false | false |
| `v20261219_provisional_human_override_r2` | 2026-12-19.2 | `blind_v2_v20261219_provisional_human_override_r2` | 2026-12-19T17:13:54+08:00 | 147 | 4/4 OK | false | false |
| `v20261219_provisional_human_override_r3` | 2026-12-19.3 | `blind_v2_v20261219_provisional_human_override_r3` | 2026-12-19T17:27:49+08:00 | 147 | 4/4 OK | false | false |
| `v20261219_provisional_human_override_r4` | 2026-12-19.4 | `blind_v2_v20261219_provisional_human_override_r4` | 2026-12-19T17:40:58+08:00 | 147 | 4/4 OK | false | false |

- **ERRATA**（`ERRATA_v2.2_v2.3.md`）：v2.2 (r3) 数据/哈希正确，但 README/AUTH/manifest 残留旧文案；**使用 v2.3 (r4) corrected 为最新内部非金标快照**，数据同 r3；旧 v2.0/v2.1/r2/r3 全部保留。4 个目录（base/r2/r3/r4）都实际存在且各含 `AUTHORIZATION_DECISION.md`、`README.md`、`SHA256SUMS.txt`、`snapshot_labels.csv`、`snapshot_manifest.json`；每个 manifest 有 `is_gold=false`、`blind_metric_eligible=false`。ERRATA 明确标注 r3=v2.2、r4=v2.3；base/r2 对应 v2.0/v2.1 按 ERRATA 的保留顺序理解（manifest 的 version 字段为权威 `2026-12-19.1..4`）。
- **主工作树校验**：4 个快照的 SHA256SUMS 各 4 项，**16/16 全部匹配**，每个 `snapshot_labels.csv` 147 行。
- **clean worktree 校验的重要发现（非测试失败）**：在最终 fresh clean worktree（`79896c7`）里 manifests/147 行都在、manifest JSON 的哈希通过，但每个快照的 `AUTHORIZATION_DECISION.md`、`README.md`、`snapshot_labels.csv` 共 **12/16 项 SHA256 不匹配**。原因：主工作树这些 md/csv 是 **CRLF** 字节（与 SHA256SUMS 一致），clean checkout 依 `.gitattributes` 的 `eol=lf` 写出 **LF**，于是哈希变化；内容仅换行差异。例：base `snapshot_labels.csv` 主工作树 87068 B/148 CRLF，干净检出 86920 B/0 CRLF；期望 `2b70cf50c72a...`，主工作树匹配，clean 得 `60d6af368027...`。
  - 影响：**快照自带的 SHA256SUMS 不能在干净 checkout 上复现**，只能在当前主工作树字节上通过。若需可移植校验，Lead 应决定是否对规范化字节重新生成/注明哈希；本次未改任何快照文件。

## 7. 未提交/未跟踪清单（22:12:25 快照，未 commit）

`git status --porcelain=v1`：**959 条 = 355 ` M` + 604 `??`**；无 staged/删除/重命名。修改按顶层：`reports` 354、`scripts` 1；未跟踪按顶层：`reports` 583、`data` 18、`scripts` 1、`tmp_chemist_eye_5` 1、`tmp_ds_lowap_a` 1。

- **已在审计期间提交、不在未提交清单**：`834143d`（human12 AI 弱框 3 文件）、`23881d2`（Kimi5 AI 弱框 3 文件）、`79896c7`（heatstate src/tests/report）。21:57 初次快照是 962（355 M + 607 ??），随后 Kimi5 3 文件提交使 ?? 从 607→604；heatstate 在 `79896c7` 提交后，最终未跟踪为 604、src/tests 均无 untracked。
- **scripts**：`M scripts/isfire_prep_r744.py`（20:12:17, 82,772 B）；`?? scripts/heat_specialist_pilot_r744.py`（19:30:39, 73,440 B）。
- **src / tests / configs / docs**：最终快照均无未提交修改或未跟踪文件（均已在 `79896c7` 提交）。
- **reports/fusion 修改（5）**：

- `M reports/fusion/isfire_prep_r744.json`
- `M reports/fusion/isfire_prep_r744.md`
- `M reports/fusion/labscope_video_smoke.json`
- `M reports/fusion/labscope_video_smoke.md`
- `M reports/fusion/shelf_audit_ui.md`

- **reports/fusion 未跟踪（13）**：

- `?? reports/fusion/bbox_reply_audit_r741.md`
- `?? reports/fusion/gui_usability_behavior_stdout.log`
- `?? reports/fusion/gui_usability_mobile_probe.json`
- `?? reports/fusion/gui_usability_mobile_probe.mjs`
- `?? reports/fusion/gui_usability_mobile_probe_stdout.log`
- `?? reports/fusion/gui_usability_mobile_shot.mjs`
- `?? reports/fusion/gui_usability_mobile_stdout.log`
- `?? reports/fusion/gui_usability_probe.py`
- `?? reports/fusion/gui_usability_pytest.log`
- `?? reports/fusion/gui_usability_result_390.png`
- `?? reports/fusion/gui_usability_settings_390.png`
- `?? reports/fusion/gui_usability_settings_probe.json`
- `?? reports/fusion/gui_usability_video_stdout.log`

- **其他 reports 未跟踪（583，按顶层最热组，前 12）**：
  - `reports/targeted_data`: 249
  - `reports/risk_parallel`: 115
  - `reports/commons_lab_candidates`: 30
  - `reports/chemeq25_v3`: 24
  - `reports/data_integrity`: 20
  - `reports/rfdetr_ab`: 19
  - `reports/flammable_recall`: 14
  - `reports/fusion`: 13
  - `reports/commons_lab_risk_candidates`: 11
  - `reports/streaming`: 10
  - `reports/combined_expert_audit`: 5
  - `reports/recall_boost`: 5
- **data 未跟踪（18 顶层条目）**：
  - `data/synthetic_risk_round2`: 6
  - `data/augmentation_candidates`: 2
  - `data/chemeq25`: 1
  - `data/chemeq25_clean`: 1
  - `data/chemeq25_v3_clean`: 1
  - `data/chemeq25_v3_clean_test_nodup`: 1
  - `data/commons_lab_candidates`: 1
  - `data/commons_lab_incident_candidates`: 1
  - `data/commons_lab_risk_candidates`: 1
  - `data/ctg2`: 1
  - `data/real_ehs_blind_v2_candidates`: 1
  - `data/targeted_candidates`: 1
- **最新关键文件（来自 `tmp/status_analysis.json` 的 mtime 排序摘录）**：

- `M` `reports/fusion/isfire_prep_r744.json` — mtime 2026-12-19T20:13:41+08:00, 469425 B
- `M` `reports/fusion/isfire_prep_r744.md` — mtime 2026-12-19T20:13:41+08:00, 24530 B
- `M` `scripts/isfire_prep_r744.py` — mtime 2026-12-19T20:12:17+08:00, 82772 B
- `??` `scripts/heat_specialist_pilot_r744.py` — mtime 2026-12-19T19:30:39+08:00, 73440 B
- `??` `reports/fusion/bbox_reply_audit_r741.md` — mtime 2026-12-19T17:37:45+08:00, 24051 B
- `M` `reports/fusion/labscope_video_smoke.json` — mtime 2026-12-19T00:53:59+08:00, 1802 B
- `M` `reports/fusion/labscope_video_smoke.md` — mtime 2026-12-19T00:53:59+08:00, 1279 B
- `??` `reports/fusion/gui_usability_settings_390.png` — mtime 2026-12-18T23:45:44+08:00, 36862 B
- `??` `reports/fusion/gui_usability_result_390.png` — mtime 2026-12-18T23:45:43+08:00, 84833 B
- `??` `reports/fusion/gui_usability_mobile_shot.mjs` — mtime 2026-12-18T23:45:30+08:00, 3712 B
- `??` `reports/fusion/gui_usability_mobile_probe.json` — mtime 2026-12-18T23:44:51+08:00, 6534 B
- `??` `reports/fusion/gui_usability_mobile_probe_stdout.log` — mtime 2026-12-18T23:44:51+08:00, 12496 B
- `??` `reports/fusion/gui_usability_mobile_probe.mjs` — mtime 2026-12-18T23:44:40+08:00, 3924 B
- `??` `reports/fusion/gui_usability_settings_probe.json` — mtime 2026-12-18T23:43:52+08:00, 4399 B
- `??` `reports/fusion/gui_usability_probe.py` — mtime 2026-12-18T23:43:39+08:00, 9011 B
- `??` `reports/fusion/gui_usability_mobile_stdout.log` — mtime 2026-12-18T23:41:28+08:00, 226 B
- `??` `reports/fusion/gui_usability_video_stdout.log` — mtime 2026-12-18T23:36:45+08:00, 3748 B
- `??` `reports/fusion/gui_usability_behavior_stdout.log` — mtime 2026-12-18T23:36:29+08:00, 3772 B
- `??` `reports/fusion/gui_usability_pytest.log` — mtime 2026-12-18T23:36:08+08:00, 204 B
- `M` `reports/fusion/shelf_audit_ui.md` — mtime 2026-12-18T23:02:34+08:00, 2109 B

- **Lead 提交建议（仅清单，不代提交）**：
  - 较明确应纳入：`scripts/isfire_prep_r744.py`（M）、`reports/fusion/isfire_prep_r744.{json,md}`（M）、`scripts/heat_specialist_pilot_r744.py`（??）、`reports/fusion/bbox_reply_audit_r741.md`（??，ERRATA 引用）。
  - 需选择性决定：`reports/fusion/labscope_video_smoke.{json,md}`（M）、`reports/fusion/shelf_audit_ui.md`（M）、`reports/fusion/gui_usability_*` 12 个文件（??，含 probe 脚本、stdout log、json、png 证据，可能只提交摘要/成品而非全部日志）。
  - 需谨慎/可能不提交：`data/` 18 个未跟踪顶层条目（合成/清洗数据等）、`reports/` 其余 570 个未跟踪条目（targeted_data 249、risk_parallel 115、commons_lab_candidates 30、chemeq25_v3 24 等，多为评测/训练产物）、`tmp_chemist_eye_5/`、`tmp_ds_lowap_a/`、`reports/events.sqlite3` 等生成物。完整清单见 `tmp/status_analysis.json` 与当时 `git status --porcelain=v1`。
  - 本报告 `.md/.json` 两个文件在快照之后写入，会额外增加 2 个未跟踪文件（不包含在上面 604 中）。

## 8. 限制与边界（必读）

1. **测试通过 ≠ 模型精度/安全验收/盲测指标**。本次没有跑任何模型推理、精度评估、验收或盲测；Kimi AI 弱框不是人工 GT，测试通过也不代表框准。
2. **环境 skip**：2 个 `test_server_api.py` 符号链接测试因 Windows 权限未实际执行；clean checkout 额外跳过 `yolo11n.pt` 流式测试，因此该环境/模块未被覆盖。2 个 strict xfail 是既有已知 bug，不算通过。warning 为 NumPy trapz 弃用。
3. **快照校验可移植性问题**（见第 6 节）：main 16/16 通过，clean checkout 因 md/csv CRLF→LF 只有 4/16（manifest）通过；未修改快照。
4. **状态是移动快照**：审计期间 HEAD 两次前移、heatstate 文件先 untracked 后提交；最终跑测均覆盖 `79896c7`，但之后队友的新写入、22:12:25 之后的状态变化不在本报告内。报告自身 +2 untracked 也未计入 604。
5. **时间**：耗时为本机 wall/pytest 计时，受缓存和并发影响在 34–46s 间波动；每个 HEAD 的 counts 在各次复跑间一致（除 clean 的 yolo skip）。
6. **clean worktree**：用主 `.venv` + `PYTHONPATH` 运行而非独立 venv；ignored models/data 缺失；早期 35 个 CRLF-only M 经忽略换行的 diff 为 0，最终 fresh worktree status 0。不是字节级隔离环境。
7. **回滚范围**：只验证对象类型、祖先关系、旧 commit 检出、73 smoke tests、1935 收集基线和 1 个文件恢复往返；不是完整部署回滚演练，不代表旧版本可完全替代当前版本。
8. 未做任何代码修复（无失败需要诊断/修复），也未触碰主工作区源代码。

## 9. 临时证据文件

`D:\XHHinfo\tmp\regression_audit_r749\`：`wt_pytest.txt`、`wt_meta.txt`、`wt_pytest_rs.txt`、`wt_rs_meta.txt`、`wt2_pytest_rs.txt`、`wt2_meta.txt`、`clean_pytest*.txt`、`clean*_meta.txt`、`clean2_pytest_rs.txt`、`clean2_meta.txt`、`clean3_pytest_rs.txt`、`clean3_meta.txt`、`new_tests_subset.txt`、`status_short.txt`、`status_analysis.json`、`snapshots_main.json`、`snapshots_cleanwt2.json`、`verify_snapshots.py`、`compare_snapshot_bytes.py`、`roundtrip_check.py`、`analyze_status.py`、`build_report.py`。

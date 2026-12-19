# 最新 HEAD 全量回归 / clean worktree / 快照 SHA / 回滚抽查（r752）

**结论（仅回归测试与工件校验层面）：PASS** — 最新 HEAD `59f454b` 工作树全量 `pytest -q`：**2222 passed, 2 skipped, 2 xfailed, 0 failed, 0 error**（pytest 32.77s / wall 33.96s / exit 0）；同 HEAD clean detached worktree：**2220 passed, 3 skipped, 2 xfailed, 0 failed, 0 error**（pytest 30.92s / wall 32.17s / exit 0）。两端差值恰为 **+2 passed、−1 skipped**：未提交的 `tests/test_autonomous_risk_orchestrator.py` 新增 1 个通过测试（工作树 44 vs clean 43），加 ignored `models/yolo11n.pt` 只在主工作树存在，使 `tests/test_benchmark_streaming.py:37` 在主树通过、在 clean 跳过。r6 快照 `SHA256SUMS.txt` **6/6**、r5 **6/6**、旧 r1–r4 各 **4/4**（合计 28/28），r6 CSV **147 数据行 × 44 列**、flags 全 false，r5 **147 行 × 28 列**；旧快照 git 状态/diff 为 0。回滚旧稳定点 `b5dcab7`/`e0f8757`/`43d7a48`/`834143d`/`23881d2`/`79896c7` 及新里程碑/`HEAD` 对象与祖先关系均有效；`43d7a48` 临时检出 smoke **73 passed**、收集 **1935 tests**；`scripts/replay_orchestrator_structured_r751.py` 在 HEAD 临时 worktree 运行 exit 0、输出与已提交版本一致（48/48 槽、37/37 帧）。

> **测试通过 ≠ 模型精度、召回/FPR、现场安全或产品验收。** r6 是 **non-gold、blind_metric_eligible=false** 的内部 AI 视觉复审候选快照，不是金标、不是验收、不是公开发布许可。回放也只是 post-hoc dev shadow wiring 验证。详见第 6 节限制。

- 任务：`task-123`；执行者：`regression-r752`；工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；分支 `1218noon`；HEAD `59f454b0b44296a47fd56bfe8027354d1b16596b`（审计全程未变）。
- 审计窗口：`2026-12-20T00:53:25+08:00` 开始，`2026-12-20T01:02:33+08:00` 末次状态复核；报告写入约 `01:04`。
- 写入边界：只写 `reports/fusion/regression_audit_r752.md`、`.json` 及 `D:\XHHinfo\tmp\regression_r752\` 下日志/临时 worktree；**未编辑 src/tests/scripts/configs，未 git commit，未 reset/clean 主工作树，未改快照**。三个临时 worktree（`clean_wt`、`rollback_wt`、`replay_wt`）均已安全移除。

## 1. 全量 pytest（工作树 + clean HEAD worktree）

解释器 `D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe`（Python 3.12.14，pytest 9.2.0）。工作树命令在仓库根运行；clean 运行以 `D:\XHHinfo\tmp\regression_r752\clean_wt` 为 cwd，未设 `PYTHONPATH`（warning 堆栈显示导入的是 `clean_wt\src\calibration.py`）。

| 运行 | 代码 | 命令 | exit | wall | pytest 计时 | 结果行（pytest 尾行） |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 工作树初跑 | 主工作区（HEAD+未提交改动） | `.venv\Scripts\python.exe -m pytest -q` | 0 | 33.96s | 32.77s | **2222 passed, 2 skipped, 2 xfailed, 3 warnings in 32.77s** |
| 工作树复跑（取 skip 明细） | 同上 | `.venv\Scripts\python.exe -m pytest -q -rs` | 0 | 未单记 | 33.91s | **2222 passed, 2 skipped, 2 xfailed, 3 warnings in 33.91s** |
| clean worktree 首跑 | detached `59f454b` | `<主区>\.venv\Scripts\python.exe -m pytest -q`（cwd=`clean_wt`） | 0 | 32.17s | 30.92s | **2220 passed, 3 skipped, 2 xfailed, 3 warnings in 30.92s** |
| clean worktree 复跑（取 skip 明细） | 同上 | 同上 `-m pytest -q -rs` | 0 | 未单记 | 33.58s | **2220 passed, 3 skipped, 2 xfailed, 3 warnings in 33.58s** |

- 日志：`D:\XHHinfo\tmp\regression_r752\pytest_working_tree.log`（完成 00:54:43）、`pytest_working_rs.log`、`pytest_clean_head_wt.log`（完成 00:55:40）、`pytest_clean_rs.log`（后两者 00:56:33 完成）。
- **failed = 0、errors = 0，两端均无需失败诊断。** 工作树与 clean 结果可用测试总数分别为 2226 与 2225（差 1 个未提交新增测试）。

### 1.1 skip / xfail / warning 明细

- **工作树 skip（2 项，环境限制）**：`tests/test_server_api.py:246` 的两个参数化用例 `test_report_frame_rejects_file_symlink_outside[media]`、`[correction]`；Windows 当前用户无创建符号链接权限（`[WinError 1314]`），断言未实际执行。
- **clean 额外 skip（1 项，差异来源）**：`tests/test_benchmark_streaming.py:37` — `local yolo11n.pt is unavailable`。主工作区 `models/yolo11n.pt` 存在（5,613,764 B，被 `.gitignore:88` 的 `models/*.pt` 忽略），主树运行该测试文件 **5 passed**；clean checkout 不含 ignored 模型，故该 1 项跳过。
- **xfail（2 项，两端相同，strict 预期失败，不是通过）**：`tests/test_combined_expert_audit.py::test_error_is_cleared_after_successful_expert_retry`（`LabYoloDetector._error` 后续 expert 成功后未清除）与 `::test_hard_override_is_applied_on_expert_success_path`（expert 成功路径未调用 `apply_override`，hard override 仅单模型路径生效）。属既有已知工程 bug。
- **warning（3 条，非失败）**：`tests/test_iter_forecast_evolution.py` 的 3 个测试触发 `DeprecationWarning: trapz is deprecated`，位置 `src/calibration.py:134`。

### 1.2 工作树 vs clean：差异完全解释

| 项 | 工作树 | clean HEAD | 差值 |
| --- | ---: | ---: | --- |
| passed | 2222 | 2220 | +2 |
| skipped | 2 | 3 | −1 |
| xfailed | 2 | 2 | 0 |
| failed / errors | 0 / 0 | 0 / 0 | 0 |
| 合计（passed+skipped+xfailed） | 2226 | 2225 | +1 |

1. 未提交 `tests/test_autonomous_risk_orchestrator.py` 新增 `test_convenience_aliases_accept_ledger_and_ingest_frame`（另在既有测试增加 1 条 policy_hash 断言），该文件工作树 **44 passed** vs clean HEAD **43 passed** → 解释 +1 passed 与 +1 测试总数。
2. ignored `models/yolo11n.pt` 只在主工作区存在：主树 `tests/test_benchmark_streaming.py` **5 passed**，clean 为 4 passed + 1 skipped → 解释剩余 +1 passed / −1 skipped。与 r749 先例一致。

### 1.3 关键模块定向测试（`-m pytest -q <file>`）

| 测试文件 | 工作树 | clean HEAD（`59f454b`） | 说明 |
| --- | ---: | ---: | --- |
| `tests/test_autonomous_risk_orchestrator.py` | **44 passed** | **43 passed** | clean 43 与 HEAD orchestrator v2 43 tests 一致；工作树多 1 个未提交新增测试 |
| `tests/test_risk_policy_gate.py` | 57 passed | 57 passed | 与 task 预期一致 |
| `tests/test_heat_activity_state.py` | 17 passed | 17 passed | 一致 |
| `tests/test_risk_policy_profile.py` | 73 passed | 73 passed | 一致 |
| `tests/test_autonomous_risk_shadow.py` | 43 passed | 43 passed | 一致 |

明细：`D:\XHHinfo\tmp\regression_r752\key_tests_working.txt`、`key_tests_clean.txt`，全部 exit 0。

### 1.4 replay 脚本连通性验证（仅 clean HEAD 临时 worktree）

- 命令：在临时 detached worktree `D:\XHHinfo\tmp\regression_r752\replay_wt`（HEAD `59f454b`）运行 `python scripts/replay_orchestrator_structured_r751.py`（主区 `.venv` 解释器）；**exit 0，wall 0.38s**，日志 `replay_script_clean_head.log`。
- 输出摘要：**槽一致 48/48**、**帧一致（同优先级 rollup）37/37**；`human_review_queue_total=16`、`alerts_triggered_total=0`、`ledger_records_total=37`、`ledger_all_verify_true=true`；dev20 帧一致 15/15、normal30 帧一致 22/22；`ledger_verify_last.ok=true, n_records=22, errors=[]`。
- 重新生成的 `reports/fusion/orchestrator_structured_replay_r751.json/.md` 与 HEAD 已提交版本无差异：`git diff --name-only HEAD -- reports/fusion/` **0** 条、忽略 CR 的 numstat 也为空。脚本在临时 worktree 内写输出，未碰主工作树；该 worktree 已 `--force` 移除（exit 0、路径不存在）。
- 脚本自身边界：`status=post_hoc_dev_shadow_replay_only_not_acceptance`、`shadow_only=true`、`confirmed_findings=0`、`auto_confirm_allowed=false`；静态单帧无时序/防抖，非 FPR/召回、非人工金标、非验收。

## 2. HEAD、git log 与未提交状态

- 分支 `1218noon`；`git rev-parse HEAD` = `59f454b0b44296a47fd56bfe8027354d1b16596b`。工作树与 clean/replay/rollback 测试均基于该 HEAD；审计全程 HEAD 未变。

`git log --oneline -10`（最新在上）：

1. `59f454b` Add AI-reviewed blind_v2 internal candidate snapshot r6 (Kimi 104 appended; non-gold, 85 conflicts, r5 untouched)
2. `f6b4ca4` Add orchestrator structured-evidence replay (48/48 slots, 37/37 frames, ledger verified) and Kimi risk-type bbox weak labels
3. `84f1634` Add Kimi normal30 structured gate fields (28 slots/22 frames, 28/28 gate replay) and docs
4. `a80347b` Add end-to-end shadow orchestrator v2 (43 tests) and post-commit snapshot r5 verification
5. `de68351` Complete Kimi review of all 104 blind_v2 provisional-only frames (12 yes/43 partial/49 no; provisional agreement 18.3%)
6. `a9286f3` Add canonical-LF blind_v2 snapshot r5 (147 rows, clean-checkout SHA 6/6; semantics unchanged)
7. `517f48b` Add Kimi AI review of 70 blind_v2 provisional-only frames (A/B; 20% provisional agreement)
8. `d5a417e` Add AI-weak object GT v3 (85 boxes=53 confirmed+32 Kimi-estimated missing; 10 need review)
9. `e3e5b48` Add Kimi structured A4 evidence fields (20/20 policy-gate replay) and docs
10. `63d6663` Add full regression/clean-worktree/rollback audit (2178 passed; snapshot CRLF/LF hash caveat)

### 2.1 `git status --short` 统计（移动快照）

| 采集 | 总计 | `??` 未跟踪 | ` M` 未暂存修改 | 暂存 |
| --- | ---: | ---: | ---: | ---: |
| 首次（`00:55:19`，保存于 `tmp\regression_r752\git_status_short.txt`） | 962 | 604 | 358 | 0 |
| 刷新（`00:58:37`，`01:00:27` 复核） | 963 | 605 | 358 | 0 |
| 并发波动说明 | `01:02:33` 一瞬为 966（608 `??`） | — | — | — |

- 00:58:37 相比首次多出的 1 个文件：`reports/fusion/kimi_blindv2_partial_secondpass_r752.json`（队友增量产物）。**`01:02:33` 读到 966，紧接第二次读取回到 963 且键文件清单未变**，说明其他队友仍在并发写入/移动未跟踪文件；本报告以 963 清单为基线与明确列的键文件为准。**本报告自身两个文件在采集后新增，未计入 963（若同时刻无其他变化应为 965）。**
- 约定显示：` M` 为 tracked 未暂存修改，`??` 为未跟踪；staged=0。**最终以 `00:58:37` 刷新后的 963 条清单为准。**
- 顶层分布（963）：`reports 939`、`data 18`、`scripts 2`、`src 1`、`tests 1`、`tmp_ds_lowap_a 1`、`tmp_chemist_eye_5 1`。
- `reports` 内部（首次 962 的分组）：`targeted_data 249`、`risk_parallel 115`、`iter_dev_baseline_1218 46`、`iter_v11/v12/v13_1218 各 44`、`iter_dev_v13/v11_1218 各 42`、`iter_baseline_1218 38`、`commons_lab_candidates 30`、`chemeq25_v3 24`、`data_integrity 20`、`rfdetr_ab 19`、`flammable_recall 14`、`commons_lab_risk_candidates 11`、`streaming 10`、`fusion 20`（刷新后）等；本次审计范围内未改这些内容。
- 注：`git status` 会自动打印大量 tracked 文本 CRLF/LF 警告（`core.autocrlf` 环境），与“未暂存 M 358”相关；`src/tests` 的实际内容 diff 用 `-c core.autocrlf=false` 的 numstat 另行统计如下。

### 2.2 关键未提交清单（最终 963 快照）

**`reports/fusion/`（20 项）**

```text
 M reports/fusion/autonomous_risk_orchestrator_r750.md
 M reports/fusion/isfire_prep_r744.json
 M reports/fusion/isfire_prep_r744.md
 M reports/fusion/labscope_video_smoke.json
 M reports/fusion/labscope_video_smoke.md
 M reports/fusion/shelf_audit_ui.md
?? reports/fusion/bbox_reply_audit_r741.md
?? reports/fusion/kimi_blindv2_partial_secondpass_r752.json   # 00:58:37 新出现
?? reports/fusion/gui_usability_behavior_stdout.log
?? reports/fusion/gui_usability_mobile_probe.json
?? reports/fusion/gui_usability_mobile_probe.mjs
?? reports/fusion/gui_usability_mobile_probe_stdout.log
?? reports/fusion/gui_usability_mobile_shot.mjs
?? reports/fusion/gui_usability_mobile_stdout.log
?? reports/fusion/gui_usability_probe.py
?? reports/fusion/gui_usability_pytest.log
?? reports/fusion/gui_usability_result_390.png
?? reports/fusion/gui_usability_settings_390.png
?? reports/fusion/gui_usability_settings_probe.json
?? reports/fusion/gui_usability_video_stdout.log
```

**`scripts/`（2 项）**

```text
 M scripts/isfire_prep_r744.py
?? scripts/heat_specialist_pilot_r744.py
```

**`src/`（1 项）**

```text
 M src/autonomous_risk_orchestrator.py
```

**`tests/`（1 项）**

```text
 M tests/test_autonomous_risk_orchestrator.py
```

**其他未跟踪（数据/临时目录，均为 `??`）**

- `data/` 18 项：`data/augmentation_candidates/images/`、`labels/`；`chemeq25/`、`chemeq25_clean/`、`chemeq25_v3_clean/`、`chemeq25_v3_clean_test_nodup/`、`commons_lab_candidates/`、`commons_lab_incident_candidates/`、`commons_lab_risk_candidates/`、`ctg2/`、`real_ehs_blind_v2_candidates/`、`targeted_candidates/`；`synthetic_risk_round2/flammable_04.png`、`flammable_05.png`、`flammable_06.png`、`flammable_neg_01.png`、`flammable_neg_02.png`、`flammable_neg_03.png`。
- 顶层临时目录：`tmp_ds_lowap_a/`、`tmp_chemist_eye_5/` 各 1 项。
- 其余 `reports` 未列出的 919 项（939 − fusion 20）为既有大量实验/报告产物，未逐项展开。

### 2.3 tracked 内容 diff 统计（`git -c core.autocrlf=false diff --numstat`）

- 合计 9 文件，**+10204 / −2302 行**。其中 `reports/fusion/isfire_prep_r744.json` +10053/−2204 占绝大部分；其余：
  - `scripts/isfire_prep_r744.py` +45/−27
  - `src/autonomous_risk_orchestrator.py` **+20/−1**
  - `tests/test_autonomous_risk_orchestrator.py` **+12/−0**
  - `reports/fusion/autonomous_risk_orchestrator_r750.md` +5/−5；`isfire_prep_r744.md` +57/−49；`labscope_video_smoke.json` +2/−6；`.md` +1/−3；`shelf_audit_ui.md` +9/−7。
- **未提交的 orchestrator 源码要点**（读完 diff）：`verify_ledger()` 接受 `EvidenceLedger` 实例；新增 `EvidenceLedger.__getitem__/__iter__`、`ShadowRiskOrchestrator.verify()`、`ingest_frame()` 便利别名；结果同时给 `candidates` 与 `candidate_results`；`window_override` 规范化为 int/float。**对应新增测试**：`test_convenience_aliases_accept_ledger_and_ingest_frame` 及 policy hash 断言；工作树全量与定向测试均通过，**clean HEAD 没有这些未提交行为**。

## 3. clean worktree 与清理

- 创建：`git worktree add --detach D:\XHHinfo\tmp\regression_r752\clean_wt 59f454b0b44296a47fd56bfe8027354d1b16596b`（exit 0）；`git -C clean_wt rev-parse HEAD` 已核对为同一 full SHA。
- 运行：主区 `.venv` Python，cwd=`clean_wt`，不设 `PYTHONPATH`；warning 路径明确为 `D:\XHHinfo\tmp\regression_r752\clean_wt\src\calibration.py:134`。结果见第 1 节（2220/3/2）。
- **cleanliness**：在 clean worktree 内 `git status --porcelain` 为 **35 条**（抽查前 10 条均为 `scripts/*.py` 的 ` M`）；`git -C clean_wt diff --ignore-cr-at-eol --numstat` **无输出 → tracked 内容差异为 0 行**。这是 Windows `core.autocrlf=true` 检出的 CRLF-only 换行产物，不是源码改动（与 r749 观察一致；未声称 35 条逐一均为纯 CRLF，但 tracked 内容净差异已为 0）。
- 清理：`git worktree remove --force D:\XHHinfo\tmp\regression_r752\clean_wt` exit 0，路径不存在。`rollback_wt`、`replay_wt` 同样移除。最终 `git worktree list` 仅剩主工作区 `59f454b [1218noon]` 与既有 `lab-v013-core`、`snap_r750_cleanwt`、`snap_r750_cleanwt_commit`，未触碰其他既有 worktree。主区 HEAD/分支保持 `59f454b` / `1218noon`。

## 4. r6 / r5 与旧快照 SHA256、行×列、flags

校验在主工作树逐字节计算（`tmp\regression_r752\verify_snapshots_r752.py`，完整结果 `snapshots_verification_r752.json`），逐文件对照各目录内 `SHA256SUMS.txt`：

| 快照目录（`reports/real_ehs_blind_v2_snapshots\`） | SHA 校验 | CSV 数据行 × 列 | CSV 字节 / 换行 | 清单 flags |
| --- | --- | --- | --- | --- |
| `v20261219_provisional_human_override` (r1, 2026-12-19.1) | **4/4** | 147 × 28，宽度全一致 | 87,068 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r2` (r2, .2) | **4/4** | 147 × 28，宽度全一致 | 87,078 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r3` (r3, .3) | **4/4** | 147 × 28，宽度全一致 | 86,752 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r4` (r4, .4) | **4/4** | 147 × 28，宽度全一致 | 86,752 B；148 CRLF | 全 false |
| `v20261220_lf_canonical_r5` (r5, 2026-12-20.5) | **6/6** | **147 × 28**，宽度全一致 | 86,604 B；LF-only 148 行 | 全 false |
| `v20261220_kimi_ai_review_candidate_r6` (r6, 2026-12-20.6-ai-review-candidate) | **6/6** | **147 × 44**，宽度全一致 | 134,898 B；LF-only 148 行 | 全 false |

- **合计 28/28 期望项匹配，bad=0、missing=0**（r1–r4 各 4 项，r5/r6 各 6 项，含 `.gitattributes`）。每份 manifest 的顶层四 flags 均为 `is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false`。
- **r6 细节**：`snapshot_id=blind_v2_v20261220_kimi_ai_review_candidate_r6`，`snapshot_type=internal_non_gold_ai_visual_review_candidate_snapshot`，`created_at=2026-12-20T00:55:00+08:00`；`counts.candidates=147`、`human_unique=43`、`provisional_only=104`、`kimi_ai_reviewed=104`（Kimi yes 12/no 49/partial 43）、`provisional_vs_kimi_ai_status_conflicts=85`；派生计数 `is_gold_true_count=0`、`evaluation_eligible_true_count=0`、`blind_metric_eligible_true_count=0`、`freeze_eligible_true_count=0`。**非 gold、非 blind 验收资格、非公开发布、协议标签未冻结。**
- **r5 细节**：`snapshot_id=blind_v2_v20261220_lf_canonical_r5`，`snapshot_type=internal_versioned_provisional_human_override_snapshot`，`created_at=2026-12-20T00:19:31+08:00`；`counts.candidates=147`；147 数据行 × 28 列；LF canonical。r5 的 `SHA256SUMS.txt` 自身 SHA256 = `e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599`；r6 的 = `334082868e21cde6bf4a961d3845bd99520a6718e039246798222b94d5622bb6`。
- **旧快照未改证据**：在 `reports/real_ehs_blind_v2_snapshots` 上 `git status --short --ignored` **0 条**、`git diff --name-only HEAD` **0 条**（01:02:33 复核仍为 0）；r1–r4 仍保持原 CRLF 字节并各自 4/4 匹配，旧目录的 CSV 仍为 147 行。r5 的 LF 规范字节 6/6 匹配，r6 提交后 r5 未变。`git log --oneline -- reports/real_ehs_blind_v2_snapshots` 显示 r5 在 `a9286f3`、r6 在 `59f454b`，HEAD 提交说明亦为 “r5 untouched”。
- **边界**：SHA 校验只在**主工作树**做；未在 clean checkout 重测旧 r1–r4 的字节哈希。r749 曾发现旧快照 md/csv 在主树为 CRLF、clean checkout 按 `.gitattributes` 写 LF 导致旧快照哈希不可移植；r5/r6 已 canonical LF，理论上更可移植，但本报告未重新用 clean checkout 验证旧 r1–r4 的 clean-tree SHA。

## 5. 回滚稳定点与旧点检出抽查

`git rev-parse --verify <short>^{commit}`、`git cat-file -t`、`git rev-parse <short>^{tree}`、`git merge-base --is-ancestor <c> HEAD`、`git branch -a --contains` 结果：下列 **全部为 commit 对象、树对象存在、是当前 HEAD 的祖先、被 `1218noon` 包含**。

| short | full commit | tree | 提交时间 | subject |
| --- | --- | --- | --- | --- |
| `b5dcab7` | `b5dcab76d22e9aa06e54c9a12840e8d43a66a4dc` | `faa56fc27b1102b83632f5902a6016d6836f49aa` | 2026-12-19 13:44:02 +0800 | Add guard confidence and abstention reporting replay prototype with tests |
| `e0f8757` | `e0f87573131be68868d1b586778129481ebd1eb5` | `c550a9ba9953cfb591735dd12049b896726854e8` | 2026-12-19 15:37:59 +0800 | Add distilled student confidence sweep: best F1 still below COCO-s baseline |
| `43d7a48` | `43d7a48aaf5f03950e036bedafa136414642661b` | `1241001e95f930b6a170a4c19c46d3088ca6ce90` | 2026-12-19 18:52:53 +0800 | Add object-level human GT v1, GT245 eval, and dual-path async prototype results |
| `834143d` | `834143dba3ebb8846130ed0368bccdf363e59f09` | `26bc006147be468836235a7ea6a41d0ac6414f6f` | 2026-12-19 21:53:51 +0800 | Add KimiCode AI weak bboxes for 13 missing human-confirmed containers (not human GT) |
| `23881d2` | `23881d281d5387ac312821a38e9405a0bc521296` | `fcb799d20e998680c22b17117f9248cea405767e` | 2026-12-19 21:58:19 +0800 | Add KimiCode AI weak bboxes for 19 missing Kimi-reviewed containers (not human GT) |
| `79896c7` | `79896c7accc782e54fc8eaaab722ad211e2d5ccc` | `968168b62a5a0fd5003818cc1aaaace12c244f75` | 2026-12-19 22:08:54 +0800 | Add user-3B 15s residual active-heat state machine (17 tests) and policy-gate integration |
| `a9286f3` | `a9286f3d5587a0803f71a187029ab10cd019302f` | `d83dbf85ff3cb1b2076902fea7e8ad4c32f995ca` | 2026-12-20 00:30:38 +0800 | Add canonical-LF blind_v2 snapshot r5 (147 rows, clean-checkout SHA 6/6; semantics unchanged) |
| `a80347b` | `a80347b5df8bc0738ae0f6d895910831762acd23` | `9ff4eb5a9e2c3a93d498bf6fa87f90f758b235b0` | 2026-12-20 00:35:32 +0800 | Add end-to-end shadow orchestrator v2 (43 tests) and post-commit snapshot r5 verification |
| `59f454b` | `59f454b0b44296a47fd56bfe8027354d1b16596b` | `349b5fa692006475b580ceee80179438f659c33e` | 2026-12-20 00:52:46 +0800 | Add AI-reviewed blind_v2 internal candidate snapshot r6 (Kimi 104 appended; non-gold, 85 conflicts, r5 untouched) |

- 前 6 个为 r749 审计记录的旧稳定点；后 3 个为 r5 / orchestrator v2 / 当前 HEAD 新里程碑。`git tag -l` 仅有 `candidate-v0.13`、`v0.1.0-week1-20261218`；本次回滚点以 commit 历史为准，不依赖专用 rollback tag。
- **旧点实际检出 smoke**：临时 worktree `D:\XHHinfo\tmp\regression_r752\rollback_wt` 检出 `43d7a48`（add exit 0，detached），设 `PYTHONPATH=<rollback_wt>`，运行 `pytest -q tests/test_repo_sanity.py tests/test_reagent_storage_rules.py tests/test_safety_agent.py` → **73 passed in 1.65s**，exit 0，wall 2.43s；`pytest --collect-only -q` → **1935 tests collected in 2.81s**，exit 0，wall 3.93s。与 r749 旧点记录一致；日志 `rollback_smoke_43d7a48.log`、`rollback_collect_43d7a48.log`。随后 worktree `--force` 移除（exit 0、路径不存在）。
- **回滚边界**：验证的是 commit/tree 有效性、祖先关系、旧点可检出、73 项 smoke 与 1935 项可收集基线、以及文件级恢复的既有先例（r749）；**不是完整部署回滚演练，不证明可回滚数据库/二进制模型/外部服务，也不意味着旧版本可替代当前版本。**

## 6. 限制与解读（必须随结果一起读）

1. **tests pass ≠ accuracy / acceptance / safety**：2222/2220 是单元/集成回归测试通过数，不代表模型检测精度、召回/FPR、独立测试表现、现场安全或产品验收，也不构成公开发布或协议冻结依据。r6 是 **non-gold、blind_metric_eligible=false** 的 AI 复审内部候选；flags false、`is_gold_true_count=0` 等只证明元数据声明，不自行赋予金标资格。r5 同样是内部 non-gold 版本快照。
2. **replay/回滚/快照的证明力有限**：replay 仅 post-hoc dev shadow AI 证据的 wiring（48/48 槽、37/37 帧、ledger verify），静态单帧、无时序/防抖、非独立 test、非人工金标、非 FPR/召回/验收；脚本注释与输出自身也如此声明。快照校验只证明字节哈希、CSV 维度与 manifest flags，不证明标签语义正确或任务可验收。
3. **未实际执行的测试**：工作树 2 个符号链接越界用例因 Windows 无 `SeCreateSymbolicLinkPrivilege`（WinError 1314）跳过，相关安全断言未覆盖；clean 额外跳过 `yolo11n.pt` 流式默认权重用例（ignored 模型缺失），因此该模块在 clean 未完全覆盖（主树实际通过）。**skip 不计入 passed。**
4. **2 个 xfailed 不是通过**：`tests/test_combined_expert_audit.py` 两个 strict xfail 是既有已知 bug（错误状态未清、hard override 未在 expert 成功路径生效），仍待修，不应从“无失败”解读为已修复。3 条 warning 为 NumPy `trapz` 弃用，非失败但属技术债。
5. **审计对象是脏工作树 + 干净 HEAD 两套**：工作树包含未提交的 orchestrator 源码/测试改动，因此其 2222 passed 与 44 个 orchestrator 测试不是 HEAD 基线；HEAD-only clean 结果为 2220 passed、43 个 orchestrator 测试。报告同时给出两者，不把工作树结果冒充 “HEAD clean”。
6. **clean worktree 非字节级隔离环境**：使用主区 `.venv` 解释器（未新建独立 venv）；ignored 模型/数据（如 `models/yolo11n.pt`、部分报告生成依赖）不在 clean checkout；worktree `git status` 有 35 条 tracked CRLF-only 变更（忽略 CR 后内容 diff 为 0）；因此不是完全隔离的部署/构建环境。
7. **快照 SHA 只在主工作树验证**：旧 r1–r4 保留 CRLF，clean checkout 的 LF 转换可能令旧哈希不同（r749 先例）；本次未重测 clean checkout 下旧快照字节哈希；r5/r6 为 LF canonical 但未在 clean 树重算。未修改任何快照。
8. **状态是移动快照**：审计窗口内 HEAD 全程 `59f454b`，但 `git status` 从 962→963（新增 `kimi_blindv2_partial_secondpass_r752.json`），并在 01:02:33 短时读到 966 后立即回到 963；其他队友仍在写报告/临时产物。本报告是约 `00:53:25–01:02:33` 的快照，**不含此后的并发变化，也不含本报告自身两个未跟踪文件在 963 计数之外**。
9. **时间波动**：耗时为本机 wall/pytest 计时（32.77–33.96s 工作树；30.92–33.58s clean 复跑），受缓存/并发影响；计数在各复跑间一致（工作树 2222/2/2、clean 2220/3/2）。
10. **无失败可诊断**：两端 failed/errors 都为 0；差异 +2/−1 已由未提交新增测试与 ignored yolo 模型完全解释，不是 flaky/回归。

## 7. 证据文件（`D:\XHHinfo\tmp\regression_r752\`）

- 全量日志：`pytest_working_tree.log`、`pytest_working_rs.log`、`pytest_clean_head_wt.log`、`pytest_clean_rs.log`
- 定向/回放/回滚：`key_tests_working.txt`、`key_tests_clean.txt`、`replay_script_clean_head.log`、`rollback_smoke_43d7a48.log`、`rollback_collect_43d7a48.log`
- 状态/快照：`git_status_short.txt`（首次 962 条原始 porcelain）、`verify_snapshots_r752.py`、`snapshots_verification_r752.json`
- 机器可读报告：`reports/fusion/regression_audit_r752.json`；人读报告：本文件 `reports/fusion/regression_audit_r752.md`。

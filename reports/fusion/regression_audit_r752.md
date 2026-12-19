# 最新 HEAD 全量回归 / clean worktree / 快照 SHA / 回滚抽查（r752）

**结论（仅回归测试与工件校验层面）：PASS** — 截至 `2026-12-20T01:10:24+08:00`，最新 HEAD `b8dbe3db65fae5dac5fc7238361e7ee18c8a9b22`（短 `b8dbe3d`，分支 `1218noon`）。工作树全量 `pytest -q -rs`：**2222 passed, 2 skipped, 2 xfailed, 0 failed, 0 error**（pytest 38.17s / wall 39.19s / exit 0）；同 HEAD clean worktree：**2221 passed, 3 skipped, 2 xfailed, 0 failed, 0 error**（pytest 32.76s / wall 33.78s / exit 0）。最终差值 **+1 passed、−1 skipped**，只由 ignored `models/yolo11n.pt` 只在主工作树存在解释（主树 `test_benchmark_streaming.py` 5 passed，clean 该 1 项 skip）。**审计起点 HEAD `59f454b` 时**工作树 2222/2/2、clean 2220/3/2；差额 +2/−1 当时还包含尚未提交的 orchestrator 新增测试（此后由 `ad57375` 提交，clean 现为 2221）。r6 `SHA256SUMS.txt` **6/6**、r5 **6/6**、旧 r1–r4 各 **4/4**（合计 28/28），r6 CSV **147 数据行 × 44 列**、flags 全 false；r5 **147 行 × 28 列**；旧快照 git status/diff 0。12 个历史/里程碑 commit 对象、树、祖先关系均有效；旧点 `43d7a48` 临时检出 smoke **73 passed**、收集 **1935 tests**；`scripts/replay_orchestrator_structured_r751.py` 在最终 HEAD 临时 worktree 运行 exit 0（0.2s），**48/48 槽、37/37 帧、ledger verified**，输出与已提交版本 diff 0。

> **测试通过 ≠ 模型精度、召回/FPR、现场安全或产品验收。** r6 是 **non-gold、blind_metric_eligible=false** 的内部 AI 视觉复审候选快照，不是金标/验收/公开发布许可；replay 是 post-hoc dev shadow wiring 验证。必须与第 6 节限制一起读。
>
> **写入后并发更新（01:17:38 观察，未重跑）**：HEAD 又由 `b8dbe3d` 前进到 `a723895`（`Add Kimi AI audit of 21 real_ehs_upc_2025 images...`，01:16:53）；`b8dbe3d..a723895` 仅 5 个 `reports/fusion/*` 文档/报告 +414/−1，**无 src/tests/scripts/configs/snapshots 变更**。故本报告 `b8dbe3d` 的测试结论仍适用，但最新 HEAD 是 `a723895`（详见 2.4）。

- 任务 `task-123`，执行者 `regression-r752`，工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`；审计窗口 `2026-12-20T00:53:25+08:00` 起，末次状态/清理复核 `01:10:24`，本版报告写入约 `01:12`。
- 写入边界：本审计仅写 `reports/fusion/regression_audit_r752.md/.json` 及 `D:\XHHinfo\tmp\regression_r752\`；未编辑 src/tests/scripts/configs、未 commit、未 reset/clean 主工作树、未改快照。**说明**：`b8dbe3d`（01:08:35）由队友把本审计初版报告纳入提交；本版是在其上的工作树刷新，保存后这两个 tracked 文件显示 ` M`。全部临时 worktree（`clean_wt`、`clean_wt2`、`clean_wt3`、`rollback_wt`、`replay_wt`）均已移除（exit 0、路径不存在）。

## 1. 全量 pytest（工作树 + clean HEAD worktree）

解释器 `D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe`（Python 3.12.14，pytest 9.2.0）。工作树命令在仓库根；clean 以其 worktree 为 cwd、未设 `PYTHONPATH`（warning 堆栈明确导入 `<clean_wt>\src\calibration.py`）。

| 轮次 / 完成时间 | 对象 HEAD | 命令 | exit | wall | pytest 计时 | pytest 结果行 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 初跑 00:54:43 | `59f454b` 工作树 | `-m pytest -q` | 0 | 33.96s | 32.77s | **2222 passed, 2 skipped, 2 xfailed, 3 warnings in 32.77s** |
| 初跑 00:55:40 | `59f454b` clean_wt | `-m pytest -q` | 0 | 32.17s | 30.92s | **2220 passed, 3 skipped, 2 xfailed, 3 warnings in 30.92s** |
| 复跑 00:56:33 | `59f454b` 工作树 / clean_wt | `-m pytest -q -rs` | 0 / 0 | 未单记 | 33.91s / 33.58s | 2222 passed, 2 skipped, 2 xfailed；2220 passed, 3 skipped, 2 xfailed |
| 中途复跑 01:07:58 / 01:07:59 | `ff98e7c` 工作树 / clean_wt2 | `-m pytest -q -rs` | 0 / 0 | 38.04s / 33.88s | 36.58s / 32.80s | 2222 passed, 2 skipped, 2 xfailed；2220 passed, 3 skipped, 2 xfailed |
| **最终 01:09:58** | **`b8dbe3d` 工作树** | `-m pytest -q -rs` | 0 | **39.19s** | **38.17s** | **2222 passed, 2 skipped, 2 xfailed, 3 warnings in 38.17s** |
| **最终 01:09:58** | **`b8dbe3d` clean_wt3** | `-m pytest -q -rs` | 0 | **33.78s** | **32.76s** | **2221 passed, 3 skipped, 2 xfailed, 3 warnings in 32.76s** |

- 全部运行 **exit 0、failed=0、errors=0**；没有失败可诊断。日志：`pytest_working_tree.log`、`pytest_working_rs.log`、`pytest_clean_head_wt.log`、`pytest_clean_rs.log`、`pytest_working_ff98e7c_rs.log`、`pytest_clean_ff98e7c_rs.log`、`pytest_working_b8dbe3d_rs.log`、`pytest_clean_b8dbe3d_rs.log`（均在 `D:\XHHinfo\tmp\regression_r752\`）。
- 最终可计测试总数：工作树 2222+2+2=2226；clean 2221+3+2=2226；**两端总数相同**，工作树多 1 passed、clean 多 1 skipped。

### 1.1 skip / xfail / warning（两端相同项 + clean 额外项）

- **skip（工作树 2 项，环境限制）**：`tests/test_server_api.py:246` 参数化用例 `test_report_frame_rejects_file_symlink_outside[media]`、`[correction]`；Windows 当前用户无符号链接创建权限（`WinError 1314`），断言未执行。
- **clean 额外 skip（最终差值唯一来源）**：`tests/test_benchmark_streaming.py:37` — `local yolo11n.pt is unavailable`。主工作树 `models/yolo11n.pt` 存在（5,613,764 B，`.gitignore:88` `models/*.pt` 忽略），主树该测试文件 **5 passed**；clean checkout 无 ignored 模型，故 4 passed + 1 skipped。
- **xfail（2 项，strict 预期失败，不是通过）**：`tests/test_combined_expert_audit.py::test_error_is_cleared_after_successful_expert_retry`（`LabYoloDetector._error` 后续成功未清除）与 `::test_hard_override_is_applied_on_expert_success_path`（expert 成功路径未调用 `apply_override`）。既有已知工程 bug。
- **warnings（3 条，非失败）**：`tests/test_iter_forecast_evolution.py` 3 个测试触发 `DeprecationWarning: trapz is deprecated`，位置 `src/calibration.py:134`。

### 1.2 工作树 vs clean 差异

- **最终 `b8dbe3d`**：工作树 2222/2/2 vs clean 2221/3/2，差 **+1 passed / −1 skipped**。`ad57375` 已把 orchestrator 补丁和新增测试提交进 HEAD，故两端都含 44 个 orchestrator 测试；唯一剩余差异是 ignored `models/yolo11n.pt`（主树运行通过，clean 跳过）。不是 flaky/回归。
- **初次 `59f454b` / 中途 `ff98e7c`**：工作树 2222/2/2 vs clean 2220/3/2，差 **+2 passed / −1 skipped**、总数 +1。除同一 yolo 模型差异（+1 pass/−1 skip）外，未提交的 `tests/test_autonomous_risk_orchestrator.py` 新增 `test_convenience_aliases_accept_ledger_and_ingest_frame`（及既有测试 1 条 policy hash 断言），当时工作树该文件 44 passed、clean HEAD 43 passed（+1 pass/+1 测试）。该改动后来由 `ad57375` 提交，clean 从 2220 升为 2221（+1 新测试通过），差值收敛为仅 yolo 一项。

### 1.3 关键模块定向测试（`-m pytest -q <file>`，实测于 00:56:56–00:56:58）

| 测试文件 | 工作树（44 测试补丁在场） | clean `59f454b` | 说明 |
| --- | ---: | ---: | --- |
| `tests/test_autonomous_risk_orchestrator.py` | **44 passed** | **43 passed** | HEAD 当时为 orchestrator v2 43 tests；未提交新增 1 测试已由 `ad57375` 合入，最终 HEAD 与工作树均为 44 |
| `tests/test_risk_policy_gate.py` | 57 passed | 57 passed | 一致 |
| `tests/test_heat_activity_state.py` | 17 passed | 17 passed | 一致 |
| `tests/test_risk_policy_profile.py` | 73 passed | 73 passed | 一致 |
| `tests/test_autonomous_risk_shadow.py` | 43 passed | 43 passed | 一致 |

- 定向明细 `key_tests_working.txt`、`key_tests_clean.txt`，全部 exit 0。最终 `b8dbe3d` 未逐文件重跑这 5 个文件，而是整包复跑：工作树 2222（含 44）、clean 2221（含 44；较 `ff98e7c` clean 2220 恰 +1 新测试）。policy gate 57、heatstate 17、profile 73、autonomy 43 与任务预期一致。

### 1.4 replay 脚本连通性（最终 HEAD 实测）

- 临时 detached worktree `clean_wt3`（`b8dbe3d`）运行 `python scripts/replay_orchestrator_structured_r751.py`（主区 `.venv`）；**exit 0，wall 0.2s**，日志 `replay_script_b8dbe3d.log`。另于 01:00 左右在 `59f454b` 的 `replay_wt` 运行同一脚本 exit 0、0.38s（`replay_script_clean_head.log`），结果相同。
- 输出摘要：**槽一致 48/48**、**帧一致（同优先级 rollup）37/37**；`human_review_queue_total=16`、`alerts_triggered_total=0`、`ledger_records_total=37`、`ledger_all_verify_true=true`；dev20 帧 15/15、normal30 帧 22/22；`ledger_verify_last.ok=true, n_records=22, errors=[]`。
- 重新生成的 `reports/fusion/orchestrator_structured_replay_r751.json/.md` 与当前 HEAD 已提交版本无差异：`git diff --name-only HEAD -- reports/fusion/` **0**、忽略 CR numstat **0 行**；且含 `ad57375` 的 orchestrator 补丁后仍一致。脚本只在临时 worktree 写输出，未碰主树；`clean_wt3` 随后移除（exit 0、不存在）。
- 脚本自身边界：`status=post_hoc_dev_shadow_replay_only_not_acceptance`、`shadow_only=true`、`confirmed_findings=0`、`auto_confirm_allowed=false`；静态单帧无时序/防抖，非 FPR/召回/人工金标/验收。

## 2. HEAD 时间线、git log 与未提交状态

**审计期间 HEAD 发生移动（队友并发提交；最终以 `01:10:24` 的 `b8dbe3d` 为准）：**

| 时间 (+08) | commit | 内容/影响 | 测试覆盖 |
| --- | --- | --- | --- |
| 00:52:46 | `59f454b`（审计起点） | r6 内部候选快照；orchestrator patch/tests 当时未提交 | 工作树 2222/2/2；clean 2220/3/2 |
| 01:02:36 | `ff98e7c` | 新增 container fine-tune pilot v3 诊断 docs + `scripts/container_pilot_v3_r752.py`；6 文件 +227/−1，**不改 src/tests/configs** | 工作树 2222/2/2；clean 2220/3/2（复跑一致） |
| 01:08:34 | `ad57375` | Kimi second-pass docs + **提交 orchestrator 补丁与 12 行测试改动**（44 tests） | 后续 clean 由 2220→2221 |
| 01:08:35 | `b8dbe3d`（最终 HEAD） | 仅新增本审计初版 `reports/fusion/regression_audit_r752.json/.md`；团队提交 | **最终复跑：工作树 2222/2/2；clean 2221/3/2** |

`git log --oneline -10`（最终）：

1. `b8dbe3d` Add r752 regression audit (working 2222 passed; clean 2220; snapshot SHA 28/28)
2. `ad57375` Add Kimi partial second-pass review (final AI yes17/partial9/no78), orchestrator patch (44 tests), and docs
3. `ff98e7c` Add low-memory container fine-tune pilot v3 diagnostic (mAP50 .347, P .112/R .588; not adopted)
4. `59f454b` Add AI-reviewed blind_v2 internal candidate snapshot r6 (Kimi 104 appended; non-gold, 85 conflicts, r5 untouched)
5. `f6b4ca4` Add orchestrator structured-evidence replay (48/48 slots, 37/37 frames, ledger verified) and Kimi risk-type bbox weak labels
6. `84f1634` Add Kimi normal30 structured gate fields (28 slots/22 frames, 28/28 gate replay) and docs
7. `a80347b` Add end-to-end shadow orchestrator v2 (43 tests) and post-commit snapshot r5 verification
8. `de68351` Complete Kimi review of all 104 blind_v2 provisional-only frames (12 yes/43 partial/49 no; provisional agreement 18.3%)
9. `a9286f3` Add canonical-LF blind_v2 snapshot r5 (147 rows, clean-checkout SHA 6/6; semantics unchanged)
10. `517f48b` Add Kimi AI review of 70 blind_v2 provisional-only frames (A/B; 20% provisional agreement)

### 2.1 `git status --short`（移动快照，含提交导致的状态迁移）

| 采集 | 总计 | `??` | ` M` | staged | 说明 |
| --- | ---: | ---: | ---: | ---: | --- |
| 00:55:19（`git_status_short.txt`） | 962 | 604 | 358 | 0 | 审计起点；含当时未提交 orchestrator/tests 与报告 |
| 00:58:37 / 01:00:27 | 963 | 605 | 358 | 0 | `kimi_blindv2_partial_secondpass_r752.json` 新出现 |
| 01:02:33 一瞬 | 966 | 608 | — | — | 队友写入中的瞬态；随即回到 963 |
| **01:10:24 提交后复核** | **959** | **604** | **355** | **0** | `ff98e7c`/`ad57375`/`b8dbe3d` 合入大量文件后；顶层：reports 937、data 18、scripts 2、tmp_ds_lowap_a 1、tmp_chemist_eye_5 1 |
| **01:15:52 报告保存后复核** | **963** | **606** | **357** | **0** | 本报告两个 tracked 文件现为 ` M`（+2 M）；队友 task-125 并发新写 `kimi_upc2025_risk_audit_r752.json/.md`（+2 ??）；reports 941（fusion 22 + 其他 919）、data 18、scripts 2、tmp_ds 1+1 |

- 最终 `reports 937`：`fusion 18`（见下），其余 919 项未逐项展开（大量实验/迭代报告）。
- **本版报告保存后实测（01:15:52）**：status 963 = 606 `??` + 357 ` M`，两报告文件确认为 tracked ` M`；较 01:10:24 多出的 2 个 `??` 是队友 task-125 新写入 `reports/fusion/kimi_upc2025_risk_audit_r752.json`、`.md`。`b8dbe3d` 已含初版报告，故我们的文件不是未跟踪新增；并发变化继续证明状态是移动快照。

### 2.2 最终未提交关键清单（01:10:24 快照，959 条）

**`reports/fusion/`（18 项）**

```text
 M reports/fusion/isfire_prep_r744.json
 M reports/fusion/isfire_prep_r744.md
 M reports/fusion/labscope_video_smoke.json
 M reports/fusion/labscope_video_smoke.md
 M reports/fusion/shelf_audit_ui.md
?? reports/fusion/bbox_reply_audit_r741.md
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

（`autonomous_risk_orchestrator_r750.md`、Kimi second-pass 相关报告已随 `ad57375` 提交；container pilot 与部分状态/文档随 `ff98e7c` 提交；本审计初版随 `b8dbe3d` 提交。**01:15:52 追加**：本报告两文件为 ` M`；队友 task-125 新写 `reports/fusion/kimi_upc2025_risk_audit_r752.json`、`.md` 两个 `??`。故 01:15:52 的 fusion 共 22 项 = 7 ` M` + 15 `??`。）

**`scripts/`（2 项）**：` M scripts/isfire_prep_r744.py`；`?? scripts/heat_specialist_pilot_r744.py`（`container_pilot_v3_r752.py` 已提交 `ff98e7c`）。

**`src/`、`tests/`**：**0 项未提交** — `src/autonomous_risk_orchestrator.py`（+20/−1）与 `tests/test_autonomous_risk_orchestrator.py`（+12/−0）已由 `ad57375` 提交；两处均包含：`verify_ledger()` 接受 `EvidenceLedger`、`EvidenceLedger.__getitem__/__iter__`、`verify()`/`ingest_frame()` 别名、结果同时含 `candidates`、`window_override` 规范化、新增便利别名测试与 policy hash 断言。最终 HEAD 与工作树均含这些改动，工作树全量通过。

**其他未跟踪（`??`）**：`data/` 18 项 — `augmentation_candidates/images/`、`augmentation_candidates/labels/`、`chemeq25/`、`chemeq25_clean/`、`chemeq25_v3_clean/`、`chemeq25_v3_clean_test_nodup/`、`commons_lab_candidates/`、`commons_lab_incident_candidates/`、`commons_lab_risk_candidates/`、`ctg2/`、`real_ehs_blind_v2_candidates/`、`targeted_candidates/`，`synthetic_risk_round2/flammable_04.png`、`flammable_05.png`、`flammable_06.png`、`flammable_neg_01.png`、`flammable_neg_02.png`、`flammable_neg_03.png`；顶层 `tmp_ds_lowap_a/`、`tmp_chemist_eye_5/` 各 1。

### 2.3 tracked 内容 diff（关键路径 `scripts/ src/ tests/ reports/fusion/`，`git -c core.autocrlf=false diff --numstat`）

- **6 文件，+10167 / −2296**：`reports/fusion/isfire_prep_r744.json` +10053/−2204、`isfire_prep_r744.md` +57/−49、`labscope_video_smoke.json` +2/−6、`.md` +1/−3、`shelf_audit_ui.md` +9/−7、`scripts/isfire_prep_r744.py` +45/−27。`src/tests` 现已 0 未提交。
- **口径说明**：全仓 355 个 ` M` 中大量是 Windows CRLF 自动转换产生的成对增删（例如多个 `reports/iter_*` 报告各 +N/−N，忽略 CR 后内容 0 差异）；以上 +10167/−2296 仅统计上述关键路径。初版快照（`src/tests` 未提交时）关键路径为 9 文件 +10204/−2302，其中含已提交的 src +20/−1、tests +12/−0 与 `autonomous_risk_orchestrator_r750.md` +5/−5。

### 2.4 写入后并发更新（01:17:38 观察；未重跑）

- `a723895a6bff64bb278a32afcb3a953fb57de814`（`a723895`，2026-12-20 01:16:53 +0800，`Add Kimi AI audit of 21 real_ehs_upc_2025 images (6 yes/2 partial/13 no; out-of-scope hazards)`）现为最新 HEAD；父提交 `b8dbe3d`。
- `git diff --stat b8dbe3d..a723895`：仅 `reports/fusion/POST_RELEASE_1218NOON.md`、`acceptance_gap_register.md`、`kimi_upc2025_risk_audit_r752.json/.md`、`night_shift_state.json` 5 文件 +414/−1（均为报告/文档/状态）；**无 src/tests/scripts/configs/snapshots 变更**。因此测试计数（HEAD `b8dbe3d` 上为 clean 2221、工作树 2222）与回滚/回放结论不改；最新 HEAD `a723895` 未再单独复跑。
- 01:17:38 的 `git status --short`：**964 = 607 `??` + 357 ` M`**（并发写入中，较 01:15:52 的 963 +1），含本报告两文件 ` M`、并已含提交进 `a723895` 的 kimi_upc 两文件；队友 task-124 新写入 `reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_secondpass_candidate_r7/`（未跟踪目录）及 `reports/fusion/blind_v2_kimi_ai_secondpass_snapshot_candidate_r7.json/.md` 两个 `??`（共 3 个新 `??`）。**r7 是新并发候选，不在本审计 r6/r5/r1–r4 校验范围内**，未评估其内容/SHA/授权。
- 01:17:38 快照目录 `git status --short --ignored reports/real_ehs_blind_v2_snapshots` 为 **1 条（即新 r7 未跟踪目录）**、`git diff --name-only HEAD` 仍 **0**；既有 6 个快照目录无 tracked 改动，r6/r5/r1–r4 哈希与行数结论仍成立，未重算/未修改。

## 3. clean worktree 与清理

- 首次 `clean_wt` 在 `59f454b`：`git worktree add --detach` exit 0；主区 `.venv`、cwd clean、未设 `PYTHONPATH`；2220/3/2（30.92s pytest、32.17s wall）。warning 路径显示 `clean_wt\src\calibration.py:134`。
- 中途 `clean_wt2` 在 `ff98e7c`：2220/3/2（32.80s pytest、33.88s wall）。
- **最终 `clean_wt3` 在 `b8dbe3d`**：`git rev-parse HEAD` 核对同一 full SHA；2221/3/2（32.76s pytest、33.78s wall）；replay 脚本也在此运行并验证 diff 0。
- 三个 clean worktree 的 `git status --porcelain` 均为 **35 条**（抽查前 5–10 条为 ` M scripts/*.py`），`git diff --ignore-cr-at-eol --numstat` 均为 **0 行** → tracked 内容差异为 0，属 Windows `core.autocrlf=true` 检出 CRLF 产物，不是源码改动（与 r749 一致）。clean 用主区 venv、ignored 模型/数据缺失，不是字节级隔离环境。
- 全部临时 worktree 已 `git worktree remove --force` 删除（exit 0、`Test-Path` false）；最终 `git worktree list` 仅剩主区 `b8dbe3d [1218noon]` 与既有 `lab-v013-core`、`snap_r750_cleanwt`、`snap_r750_cleanwt_commit`，未触碰其他既有 worktree。

## 4. r6 / r5 与旧快照 SHA256、行×列、flags

主工作树逐字节 SHA256 对照各目录 `SHA256SUMS.txt`（`verify_snapshots_r752.py`，完整明细 `snapshots_verification_r752.json`）：

| 快照（`reports/real_ehs_blind_v2_snapshots\`） | SHA | CSV 数据行×列 | 字节 / 换行 | manifest flags |
| --- | --- | --- | --- | --- |
| `v20261219_provisional_human_override` (r1) | **4/4** | 147 × 28，宽度全一致 | 87,068 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r2` (r2) | **4/4** | 147 × 28，宽度全一致 | 87,078 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r3` (r3) | **4/4** | 147 × 28，宽度全一致 | 86,752 B；148 CRLF | 全 false |
| `v20261219_provisional_human_override_r4` (r4) | **4/4** | 147 × 28，宽度全一致 | 86,752 B；148 CRLF | 全 false |
| `v20261220_lf_canonical_r5` | **6/6** | **147 × 28**，宽度全一致 | 86,604 B；LF-only 148 行 | 全 false |
| `v20261220_kimi_ai_review_candidate_r6` | **6/6** | **147 × 44**，宽度全一致 | 134,898 B；LF-only 148 行 | 全 false |

- **合计 28/28 匹配，bad=0、missing=0**。各 manifest 顶层 `is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false`。
- **r6**：`snapshot_id=blind_v2_v20261220_kimi_ai_review_candidate_r6`、`version=2026-12-20.6-ai-review-candidate`、`created_at=2026-12-20T00:55:00+08:00`、`snapshot_type=internal_non_gold_ai_visual_review_candidate_snapshot`；`counts.candidates=147`、`human_unique=43`、`provisional_only=104`、`kimi_ai_reviewed=104`（yes12/no49/partial43）、`provisional_vs_kimi_ai_status_conflicts=85`；派生 `is_gold_true_count=0`、`evaluation_eligible_true_count=0`、`blind_metric_eligible_true_count=0`、`freeze_eligible_true_count=0`。**非 gold、非 blind 验收资格、非公开发布、协议标签未冻结。**
- **r5**：`snapshot_id=blind_v2_v20261220_lf_canonical_r5`、`version=2026-12-20.5`、`created_at=2026-12-20T00:19:31+08:00`、`snapshot_type=internal_versioned_provisional_human_override_snapshot`；147 行 ×28 列，LF canonical。`SHA256SUMS.txt` 自身 SHA256：r5 `e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599`；r6 `334082868e21cde6bf4a961d3845bd99520a6718e039246798222b94d5622bb6`。
- **旧快照未改证据**：`reports/real_ehs_blind_v2_snapshots` 在 `01:02:33` 与 `01:10:24` 两次复核 `git status --short --ignored` **0 条**、`git diff --name-only HEAD` **0 条**；`ff98e7c`/`ad57375`/`b8dbe3d` 的 diff 均无快照文件。r1–r4 仍 CRLF 且各自 4/4；r5 LF 6/6、r6 LF 6/6；`git log` 显示 r5 引入于 `a9286f3`、r6 于 `59f454b`，提交说明 “r5 untouched”。
- **边界**：SHA 只在主工作树验证，未在 clean checkout 重测旧 r1–r4 的字节哈希（r749 曾发现旧 md/csv 在 clean LF 化后哈希不可移植；r5/r6 已 canonical LF，但本审计未重算 clean-tree 哈希）。快照校验只证明字节哈希/维度/flags，不证明标签语义正确或验收。

## 5. 回滚稳定点、旧点检出与回放

`git rev-parse --verify <short>^{commit}`、`git cat-file -t`、`git rev-parse <short>^{tree}`、`git merge-base --is-ancestor <c> HEAD`、`git branch -a --contains`：下表 **12 个全部为 commit、树存在、是最终 HEAD `b8dbe3d` 的祖先、被 `1218noon` 包含**。

| short | full commit | tree | 时间 (+08) | subject（简） |
| --- | --- | --- | --- | --- |
| `b5dcab7` | `b5dcab76d22e9aa06e54c9a12840e8d43a66a4dc` | `faa56fc27b1102b83632f5902a6016d6836f49aa` | 12-19 13:44:02 | guard confidence and abstention replay prototype |
| `e0f8757` | `e0f87573131be68868d1b586778129481ebd1eb5` | `c550a9ba9953cfb591735dd12049b896726854e8` | 12-19 15:37:59 | distilled student confidence sweep |
| `43d7a48` | `43d7a48aaf5f03950e036bedafa136414642661b` | `1241001e95f930b6a170a4c19c46d3088ca6ce90` | 12-19 18:52:53 | object-level human GT v1, GT245 eval, dual-path async prototype |
| `834143d` | `834143dba3ebb8846130ed0368bccdf363e59f09` | `26bc006147be468836235a7ea6a41d0ac6414f6f` | 12-19 21:53:51 | KimiCode AI weak bboxes for 13 missing containers |
| `23881d2` | `23881d281d5387ac312821a38e9405a0bc521296` | `fcb799d20e998680c22b17117f9248cea405767e` | 12-19 21:58:19 | KimiCode AI weak bboxes for 19 missing containers |
| `79896c7` | `79896c7accc782e54fc8eaaab722ad211e2d5ccc` | `968168b62a5a0fd5003818cc1aaaace12c244f75` | 12-19 22:08:54 | residual active-heat state machine 17 tests + gate integration |
| `a9286f3` | `a9286f3d5587a0803f71a187029ab10cd019302f` | `d83dbf85ff3cb1b2076902fea7e8ad4c32f995ca` | 12-20 00:30:38 | canonical-LF blind_v2 snapshot r5 |
| `a80347b` | `a80347b5df8bc0738ae0f6d895910831762acd23` | `9ff4eb5a9e2c3a93d498bf6fa87f90f758b235b0` | 12-20 00:35:32 | end-to-end shadow orchestrator v2 (43 tests) + r5 verification |
| `59f454b` | `59f454b0b44296a47fd56bfe8027354d1b16596b` | `349b5fa692006475b580ceee80179438f659c33e` | 12-20 00:52:46 | AI-reviewed blind_v2 internal candidate r6 |
| `ff98e7c` | `ff98e7ce3c1aa098a35eddcfe22ea03f1d88e035` | `bf089229460119fc6a4773a38c236157d689ebc7` | 12-20 01:02:36 | low-memory container fine-tune pilot v3 diagnostic |
| `ad57375` | `ad5737589ae329a2a6af4a81d35498f0a048d9a9` | `72d25029f0fc2ecc0c7d06648c0fcbaecbcbfce8` | 12-20 01:08:34 | Kimi partial second-pass review + orchestrator patch (44 tests) |
| `b8dbe3d` | `b8dbe3db65fae5dac5fc7238361e7ee18c8a9b22` | `bdd372679c7aab2a8cc237cf5e1cef37b7d3efd1` | 12-20 01:08:35 | r752 regression audit（当前 HEAD） |

- 前 6 个是 r749 旧稳定点（`b5dcab7`、`e0f8757`、`43d7a48`、`834143d`、`23881d2`、`79896c7`）；新增检查 `a9286f3`、`a80347b`、`59f454b`、`ff98e7c`、`ad57375`、`b8dbe3d`。`git tag -l` 仅 `candidate-v0.13`、`v0.1.0-week1-20261218`；回滚点按 commit 历史定位，不依赖专用 rollback tag。
- **旧点检出 smoke**：临时 `rollback_wt` 检出 `43d7a48`（add exit 0，detached），`PYTHONPATH=<rollback_wt>`，运行 `pytest -q tests/test_repo_sanity.py tests/test_reagent_storage_rules.py tests/test_safety_agent.py` → **73 passed in 1.65s**（exit 0，wall 2.43s）；`pytest --collect-only -q` → **1935 tests collected in 2.81s**（exit 0，wall 3.93s）；与 r749 旧点一致。日志 `rollback_smoke_43d7a48.log`、`rollback_collect_43d7a48.log`；随后 worktree 移除（exit 0、不存在）。
- **回滚边界**：验证 commit/tree 有效性、祖先关系、旧点可检出、73 smoke、1935 收集基线及 r749 文件级恢复先例；**不是完整部署回滚演练，不证明数据库/模型二进制/外部服务可回滚，也不代表旧版可替代当前版**。

## 6. 限制与解读（必须随结果一起读）

1. **tests pass ≠ accuracy / acceptance / safety**：2222/2221 是单元/集成回归通过数，不是检测精度、召回/FPR、独立测试、现场安全或产品验收。r6 是 non-gold、blind_metric_eligible=false 的 AI 视觉复审候选快照；flags false、`is_gold_true_count=0` 只是元数据声明。r5 同为内部 non-gold 快照。
2. **证明力有限**：replay 仅 post-hoc dev shadow AI 证据的 wiring（48/48 槽、37/37 帧、ledger verify），静态单帧、无时序/防抖、非独立 test、非人工金标、非 FPR/召回/验收；快照校验只证哈希/CSV 维度/flags，不证标签语义正确或可验收。
3. **未实际执行的测试**：2 个符号链接越界用例因 Windows 无 `SeCreateSymbolicLinkPrivilege`（WinError 1314）跳过，安全断言未覆盖；clean 另跳过 yolo 默认权重用例（ignored 模型缺失）。**skip 不算 passed。**
4. **2 个 strict xfailed 不是通过**：既有已知 bug（错误状态未清、hard override 未在 expert 成功路径生效），不能从“无失败”解读为已修复。3 条 warning 为 NumPy `trapz` 弃用（技术债，非失败）。
5. **工作树/HEAD 关系随提交变化**：初跑时 orchestrator patch+tests 未提交（clean 缺该新测试，2220 vs 工作树 2222）；`ad57375` 提交后，最终 HEAD clean 已含 44 个 orchestrator tests，clean 2221 vs 工作树 2222，差异仅 ignored yolo 模型。不要把初跑 clean 2220 当作最终 HEAD 基线，也不要将工作树脏状态等同于 HEAD 初态。
6. **clean worktree 非字节级隔离**：使用主区 `.venv`，ignored 模型/数据缺失；三版 clean 均有 35 条 CRLF-only tracked 状态项（忽略 CR 内容差异 0）。不是独立 venv/部署构建环境。
7. **快照 SHA 只在主工作树验证**：未在 clean checkout 重测旧 r1–r4 的字节哈希（r749 的 CRLF/LF 可移植性 caveat）；r5/r6 LF canonical 但未在 clean 树重算；未改快照。28/28、147×44、flags false 不等于 gold 或验收。
8. **状态/HEAD 是移动快照**：窗口内 HEAD `59f454b`→`ff98e7c`→`ad57375`→`b8dbe3d`；状态 962→963→瞬态 966→提交后 959（01:10:24）→报告保存并并发新增后 **963（01:15:52，606 `??`+357 ` M`）**→队友提交/写入后 **964（01:17:38，607 `??`+357 ` M`，HEAD `a723895`；含未评估的新 r7 候选目录与两份 r7 报告）**。`a723895` 仅相对 `b8dbe3d` 改 reports/fusion 文档与状态（5 文件 +414/−1），未改代码/测试/配置/既有快照，因此无需重跑且测试结论仍对应 `b8dbe3d`；本报告不覆盖 `a723895` 之后的提交/写入，也不评估 r7。
9. **时间波动**：耗时为本机计时（初跑工作树 32.77s、最终 38.17s；clean 30.92–32.80s），受缓存/并发影响；各轮计数稳定，无 flaky/回归；最终轮 failed/errors=0，无失败可诊断。

## 7. 证据文件（`D:\XHHinfo\tmp\regression_r752\`）

- pytest：`pytest_working_tree.log`、`pytest_working_rs.log`、`pytest_clean_head_wt.log`、`pytest_clean_rs.log`、`pytest_working_ff98e7c_rs.log`、`pytest_clean_ff98e7c_rs.log`、`pytest_working_b8dbe3d_rs.log`、`pytest_clean_b8dbe3d_rs.log`
- 定向/replay/回滚：`key_tests_working.txt`、`key_tests_clean.txt`、`replay_script_clean_head.log`（59f454b）、`replay_script_b8dbe3d.log`（最终）、`rollback_smoke_43d7a48.log`、`rollback_collect_43d7a48.log`
- 状态/快照：`git_status_short.txt`（首次 962 条原始 porcelain）、`verify_snapshots_r752.py`、`snapshots_verification_r752.json`
- 报告：`reports/fusion/regression_audit_r752.json`（机器可读）、`reports/fusion/regression_audit_r752.md`（本文件）。

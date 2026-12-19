# 回滚 / 全量回归 / 证据链审计（r744 · task-88）

- **审计 agent**：`rollback-audit-r744`（CommandCode）
- **审计对象**：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- **审计时间窗**：2026-12-19 19:12–19:30（Asia/Shanghai）
- **测试与回滚演练锚点 HEAD**：`7aaa46c`（`7aaa46c5102916def75991059cb94493e8ffac66`，branch `1218noon`）。19:23:50 前 HEAD 未变；之后 Lead 陆续提交 `40d238f`、`e59e306`（均只新增/更新 `reports/fusion/*` 与 `scripts/*`，**零 `src/`、`tests/` 改动**），报告定稿时 HEAD=`e59e306`，详见 §9。
- **操作边界**：未改任何源码/测试/默认配置/数据；未 `git add` / `commit` / `push`；只新增本报告（及同名 `.json`）。临时日志在 `D:\XHHinfo\tmp\rollback_audit_r744\`；临时 clean worktree 已创建、使用并安全移除。主工作树未被 checkout/restore 触碰。
- **重要背景**：审计期间工作区是“活的”，其他 agent 仍在写入。未跟踪文件从 19:12 的 **608** 增至 19:23:50 的 **615**（+7），HEAD 仍未变；所有计数均为带时间戳的快照，提交前须重新核对。

## 0. 结论速览

| 项目 | 结果 |
|---|---|
| 工作树全量 pytest | **exit 0：1974 passed, 2 skipped, 2 xfailed, 3 warnings**（95.33s；wall 99.2s）；**0 failed / 0 error** |
| HEAD clean worktree 全量 pytest | **exit 0：1973 passed, 3 skipped, 2 xfailed, 3 warnings**（94.55s；wall 97.6s）；**0 failed / 0 error** |
| 两者差异 | 恰 1 条：clean worktree 缺被 `.gitignore` 忽略的 `models/yolo11n.pt`，`test_default_weights_prefer_person_capable_yolo` 由 passed 变 skipped；非代码/新模块问题 |
| 工作树 status（19:12 快照） | 960 行 = **608 untracked + 352 modified**，0 staged；19:23:50 快照 = **967 行 = 615 untracked + 352 modified** |
| 352 个 tracked modified | 全部在 `reports/`；其中 **349 个仅 CRLF/LF 行尾变化**；**3 个有真实内容变化**（均 `reports/fusion/`），其中一个疑似证据回退，需 Lead 复核 |
| 关键未提交产物（19:23:50 快照） | **25 个未跟踪文件**（`reports/fusion/` 19 + `scripts/` 6）+ 3 个 modified fusion 报告；`tests/`、`src/` 无新增/修改 |
| 回滚检查 | 旧提交 `b5dcab7` / `e0f8757` / `43d7a48` 均为有效 commit；历史源码 blob 可检出；临时 worktree 实际回退到 `b5dcab7` 成功且该点 smoke 26 passed；文件级 restore 往返成功 |
| 快照证据链 | v2.0–v2.3 四个快照目录全部保留、git-tracked、干净；**16/16 个清单文件 SHA-256 校验 OK** |
| 总体判断 | **HEAD 可复现、可回滚、证据快照哈希完整；但工作区有大量未提交/仍增长产物与 1 处需复核的内容回退。绿灯只证明既有功能可运行，不证明模型精度或验收。** |

---

## 1. 工作树全量 pytest

**命令**（cwd = 仓库根，使用项目 venv）：

```powershell
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest -q
```

**结果**（`working_pytest.meta` / `.log`）：

- 开始 `2026-12-19T19:12:01.125+08:00`，结束 `19:13:40.248+08:00`，wall **99.2s**；pytest 自报 **95.33s**
- **exit code 0**
- **`1974 passed, 2 skipped, 2 xfailed, 3 warnings in 95.33s (0:01:35)`**
- 合计 1978 个测试结果（1974+2+2）；**0 failed、0 error；没有失败 traceback**。
- 2 个 `xfailed` 分布在 25% 进度附近（预期失败，clean worktree 同样 2 个）；3 条 warning 为 `tests/test_iter_forecast_evolution.py` 触发的 `src/calibration.py:134` NumPy `trapz` `DeprecationWarning`（3 条 warning 行，非失败）。
- **没有 symlink 测试失败**：Windows 无创建符号链接特权（`WinError 1314`）使 `tests/test_server_api.py` 的 2 条用例 SKIPPED（clean `-rs` 重跑已证实；工作树 2 skipped 据此判断为同 2 条环境 skip），属既有环境限制，不是本次改动回归。
- 本次全量测试跑在 19:12 的工作树状态；之后其他 agent 新出现的未跟踪脚本/报告不在快照内（但 `src/`、`tests/`、`scripts/` 无 tracked 改动，HEAD 未变）。

**补充定向测试（工作树）**：

- `python -m pytest -q tests/test_autonomous_risk_shadow.py` → **43 passed in 2.44s**，exit 0。
  - 实际文件名是 **`src/autonomous_risk_shadow.py`** 与 **`tests/test_autonomous_risk_shadow.py`**（任务文字里的 `autonomy_risk_shadow.py` 拼写少了 `ous`）；提交 `8f56dd3` 引入，HEAD blob：src `fdc53771211f...`，tests `08580d560744...`。文件内 21 个 `def test_` 经参数化收集为 43 条，全部通过。
- `python -m pytest -q -rs tests/test_benchmark_streaming.py`（工作树）→ **5 passed in 2.58s**，exit 0。

**日志**：`D:\XHHinfo\tmp\rollback_audit_r744\working_pytest.log`（PowerShell 重定向为 UTF-16LE，另有 `working_pytest_utf8.log` 可读副本）、`working_pytest.meta`。

---

## 2. 工作树 `git status --short` 摘要（未提交产物盘点）

**命令**：`git -C <repo> status --short`（首次快照写入 `D:\XHHinfo\tmp\rollback_audit_r744\git_status_short.txt`，19:12:09；最终快照 `git_status_short_final.txt`，19:23:50）

| 时点 | 总行数 | untracked `??` | modified ` M` | staged |
|---|---:|---:|---:|---:|
| 19:12:09 | **960** | **608** | **352** | **0**（`git diff --cached --stat` 空） |
| 19:23:50 | **967** | **615** | **352** | 0 |

- 未跟踪按顶层：19:12 为 `reports` 585、`data` 18、`scripts` 3、`tmp_ds_lowap_a` 1、`tmp_chemist_eye_5` 1；19:23:50 为 `reports` 589、`data` 18、`scripts` 6、上述 2 个 `tmp_*` 目录各 1。报告本体写入后还会再 +2 untracked（本 md + json）。
- 未跟踪 `reports/` 大类（19:12 行数，文件数）：`reports/targeted_data` 249、`reports/risk_parallel` 115、`reports/commons_lab_candidates` 30、`reports/chemeq25_v3` 24、`reports/data_integrity` 20、`reports/rfdetr_ab` 19、`reports/fusion` 15→19、`reports/flammable_recall` 14、`reports/commons_lab_risk_candidates` 11、`reports/streaming` 10 等。
- 未跟踪 `data/` 18 行：`data/augmentation_candidates/{images,labels}/`、`data/chemeq25*/`（4 组 clean/v3 目录）、`data/commons_lab_{candidates,incident_candidates,risk_candidates}/`、`data/ctg2/`、`data/real_ehs_blind_v2_candidates/`、`data/targeted_candidates/`、`data/synthetic_risk_round2/flammable_{04,05,06,neg_01,neg_02,neg_03}.png`。根目录 `tmp_ds_lowap_a/`、`tmp_chemist_eye_5/` 看起来是临时目录，不应盲目入提交。
- **`src/`、`tests/`、`scripts/` 无任何 tracked 修改**；`scripts/` 仅有 6 个 untracked（见下表）；`tests/`、`src/` 无新增未跟踪文件。

### 2.1 352 个 tracked modified 的真相：349 个只是行尾，3 个是内容

- `git diff --shortstat` → `352 files changed, 160153 insertions(+), 160157 deletions(-)`（含 CRLF→LF 噪声，会吓人）。
- `git diff -w --shortstat` → **`3 files changed, 12 insertions(+), 16 deletions(-)`**
- `git diff --ignore-cr-at-eol --shortstat` → 同上；`--ignore-cr-at-eol --name-only` 只有 3 个文件。
- 即 **349/352 属纯 CRLF/LF 行尾差异**（追踪文件全部在 `reports/iter_*` 历史迭代目录；git 提示 “CRLF will be replaced by LF”），不应作为内容交付盲目 `git add`。真实内容变化的 3 个都在 `reports/fusion/`：

| 文件 | 真实内容变化（-w diff） | 复核提示 |
|---|---|---|
| `reports/fusion/labscope_video_smoke.json` | `crossConfirmation` 从 `status:"confirmed"`（含 server-api-negative 回执、51 passed/5.70s、`../`/UNC 路径证据、frames junction 边界说明）被改回 `status:"pending"`，只留 agent 名；`executedAt` 也变化 | **疑似证据回退/旧工作区覆盖**：已提交版本是 confirmed+边界说明，当前工作树是 pending。Lead 提交前确认哪个是最终口径；不要顺手把 confirmed 覆盖掉 |
| `reports/fusion/labscope_video_smoke.md` | “双方确认”中 server-api-negative 的 confirmed 回执与边界说明被删，只留“等待回执” | 同上，与 json 同步被降级 |
| `reports/fusion/shelf_audit_ui.md` | 验证章节更新为 `tests/test_gui.py` 14 passed、node --check 通过、全量 900 passed/2 skipped/2 xfailed（历史运行）、浏览器复验、git diff --check；调整后续可接活列表 | 文档更新类，无代码改动；可审后纳入 |

`modified` 按目录：`iter_dev_baseline_1218` 46、`iter_v10_1218` 44、`iter_v11_1218` 44、`iter_v12_1218` 44、`iter_v13_1218` 44、`iter_dev_v11_1218` 42、`iter_dev_v13_1218` 42、`iter_baseline_1218` 38、`iter_visual_probe` 4、`fusion` 3、`iter_evolution_v2` 1。

### 2.2 关键未跟踪交付物清单（最终快照 19:23:50，25 个文件）

下表为 **未跟踪** 的 `reports/fusion/`（19）+ `scripts/`（6）文件；`tests/`、`src/` 无新增。SHA-256 仅列前 12 位，完整值见 `.json` 与 `D:\XHHinfo\tmp\rollback_audit_r744\key_untracked_files_final.json`。

**reports/fusion（19）**

| 文件 | 字节 | SHA-256(前12) | mtime |
|---|---:|---|---|
| `reports/fusion/a3_bbox_proposals_fused_r744.json` | 82452 | `33c4bf0bce91` | 19:15:05 |
| `reports/fusion/a3_object_iou_eval_r744.json` | 833478 | `e0ce4ad66524` | 19:20:23 |
| `reports/fusion/a3_object_iou_eval_r744.md` | 35008 | `fe89b0b7a835` | 19:20:23 |
| `reports/fusion/bbox_reply_audit_r741.md` | 24051 | `94f102fe2cc5` | 17:37:45 |
| `reports/fusion/container_supervised_pilot2.json` | 161267 | `3676844297ce` | 19:23:47 |
| `reports/fusion/container_supervised_pilot2.md` | 24253 | `e8795712185c` | 19:23:47 |
| `reports/fusion/fusion_robustness_r744.json` | 303677 | `1eef38844022` | 19:23:24 |
| `reports/fusion/gui_usability_behavior_stdout.log` | 3772 | `52f4c5a8fde2` | 12-18 23:36:29 |
| `reports/fusion/gui_usability_mobile_probe.json` | 6534 | `da14d57a8b56` | 12-18 23:44:51 |
| `reports/fusion/gui_usability_mobile_probe.mjs` | 3924 | `53cabe8a1857` | 12-18 23:44:40 |
| `reports/fusion/gui_usability_mobile_probe_stdout.log` | 12496 | `d7ca3069e51d` | 12-18 23:44:51 |
| `reports/fusion/gui_usability_mobile_shot.mjs` | 3712 | `72ee8c40450c` | 12-18 23:45:30 |
| `reports/fusion/gui_usability_mobile_stdout.log` | 226 | `64daeaab5bfe` | 12-18 23:41:28 |
| `reports/fusion/gui_usability_probe.py` | 9011 | `dd9833ab07de` | 12-18 23:43:39 |
| `reports/fusion/gui_usability_pytest.log` | 204 | `b0c973d187d3` | 12-18 23:36:08 |
| `reports/fusion/gui_usability_result_390.png` | 84833 | `b85eb4187e47` | 12-18 23:45:43 |
| `reports/fusion/gui_usability_settings_390.png` | 36862 | `8b8036ba82d8` | 12-18 23:45:44 |
| `reports/fusion/gui_usability_settings_probe.json` | 4399 | `ff8d9fe02bef` | 12-18 23:43:52 |
| `reports/fusion/gui_usability_video_stdout.log` | 3748 | `90922fe1013a` | 12-18 23:36:45 |

**scripts（6）**

| 文件 | 字节 | SHA-256(前12) | mtime |
|---|---:|---|---|
| `scripts/a3_object_iou_eval_r744.py` | 93985 | `8da0af5f8b8a` | 19:20:11 |
| `scripts/build_fused_bbox_proposals_r744.py` | 11367 | `8cdedfa6a3f9` | 19:14:58 |
| `scripts/container_supervised_pilot2.py` | 85913 | `4675eeacc7a1` | 19:23:32 |
| `scripts/fusion_robustness_r744.py` | 41852 | `152b64964d5e` | 19:23:18 |
| `scripts/heat_specialist_pilot_r744.py` | 70921 | `989e7d436fe1` | 19:23:13 |
| `scripts/ppe_data_pilot_r744.py` | 79387 | `6a2cfa77523f` | 19:19:20 |

- **object-iou-r744 的交接哈希与本次实测一致**（19:23:50）：脚本 `8da0af5f…`、json `e0ce4ad6…`、md `fe89b0b7…`；其 `[完成] task-81` 广播可与此交叉核对。
- **其他 untracked 脚本/产物仍在增长**：19:20 首测时 `scripts/container_supervised_pilot2.py` 为 78,473B / `087213eb…`，19:23:50 已变为 85,913B / `4675eeac…`；`heat_specialist_pilot_r744.py` 69,228B → 70,921B；19:23:47 才落盘 `container_supervised_pilot2.json/.md`；19:23:24 落盘 `fusion_robustness_r744.json`。因此上表是**瞬时快照**，Lead 提交前必须重新 `git status` 与重算哈希。
- 相对 19:12 快照新增的 7 行（19:23:50）：`reports/fusion/{a3_bbox_proposals_fused_r744.json, container_supervised_pilot2.json, container_supervised_pilot2.md, fusion_robustness_r744.json}` 与 `scripts/{build_fused_bbox_proposals_r744.py, fusion_robustness_r744.py, ppe_data_pilot_r744.py}`；无文件消失。

---

## 3. HEAD clean worktree 全量 pytest

**命令**（先建 detached clean worktree，再在其 cwd 用主仓库 venv 跑全量）：

```powershell
git -C D:\XHHinfo\projects\lab-safety-agent-v0.1 worktree add D:\XHHinfo\tmp\rollback_audit_r744_wt HEAD
# 在 D:\XHHinfo\tmp\rollback_audit_r744_wt 下：
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest -q
```

- `worktree add` exit 0；`HEAD is now at 7aaa46c`；创建后 `git status --short` 为 **0 行**；78 个 `tests/test_*.py` 与主树相同。
- 运行开始 `2026-12-19T19:12:43.729+08:00`，结束 `19:14:21.285+08:00`，wall **97.6s**；pytest 自报 **94.55s**；**exit 0**。
- **`1973 passed, 3 skipped, 2 xfailed, 3 warnings in 94.55s (0:01:34)`**；合计仍 1978 个结果；**0 failed / 0 error**。
- clean 相比工作树：**少 1 个 passed、多 1 个 skipped**；其余完全一致（xfailed 2、warnings 3 同类）。
- 为定位差异，在 clean worktree 再跑 `-q -rs`（19:14:54–19:16:13，wall 78.9s，pytest 75.85s，exit 0；`1973 passed, 3 skipped, 2 xfailed, 3 warnings`），skip 原因如下：
  1. `tests\test_server_api.py:246`：创建符号链接 `WinError 1314`（客户端没有所需的特权）→ 2 条 SKIPPED；
  2. `tests\test_benchmark_streaming.py:37`：**`local yolo11n.pt is unavailable`** → 1 条 SKIPPED。
- 根因：主工作树有 `models/yolo11n.pt`（**5,613,764 B**，SHA-256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`），它被 `.gitignore:88 (models/*.pt)` 忽略、**不在 HEAD 中**；clean worktree 没有该权重。工作树定向重跑 `tests/test_benchmark_streaming.py` 为 **5 passed in 2.58s**，故差异是本地权重资产缺失，不是代码/新模块失败。
- **含义**：HEAD 单独 checkout 能跑出 1973 passed / 3 skipped，全部代码逻辑结果可复现；若要在新 clone 精确复现 1974 passed，须另行放入与 `.gitignore` 分开归档的本地权重 `models/yolo11n.pt`（以及使用主仓库 `.venv` 环境）。clean worktree 使用主仓库 `.venv`（worktree 自身无 `.venv`），不是独立依赖重建。
- **worktree 清理**：验证路径为 `D:\XHHinfo\tmp\rollback_audit_r744_wt`、`git worktree list` 唯一匹配、dirty=0 后执行 `git worktree remove`（exit 0）；`Test-Path` 为 False；`git worktree list` 恢复为原两项（主树 + 既有 `lab-v013-core`）。主工作树无改动。
- 日志：`clean_wt_pytest.log` / `clean_wt_pytest_utf8.log` / `clean_wt_pytest.meta`、`clean_wt_pytest_rs.log` / `_utf8.log` / `.meta`。

---

## 4. 回滚检查与演练（只动临时 worktree，不破坏主树）

### 4.1 引用与提交对象

- `git cat-file -t`：`b5dcab7`、`e0f8757`、`43d7a48`、`7aaa46c`、`2f6ca0e`、`32709d7`、`8f56dd3` 全部为 **commit**。
- `b5dcab7` = `b5dcab76d22e9aa06e54c9a12840e8d43a66a4dc`，2026-12-19 13:44:02 +0800 `Add guard confidence and abstention reporting replay prototype with tests`
- `e0f8757` = `e0f87573131be68868d1b586778129481ebd1eb5`，15:37:59 +0800 `Add distilled student confidence sweep: best F1 still below COCO-s baseline`
- `43d7a48` = `43d7a48aaf5f03950e036bedafa136414642661b`，18:52:53 +0800 `Add object-level human GT v1, GT245 eval, and dual-path async prototype results`

`git log --oneline -12`（19:12 快照）：

```
7aaa46c Add 7-risk-type capability matrix and 4-day P0/P1/P2 action list
2f6ca0e Add A4 normal FP policy gates (R1 cuts 22->14 candidate frames) and bbox sheet06
32709d7 Add V2 x tiled fusion probe: GT245 zeroGT0 best P87.78/R79.18/F1.8326
8f56dd3 Add end-to-end autonomous risk shadow orchestrator, 43 tests, replay demo and report
af9843d Add local/open data scout findings for container/heat/PPE and 4-day augmentation shortlist
43d7a48 Add object-level human GT v1, GT245 eval, and dual-path async prototype results
fb3e08f Add human-supervised container fine-tune pilot: negative, not adopted
6c59bee Add heat/active human bbox review worksheet (8 images) and send to user
53c3a49 Switch bbox sheet05 to strict <=10-box union candidates (#32/#40/#01/#39)
dd3d4b1 Resolve #36 missing6 (GT7); 12-image human bbox mini totals; notify agents
7abdf01 Archive pre-r743 swarm plan and old task status
cfdf233 Record sheet04 bbox replies (#25 GT7; #36 pending) and launch 8-way mega swarm for 4-day autonomy push
```

### 4.2 `e0f8757:scripts/record_bbox_confirmations.py` 不存在——不是丢失

- `git show e0f8757:scripts/record_bbox_confirmations.py` 报 `fatal: path ... exists on disk, but not in 'e0f8757'`，确实 **ABSENT**。
- 该文件在 **`54f5870`**（2026-12-19 15:55:48 +0800 `Add bbox confirmation reply parser with 13 tests and tool doc`）才加入；`54f5870` 是 HEAD 的祖先（`git merge-base --is-ancestor 54f5870 HEAD` 返回真）。
- 文件在 HEAD：blob `a813ad5cca51d55efa09e9049f7caaa712fdf940`，10,929 B；工作树 `git hash-object scripts/record_bbox_confirmations.py` 同为 `a813ad5cca...`。故“在 e0f8757 不存在”符合历史，文件当前完整且已提交，不算证据缺口。

### 4.3 历史源码 blob 可检出（`git rev-parse` / `cat-file`）

| 提交:路径 | blob（前10） | 类型 | 大小 |
|---|---|---:|---:|
| `b5dcab7:scripts/a3_conf_sweep_probe.py` | `7e165de175` | blob | 5,723 B |
| `e0f8757:scripts/a3_conf_sweep_probe.py` | `7e165de175` | blob | 5,723 B |
| `e0f8757:scripts/a3_bbox_proposals_ensemble.py` | `c808608e8e` | blob | 11,137 B |
| `e0f8757:scripts/record_bbox_confirmations.py` | — | ABSENT | 后由 `54f5870` 加入 |
| `43d7a48:scripts/a3_object_gt_r743.py` | `17852d8362` | blob | 31,515 B |
| `43d7a48:scripts/a3_reconciled_eval_gt245_r743.py` | `78172ef7c0` | blob | 141,443 B |
| `7aaa46c:scripts/record_bbox_confirmations.py` | `a813ad5cca` | blob | 10,929 B |
| `7aaa46c:src/autonomous_risk_shadow.py` | `fdc5377121` | blob | — |
| `7aaa46c:tests/test_autonomous_risk_shadow.py` | `08580d5607` | blob | — |

- `git diff --name-status b5dcab7 7aaa46c -- scripts src tests`：**A=28, M=1**（唯一共同修改文件 `scripts/build_blind_v2_snapshot.py`；其余均为新增）。`e0f8757..HEAD`：**A=17, M=1**（同一文件）。说明近期演进以增量新增为主，早期稳定点的源码仍在对象库中。

### 4.4 实际文件级回滚往返（临时 worktree）

针对 `scripts/build_blind_v2_snapshot.py`（b5dcab7 版本 blob `486f416055dc...`，e0f8757 同；HEAD 版本 blob `d0147fcdb675...`）：

```powershell
git -C D:\XHHinfo\tmp\rollback_audit_r744_wt restore --source=b5dcab7 --worktree -- scripts/build_blind_v2_snapshot.py
# → exit 0；hash-object = 486f416055dc...（等于 b5dcab7 blob）
# → git status --short: " M scripts/build_blind_v2_snapshot.py"
# → git diff --shortstat: " 1 file changed, 7 insertions(+), 12 deletions(-)"
git -C D:\XHHinfo\tmp\rollback_audit_r744_wt restore --worktree -- scripts/build_blind_v2_snapshot.py
# → exit 0；hash-object = d0147fcdb675...（回到 HEAD blob）；git status --short 0 行
```

另将 `scripts/a3_conf_sweep_probe.py` 从 b5dcab7 restore 进临时 worktree，hash 等于 b5 blob `7e165de175...`（该文件与 HEAD 相同，故 restore 后 status 仍干净），再 restore-back 成功。

### 4.5 整树回滚演练到 `b5dcab7`（临时 worktree）

```powershell
git -C D:\XHHinfo\tmp\rollback_audit_r744_wt checkout --detach b5dcab7
# → exit 0；HEAD=b5dcab7；git status --short = 0 行；文件存在；build_blind_v2_snapshot.py hash=486f416055dc...
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest -q tests/test_abstention_confidence_gate.py
# → 26 passed in 1.93s，exit 0（at b5dcab7）
git -C D:\XHHinfo\tmp\rollback_audit_r744_wt checkout --detach 7aaa46c
# → exit 0；HEAD=7aaa46c；git status --short = 0 行
```

**边界**：对 b5dcab7 只做了 **26 条 smoke**，不是旧全量回归；全量只在工作树与 HEAD clean worktree 验证。旧提交的完整测试是否 100% 通过与当前未跟踪数据/权重有关，不能由本 smoke 外推。真实回滚后仍应按回滚目标版本重新跑全量并重新记录测试数（release_next 文档亦如此要求）。

### 4.6 回滚程序审阅（未在主树执行）

已读 `reports/release/ROLLBACK.md` 与 `reports/release_next/ROLLBACK.md`（只读，不改）：

- **release 程序**：停服并备份 configs/rules/阈值/事件库/人工纠错/上传等运行状态 → 关闭可选开关（如 `SAFETY_LAB_YOLO_EXPERT_ROUTER`、`SAFETY_LAB_YOLO_EXPERT_CONFIG`）→ 用 `src\main.py versions` / `rollback --version <known-good-version>` 恢复部署记录中已批准策略，而不是猜版本 → 核对权重 SHA-256（与 `MODEL_WEIGHTS_SHA256.txt` 对照）→ 保留旧 acceptance run 与指针，不篡改 `last_pass.json` → `scripts\check_env.py` / `main.py status` / 全量 pytest / acceptance 重跑。明确禁止在 dirty 共享工作树 `git reset --hard` 或强切 checkout；未跟踪文件单独归档，源码回滚应在干净 clone 用 `reports/release/source_changes.patch` 或等效归档恢复。
- **release_next 程序**：关 `RISK_FORECAST_ENABLED` / `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`；若部署冻结在对应包且未被后续改动才 `git apply --reverse reports\release_next\incremental_6e26ab2_to_b0ac939.patch`；完整退回 week-1 用干净 clone `git checkout v0.1.0-week1-20261218`；备份数据/策略/事件；不得用回滚把 blind_v1 FAIL 改写成 PASS；回滚后重新跑全量并记录实际测试数，不能沿用旧数字；整体安全验收仍 NO-GO，直到新的授权且冻结的独立真实风险验收通过。
- **归档可用性核对**：tag `v0.1.0-week1-20261218` 存在 → commit `6e26ab2`（`Build verified week-1 release package`，2026-12-18 12:28:13 +0800；另有 tag `candidate-v0.13`）；`reports\release_next\incremental_6e26ab2_to_b0ac939.patch`（12,506,935 B）与 `reports\release\source_changes.patch`（12,630,594 B）均存在。**未执行 apply/reverse**（会改工作树；本次不做）。
- 注意：两份 ROLLBACK 文档针对旧 release 包冻结版本；旧 patch 对当前 HEAD `7aaa46c` 不保证可直接反向套用。本次实际演练走的是 git 提交/文件级恢复（临时 worktree），配置/服务/数据回滚步骤未执行。

---

## 5. 证据链：v2.0–v2.3 快照与 SHA 校验

位置：`reports/real_ehs_blind_v2_snapshots/`。实际目录名并非字面 `v2.0` 等，按 `ERRATA_v2.2_v2.3.md` / manifest 对应如下（ERRATA 明确“v2.2 (r3)”“v2.3 (r4) corrected”，且“旧 v2.0/v2.1/r2/r3 全部保留”）：

| 目录 | 口径 | manifest version | snapshot_labels.csv SHA-256 | snapshot_manifest.json SHA-256 | 清单校验 |
|---|---|---|---|---|---:|
| `v20261219_provisional_human_override` | **v2.0** | `2026-12-19.1` | `2b70cf50c72af8c745c14c6db4107e9bba466da4fbcfa1f85de636c1dbaa46d8` | `ab42f63ca926d6411c293c32980b680ed14a7e7047c27eeb4889aa846725378d` | 4/4 OK |
| `v20261219_provisional_human_override_r2` | **v2.1** | `2026-12-19.2` | `4ba57811821561a304af96b3649958f967701e00fd9a7e9dd11937cd68e05c3c` | `c39b97f048c25319ea9f0f41f425ed6b99f2e540618ed3fe7c0fa9138ec1a39f` | 4/4 OK |
| `v20261219_provisional_human_override_r3` | **v2.2** | `2026-12-19.3` | `11aafb0728a73666c8b56555b57af9fd9c87ccb854e264e93981f3055700e2c9` | `948b3a7467d5d6f2a518ee6f46db76e5c7f7a37c2803160f820346356f41f872` | 4/4 OK |
| `v20261219_provisional_human_override_r4` | **v2.3（corrected）** | `2026-12-19.4` | `11aafb0728a73666c8b56555b57af9fd9c87ccb854e264e93981f3055700e2c9`（与 r3 相同） | `d3373c63e7420a4b54ba83c20fe439b2dc705799837deab18eed8602968e2014` | 4/4 OK |

- 每个目录的 `SHA256SUMS.txt` 列出 4 个文件（`AUTHORIZATION_DECISION.md`、`README.md`、`snapshot_labels.csv`、`snapshot_manifest.json`）。用 `Get-FileHash -Algorithm SHA256` 逐文件比对：**16/16 OK，0 mismatch，0 missing**（`SHA256SUMS.txt` 自身不自哈希）。
- 四个快照目录全部被 git 跟踪（`git ls-files -- reports/real_ehs_blind_v2_snapshots` 21 个文件，含 ERRATA）；`git status --short -- reports/real_ehs_blind_v2_snapshots` 为空（干净、已提交于 HEAD），不是“只留在未提交工作区”。
- ERRATA 内容：v2.2/r3 的“数据/哈希正确”，但 README/AUTHORIZATION_DECISION/manifest limitations 残留旧文案（7 条缺 detail、0097 conflict_pending、需确认 0097）；为 append-only 不改 r3 已哈希文件，新建 v2.3/r4 corrected 文档；数据与 r3 相同（labels 哈希一致），旧版全保留。`snapshot_manifest.json` r4 version `2026-12-19.4`。
- 边界：ERRATA 明确这些是**内部非金标 provisional 快照**（`is_gold=false`、source 授权/104 provisional 未审/双标仲裁等限制不变）；哈希一致只证明文件未被改动，不等于标签已获授权/已验收/金标。

---

## 6. 局限与口径（必须随结果引用）

1. **测试只证功能，不证精度/验收**：`1974 passed` 仅说明当前测试集覆盖的代码路径在此环境可运行；**不能推出模型精度、召回/精确率/F1/AP、泛化、独立盲测或验收达标**。本次审计不改变项目验收状态；release 文档仍写明整体安全验收 **NO-GO**，任何指标宣称须回到对应评估报告及其前提/限制（如 r744 对象级 IoU 是 tiny n=36、人工选定 12 图、V2 循环自证、非独立非验收、post-hoc dev 等）。
2. **clean worktree ≠ 完整环境**：它只有 tracked HEAD 文件；无 `.venv`（沿用主仓库 venv）、无 `.gitignore` 掉的 `models/yolo11n.pt`、无未跟踪 data/evidence。clean 结果 1973 passed 中少的那 1 条就是权重缺失 skip；说明 HEAD 单独不可精确复现 1974，需要另带权重与依赖环境。
3. **工作区 live**：审计期间其他 agent 仍在写未跟踪脚本/报告（19:12 608→19:23:50 615 untracked，HEAD 未变）；哈希/计数会继续漂移，本报告是时点证据。提交前须重新 status/hash；并注意本次全量测试针对 19:12 已存在代码与测试集，后续落盘的新脚本/产物未做独立验收。
4. **349/352 modified 是行尾噪声**：`git diff -w` 只剩 3 个 fusion 报告；不要被 `--stat` 的 16 万行迷惑，也不要把 CRLF→LF 噪声与真实改动混进同一提交。3 个真实内容变更中 `labscope_video_smoke.*` 是 confirmed→pending 的降级，需要确认口径。
5. **没有失败可报**：两次全量均 exit 0、无 fail/error，故无“first traceback”；symlink 两条是 SKIP（WinError 1314 环境权限），不是 fail；`xfailed` 2 条为预期失败，clean/wt 一致；warning 3 条是既有 NumPy trapz 弃用。
6. **回滚演练范围**：旧提交只做了 `b5dcab7` 的 26 条 smoke，未做旧提交全量、未执行配置/策略/权重/acceptance/服务层回滚、未 apply 旧 patch；实际回滚到旧版后必须重跑对应版本全量并按实际计数记录。未跟踪文件/数据不在 git，回滚 git 不会自动清理它们，必须单独归档/保留。
7. **日志编码**：PowerShell `*>` 重定向产生的 `.log` 为 UTF-16LE；`read` 工具可能判为 binary，已生成同名 `_utf8.log` 副本（`*.meta` 为 UTF-8）。raw `.log` 仍原样保留。

---

## 7. 给 Lead 的未提交/复核清单（本次未执行任何提交）

- [ ] **不要 `git add -A`**：会带入 349 个行尾噪声文件、18 行 data 未跟踪项、2 个根目录 `tmp_*`、以及仍在变的生成产物。
- [ ] 重点审阅/选择性纳入：`scripts/` 6 个 untracked（分支/agent 归属见 `git status` 与各 handoff；`a3_object_iou_eval_r744.py` 已由 object-iou-r744 交接确认 3 件套哈希）；`reports/fusion/` 19 个 untracked（含 object-iou、bbox_reply_audit、gui_usability 证据、container_supervised_pilot2、a3_bbox_proposals_fused、fusion_robustness 等）；3 个 modified fusion 报告中 `shelf_audit_ui.md` 为文档更新。
- [ ] **先裁决 `reports/fusion/labscope_video_smoke.json` / `.md`**：当前工作树把已提交的 `crossConfirmation.status="confirmed"`（server-api-negative、51 passed/5.70s、边界说明）改成 `"pending"` 并删回执。若已提交版本才是最终确认，请勿把该回退带入提交（可用 `git restore` 单文件恢复或确认后另行处理——Lead 决定）。
- [ ] `git status --short` 复核：以 19:23:50 为参考，之后本报告 +2 untracked，且其他 agent 可能继续新增；提交前重算。
- [ ] 回滚预案：在干净 worktree 中先复验目标提交（如 `b5dcab7`/`43d7a48`），保留未跟踪证据与权重；勿在 dirty 主树 `git reset --hard`；回滚后按目标版本重跑全量并重记数字（本次已验证 git 层可回退，但非完整发布回滚）。
- [ ] 证据边界：对外表述坚持“功能回归通过/HEAD 可复现/快照哈希一致”，不要写成“模型精度达标/独立验证通过/验收通过”。

---

## 8. 复现命令与日志位置

临时目录 `D:\XHHinfo\tmp\rollback_audit_r744\`：

| 文件 | 内容 |
|---|---|
| `working_pytest.log` / `_utf8.log` / `.meta` | 工作树全量结果、起止/耗时/exit |
| `clean_wt_pytest.log` / `_utf8.log` / `.meta` | clean worktree 全量结果 |
| `clean_wt_pytest_rs.log` / `_utf8.log` / `.meta` | clean worktree `-q -rs` skip 原因复跑 |
| `git_status_short.txt` / `git_status_short_final.txt` | 19:12:09 / 19:23:50 的 status 原样 |
| `key_untracked_files.json` / `key_untracked_files_final.json` | 关键未跟踪文件大小/SHA-256/mtime（19:20:51 中间快照与 19:23:50 最终） |

```powershell
# 工作树全量
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest -q
# clean worktree 全量（临时 worktree 已移除，需要时重新 add）
git -C D:\XHHinfo\projects\lab-safety-agent-v0.1 worktree add D:\XHHinfo\tmp\rollback_audit_r744_wt HEAD
Set-Location D:\XHHinfo\tmp\rollback_audit_r744_wt
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest -q
# 回退前核验（只读）
git cat-file -t b5dcab7
git show --stat e0f8757
git rev-parse 43d7a48:scripts/a3_object_gt_r743.py
git log --oneline -12
```

## 9. 定稿补记：审计期间 HEAD/工作区继续漂移（live workspace）

本审计开始后，其他 agent 与 Lead 仍在提交/写文件。以上 §1–§8 的测试、回滚演练、19:23:50 快照均以 **HEAD=`7aaa46c`** 为锚点，保持真实；以下为之后至定稿的更新，**最终提交前请以最新 `git status`/`git log` 为准**：

| 时间 (+08:00) | HEAD | status 总行 | untracked | modified | 事件 |
|---|---|---:|---:|---:|---|
| 19:12:09 | `7aaa46c` | 960 | 608 | 352 | 首次 status 快照；工作树全量 pytest 起跑（19:12:01） |
| 19:23:50 | `7aaa46c` | 967 | 615 | 352 | 本报告 §2.2 的 25 个关键 untracked 快照 |
| 19:24:30 | **`40d238f`** | — | — | — | Lead 提交 `Add object-level IoU/AP evaluation against 36 human-confirmed boxes (non-independent)`：新增 `scripts/a3_object_iou_eval_r744.py`、`reports/fusion/a3_object_iou_eval_r744.{json,md}`，并更新 `POST_RELEASE_1218NOON.md`、`acceptance_gap_register.md`、`night_shift_state.json` |
| 19:27:38 | `40d238f` | 965 | 613 | 352 | 观察：object-iou 三件套已被提交、不再 untracked；container 三件套仍 untracked（当时脚本 86,527B/`287d7321…`、json 161,268B/`93cfa9fa…`、md 24,609B/`2d35d658…`，与 container-surpilot2 交接一致） |
| 19:28:42 | **`e59e306`** | — | — | — | Lead 提交 `Add round-2 container fine-tune pilot: still negative, not adopted; document auto-lr pitfall`：新增 `scripts/container_supervised_pilot2.py`、`reports/fusion/container_supervised_pilot2.{json,md}`，并更新上述 3 个 fusion 汇总文档 |
| 19:29:10 | **`e59e306`** | **963** | **611** | **352** | 本报告 md 已写入；container 三件套已 tracked；untracked scripts 5 个：`build_fused_bbox_proposals_r744.py`、`fusion_robustness_r744.py`、`heat_specialist_pilot_r744.py`、`ppe_data_pilot_r744.py`、`record_heat_annotations.py`（新出现） |

**对 §1–§4 结论的影响**：

- `git diff --name-status 7aaa46c..e59e306 -- src tests` → **0 个文件**；两笔新提交只碰 `reports/fusion/` 与 `scripts/`（新增 2 个未进测试收集的脚本与若干报告/JSON），**未改任何 `src/`、`tests/` 代码、规则、配置、数据**. 因此 §1 的 1974 passed / 2 skipped / 2 xfailed 与 §3 clean 的 1973 passed / 3 skipped / 2 xfailed，对 `e59e306` 的 `src/`+`tests/` 代码面同样成立（测试与源码树逐字节相同）；clean worktree 未重新在 40d238f/e59e306 上重跑（新增的只是未参与测试的脚本与报告，不改变测试结果）。
- §2 的 352 modified 仍为 352；`git diff -w --shortstat`（对照 `40d238f`，且 e59e306 只新增/更新文件）仍为 **3 files changed, 12 insertions(+), 16 deletions(-)**，真实内容变化仍是 `labscope_video_smoke.json/.md`（confirmed→pending 降级，需 Lead 裁决）与 `shelf_audit_ui.md`；**349 个行尾噪声判断不变**。
- 19:23:50 的“25 个关键 untracked（fusion 19 + scripts 6）”清单是历史快照；随后 object-iou 三件套和 container 三件套先后被 Lead 提交，截止 19:29:10 仍在 untracked 的 fusion/scripts 包括：`reports/fusion/{a3_bbox_proposals_fused_r744.json,bbox_reply_audit_r741.md,fusion_robustness_r744.json}`、12 个 `gui_usability_*` 文件、本报告 md（后续还有 json）+ scripts 5 个（含新 `record_heat_annotations.py`）。`reports/fusion/fusion_robustness_r744.json` 19:28:20 大小为 303,676B（较 19:23:24 的 303,677B 又变 1B），再次证明产物在动。
- **定稿时快照（19:29:10，HEAD `e59e306`）**：`git status --short` 963 行 = **611 untracked + 352 modified**，0 staged；写入本报告 JSON 后再 +1 untracked（约 964 行）。19:27:38 时 `container_supervised_pilot2.*` 最终哈希已与交接吻合；`scripts/heat_specialist_pilot_r744.py` 19:26:56 为 73,384B/`9e4150be…`，仍可能在写。**任何提交前务必重新取数**。
- §4 rollback 证据不受新提交影响：`7aaa46c`、`b5dcab7`、`e0f8757`、`43d7a48` 对象均在；新提交 `40d238f`、`e59e306` 只是在 HEAD 之上追加报告/脚本。旧 commit 仍可检出；若回滚点选在 `7aaa46c` 或更早，上述新增的未提交产物与已提交脚本/报告需按回滚目标分别决策（保留证据 vs 随版本回退）。

> 报告结束。测试通过 ≠ 模型精度/验收通过；本审计未改代码、未提交、未 push。

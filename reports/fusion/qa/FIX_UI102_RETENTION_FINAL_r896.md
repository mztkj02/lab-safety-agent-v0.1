# FIX_UI102_RETENTION_FINAL_r896 — UI1-02 自动 retention 真落地

日期：2026-12-22（Asia/Shanghai）；执行：audit-server-4。**未 commit、未重启；只在 tmp_path 测试，未对真实 reports/* 执行 --apply。**

## 0. 状态

**UI1-02 fixed**（p2_status_audit-ui-1.json 60 条：58 fixed / 2 already_fixed）。
默认 `retention_auto=false`：不改任何数据；开启后由 server 后台 daemon **启动时先跑一次 + 周期跑**，不阻塞请求。

## 1. 改哪些文件

- 新增 `scripts/retention_cleanup_r896.py`：安全清理计划/执行/state/audit 核心。
- `src/preferences_r885.py`：`DEFAULTS["retention_auto"]=False`，加入 `_BOOL_KEYS`（bool 校验/保存）。
- `configs/ux_preferences.json`：`retention_auto:false` + 说明（`retention_days` 说明改为“需配合 retention_auto”）。
- `app/server.py`：
  - retention runtime 区（create_app 尾部）：`_retention_*` helpers、状态/预览/执行 API、daemon scheduler；
  - `/api/analyze`：拿到 `out_dir` + `upload_dir` 后登记当前请求 active 路径，`teardown_request` 释放；
  - 偏好保存/重置成功后 `_retention_after_preference_save(prefs)`（开启就启动/唤醒 daemon；失败只日志，不影响保存）；
  - `from flask import g`（active 路径随请求 teardown 释放）。
- `ui/index.html`：
  - 偏好加 `#prefRetentionAuto`（retention_auto，默认关闭）；旧“保留天数只作脚本参数/系统不会自动删除/本页没有删除 API”文案改准确；
  - `#cleanupBox` 改真实操作：`#retentionPreviewBtn` → POST `/api/retention/preview`（dry-run，不删）→ 显示将删/保护/跳过；`#retentionApplyBtn`（预览有可删才启用）→ `confirm()` 二次确认 → POST `/api/retention/run` `{confirm:true}` → 刷新 `#retentionLast`/records；`#recordsOpenCleanup` 跳到偏好并展开；旧 CLI 留折叠 details（可选，等效命令）。
  - JS 新增 `retentionBrief`, `retentionLastText`, `loadRetentionStatus`, `setRetentionPreview`, `previewRetention`, `applyRetention`；`fillPreferences` / `r892ReadPrefs` 读写 `retention_auto`。
- tests：新增 `tests/test_ui102_retention_final_r896.py`；旧契约按新行为更新 `tests/test_ui_p1_round2_r896.py`、`tests/test_ui_final_integrations_r896.py`、`tests/test_prefs_cost_r885.py`。
- `reports/fusion/qa/p2_status_audit-ui-1.json`：UI1-02 handoff→fixed，附理由/test；原 60 条总数不变。
- 原始输出：`reports/fusion/qa/p2_tests_ui102_retention_final_r896.txt`。

## 2. 自动怎么触发 / 接口

- 开关：偏好 `retention_auto`（boolean，默认 false）；天数 `retention_days`（1–365）。
- `create_app` 末尾读当前偏好：为 true 则 `_retention_ensure_started()`；线程 name=`lab-safety-retention-r896`，**daemon=True**。线程 top 立即 sweep（原 auto true），随后 wait `SAFETY_RETENTION_INTERVAL_S`（默认 3600s，测试可调，clamp 0.05–86400s），循环读偏好——改成 false 后循环仍存活但跳过；再次 true 时 `wake` 立即触发。
- 偏好保存/重置（真实 `/api/preferences`）开启 true 时 `_retention_after_preference_save` 启动/唤醒；通过 preference API 打开后立即 sweep。
- 接口（需要登录/同现有本地安全边界；无新增 key）：
  - `GET /api/retention/status` → `{ok,retention_auto,retention_days,last_run,last_preview,scheduler_started}`；
  - `POST /api/retention/preview` → dry-run（即使 auto=false 也可），**不删**，返回 counts/delete/protected/skipped；
  - `POST /api/retention/run` → 必须 JSON `{"confirm": true}`，否则 400 且不删；人工执行不要求 auto=true（显式确认即可）。
- 错误隔离：`_retention_execute` 包 try/except 返回结构化 `ok:false`；线程循环捕获每轮异常继续；不会拖垮 `/api/analyze` 或偏好保存。`_RUN_LOCK` 进程内串行化，幂等（第二次无候选）。

## 3. 安全边界（cleanup 核心）

`run(root, days, apply=False, active_paths=(), trigger="manual")`：
1. **只扫描** `reports/sessions` 直接子目录：必须 real dir（拒绝 symlink/junction），必须恰好 1 个顶层 `*_report.json` 且可解析、能得到 `report_id`（`events.report_id_for_path`，兼容旧报告目录名）；否则 skipped=`no_or_ambiguous_report`/`report_unreadable`/`report_id_unavailable`，**未知目录不动**。
2. **超期**：递归整棵树（不跟随链接）的 newest mtime 必须 `< cutoff=now-days*86400`；只看目录 mtime 不充分，所以逐文件取最大。
3. **引用保护（fail-closed）**：读 `reports/events.sqlite3`（只读 URI）所有 `report_id`、`reports/review_ledger/**/*.jsonl` 递归所有 `report_id`。命中→protected `referenced_by_events_or_ledger`。DB 损坏/打不开/ledger JSON 坏 → `ok:false`，**不删任何东西**。
4. **其他保护**：`active_paths`（analyze 请求的 out_dir/upload_dir，由 server 在请求期间登记，teardown 释放）命中→`active_run`；git tracked（`.git` 存在时 `git ls-files -z -- reports/sessions reports/uploads`；git 检查失败→fail-closed 不删）；任一层链接→skip。
5. **uploads**：只来自将被删 session 的 report `input_path` 解析出的 `reports/uploads/<stamp>` 直接子目录（resolved 必须仍在 uploads_root，否则不删）。若任一 **surviving** session 的 input_path 仍指向同一 upload 目录→protected `referenced_by_surviving_session`；不删无主/未知 uploads。越界/符号链接不删。测试覆盖 outside path 不删。
6. **TOCTOU/路径逃逸**：候选以相对路径记录、删除前再次 `resolve` 校验仍在 root 且相对路径一致、`is_symlink` 拒绝、重新算 newest mtime（变新则 `not_expired_after_plan` 放弃）；验证后用 `os.replace` 原子改命到 `reports/logs/retention_trash_r896/<uuid>_<name>`，再 `shutil.rmtree` 该私有路径；不是直接对扫描路径递归删。
7. **不删** `reports/logs/**`（state/audit/trash 在其中，legacy cleanup_reports 的 KEEP_REPORT_NAMES 也保护 logs）、代码/configs/其它目录。
8. **state/audit**：`reports/logs/retention_r896_state.json` 存 last_run / last_preview（时间、trigger、ok、counts、deleted、errors）；`reports/logs/retention_r896.jsonl` 每轮 append（apply、计数、deleted_paths、protected_count、errors）。不记录任何 Key。
9. 返回 `counts`: sessions_to_delete/uploads_to_delete/files_to_delete/bytes_to_delete/protected/skipped；`delete` 列项；`protected` 每项 path+reason（相对路径）；`skipped` 同。`apply=true` 另给 `deleted` 实际数 + `errors`；若部分失败 `ok:false, partial:true`。

## 4. 测试（全部 tmp_path，未触真实数据）

- 新 `tests/test_ui102_retention_final_r896.py`：**8 passed in 1.02s**。
  - preview 不删；apply 删旧未引用 session+upload、保留新；second run 幂等 0；
  - events 引用 / ledger 引用 / active_paths / 未知目录 均保护（原因可见）；corrupt events DB → fail-closed 不删；
  - 存活 report 共享的 upload 不删；input_path 越界 outside 不删；
  - Flask `/api/retention/status`、preview 200 不删、run 缺 confirm→400、run confirm→删、last_run/last_preview/audit log；
  - `retention_auto=false` 不启动 daemon 不删；通过 `/api/preferences` patch true 启动 daemon（`daemon=True`）并异步删；`create_app` 时 prefs auto=true 启动自动删；
  - UI 静态：新 ids/API/JS helpers、旧 manual-only 文案不存在。
- 相关 25 文件最终回归：**415 passed in 44.24s**（含新 8；UI/prefs 全组 + gui + server final1/final2 + p2_server4/pagination/events/llm/gui model accuracy 等）。
- `py_compile` server/retention/preferences/new tests exit 0；内联 script 用 bundled node `--check` exit 0；config JSON 可解析；`git diff --check` exit 0。
- 诚实边界：新测试为验收级，但实现完成后一次跑绿，**未另外保存修前红色原始输出**；旧 UI/prefs 测试在改 HTML 后确曾先红（旧 manual-copy 断言），按新契约更新后全绿。
- 只在真实 `reports/sessions` 读目录/引用计数（未 apply、未调 preview 接口），所有删除只在 pytest 的 tmp_path root 发生。

## 5. 仍边界 / handoff

- 只清 `reports/sessions` 中“有明确可解析 report + report_id”的旧报告与对应 uploads；**不自动清**其它旧实验目录、没有 report 的孤儿 uploads、`reports/benchmark*`/else；remains 手动 CLI 可按旧白名单处理。
- 调度是**进程内 daemon**（单 server 进程假设）；多进程/多实例并发没有跨进程 leader lock（模块有进程内 RLock；文件移动串行靠 OS 语义，最坏一实例报 path_changed）。如果需要多 worker 部署，需文件锁/定时任务单例。
- 仅在 server 进程存活期间周期触发；停服后不会在后台自行运行（下次启动先扫一次）。静态 `reports/logs` 不删，trash 的残留在异常中断时留 logs（可后续人工清理）。
- 未改其它 UI4-18/UI2-09 等线索；“清除已保存 API Key”仍 UI2-09 专属，与 UI1-02 retention 不混同。

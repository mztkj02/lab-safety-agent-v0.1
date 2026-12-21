# P2_FIX_audit-prefs_r896 — audit-prefs 12 条逐条收口

- 日期：2026-12-22（Asia/Shanghai）｜处理人：audit-prefs｜未 commit、未重启服务、未删数据。
- 写范围：`src/preferences_r885.py`、`src/events.py`、`src/alert_escalation.py`、`src/incidents.py`、`src/risk_ledger.py`、`src/main.py` + tests（新增 `tests/test_p2_prefs_r896.py`）。未改 `mainpath_wiring_r884.py`、`runtime.py`、`human_review_loop.py`、`app/server.py`、`ui/index.html` 等别 owner 文件。
- 来源：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-prefs — 12 条`（FB-10、PREFS-03/04/06/07/08/09/10/11/12/13/14）。
- 机读状态：`reports/fusion/qa/p2_status_audit-prefs.json`（12 条全在，无丢项）｜原始 pytest：`reports/fusion/qa/p2_tests_audit-prefs.txt`。
- 本轮 pytest **未设 PYTHONIOENCODING**。

## 0. 汇总

| 状态 | 条数 | ID |
|---|---:|---|
| fixed | 5 | PREFS-04, PREFS-09, PREFS-10, PREFS-11, PREFS-12（04/10 为第二轮 handoff 收口，见 §8） |
| already_fixed（前序已修，本轮复验证据） | 4 | FB-10, PREFS-03, PREFS-06, PREFS-07 |
| handoff（含 1 条部分修复） | 3 | PREFS-08（部分）, PREFS-13, PREFS-14 |
| wontfix | 0 | — |

**12/12 均有处置，无静默丢弃。** 第一轮新增 `tests/test_p2_prefs_r896.py` 6 条：修前 **6 failed in 0.53s** → 修后 **6 passed in 0.33s**；相关 18 文件 **326 passed in 26.57s**；FB-10 既有证据 `tests/test_fix_fb09_backend_r896.py` **7 passed in 0.99s**。**第二轮（p2-handoff-alerts-ledger，全仓写权限）把 PREFS-04/PREFS-10 从 handoff 做成真实默认主链端到端**：新增 `tests/test_p2_handoff_alerts_ledger_r896.py` 4 条 → **4 passed in 1.04s**；targeted 17 文件 **205 passed in 26.65s**（exit 0）；**全量 tests 4255 passed, 2 skipped, 6 warnings in 177.53s（exit 0）**。

## 1. 总表（12 条）

| ID | 状态 | 标题 | 代码/证据 | 本轮测试/说明 |
|---|---|---|---|---|
| FB-10 | **already_fixed** | preferences 缺 feedback_tuning_optin 默认项/白名单，update() 抛 KeyError，设置页无开关 | `src/preferences_r885.py:82-89; configs/ux_preferences.json:14,26` | tests/test_fix_fb09_backend_r896.py（7 passed in 0.99s；含 preferences 默认键、/api/preferences 写 feedback_tuning_optin、accuracy_optin 不当 consent）；tests/test_prefs_cost_r885.py 通过（本轮 18 文 |
| PREFS-03 | **already_fixed** | 同 track 告警 resolved 后再触发：旧 alert 被覆盖，_order 重复，alerts/summary 计数矛盾 | `src/alert_escalation.py:131-158,172-174,200-235` | tests/test_fix_prefs_r896.py::test_alert_recurrence_keeps_old_alert_and_unique_order（本轮通过）；tests/test_alert_escalation.py（含 dedup/summary/audit 等）通过。 |
| PREFS-04 | **fixed** | 默认告警通路无升级/复诵：AlertEscalationManager 只在不可达的 replay orchestrator，tick 无人调用，状态纯内存 | `src/alert_escalation_runtime.py (new); src/alert_escalation.py (export_state/restore_state + source fields); app/server.py (runtime closure, analyze hook, /api/alerts* routes); ui/index.html (panel-events cards + JS); tests/test_p2_handoff_alerts_ledger_r896.py (new)` | 新增 tests/test_p2_handoff_alerts_ledger_r896.py::test_default_path_alert_escalation_ack_stops_and_survives_restart（Flask test_client：第1帧无告警/escalation 0 → 第2帧 trigger → tick 多次 reminder→escalated → 同 project create_app 重启恢复 → ack 后 sleep 0.12s 不再新增 reminder → r |
| PREFS-06 | **already_fixed** | preferences.update/set 的读-改-写无锁：并发保存丢字段 | `src/preferences_r885.py:108-183,430-465` | tests/test_fix_prefs_r896.py::test_preferences_concurrent_update_and_set_do_not_lose_fields（本轮通过）；tests/test_prefs_cost_r885.py 通过。 |
| PREFS-07 | **already_fixed** | 偏好校验抛 ValueError/KeyError 而非 PreferenceError → /api/preferences 500 | `src/preferences_r885.py:108-114,242-268,425-455` | tests/test_fix_prefs_r896.py::test_invalid_ipv6_webhook_raises_preference_error_and_does_not_write; ::test_unknown_pref_key_raises_preference_error_and_keeps_keyerror_compat（本轮通过）； |
| PREFS-08 | **handoff** | 事件 resolve 后还能再 confirm/reject：旧『处置记录』清不掉，详情页同时展示矛盾信息 | `src/events.py:421-424; handoff: src/human_review_loop.py:532-574` | 本轮 tests/test_p2_prefs_r896.py（6 passed，含 test_event_store_review_resolved_is_terminal）；完整 UI 回归待 human_review_loop 修后补。 |
| PREFS-09 | **fixed** | import_report/sync_reports 的 imported 把被复核保护跳过的行也算成导入成功 | `src/events.py:305-333` | tests/test_p2_prefs_r896.py::test_import_report_counts_only_rows_actually_changed; ::test_import_report_partial_change_count（新，修前 2 failed → 修后 2 passed）；tests/test_events.py 通过（含  |
| PREFS-10 | **fixed** | IncidentService 与 RiskLedger 全仓零生产调用，无 API/UI 入口 | `src/analysis_observers_r896.py (new); src/risk_ledger.py merge_observation; app/server.py (config + analyze hook + GET routes); ui/index.html panel-events/JS; tests/test_p2_handoff_alerts_ledger_r896.py (new)` | 新增 tests/test_p2_handoff_alerts_ledger_r896.py::test_analyze_feeds_incidents_and_ledger_and_get_apis_show_records、::test_analyze_survives_broken_incident_observer、::test_risk_ledger_merge_observation_preserves_registered_facts；targeted 17 文件 205 passed in 25.1 |
| PREFS-11 | **fixed** | RiskLedger 连接默认 check_same_thread=True 且 put 无锁无事务：换线程就崩，并发 put 版本冲突 | `src/risk_ledger.py:64-95,140-296` | tests/test_p2_prefs_r896.py::test_risk_ledger_can_be_used_from_another_thread; ::test_risk_ledger_concurrent_puts_keep_unique_versions（新，修前 2 failed → 修后 2 passed）；tests/test_risk_ |
| PREFS-12 | **fixed** | review-queue 遇合法 JSON 非对象行（123/[]/null）AttributeError 崩整条命令 | `src/main.py:164-166` | tests/test_p2_prefs_r896.py::test_review_queue_skips_valid_non_object_json_lines（新，修前 failed → 修后 passed）；tests/test_events.py 通过。 |
| PREFS-13 | **handoff** | human_review gate 有两份实现：preferences 的 apply_human_review_gate/effective_debounce_frames 无生产调用，mainpath 另写一份 | `—` | 未修（handoff）；证据：mainpath_wiring_r884.py:299,434 仍为“对齐”注释 + 自实现；grep apply_human_review_gate\|effective_debounce_frames 生产无调用。 |
| PREFS-14 | **handoff** | model_policy 偏好没有任何消费者/UI 输入，文档称由调度层解释，实际无人读 | `—` | 未修（handoff）；证据：全仓 grep model_policy 仅 preferences_r885.py（默认/校验）+ tests/test_prefs_cost_r885.py（本轮 18 文件回归通过）。 |

## 2. 本轮真正改动（先红后修）

### PREFS-09 · fixed — import 计数只算真实变更

- 位置：`src/events.py:305-333`
- 改法：`cursor = conn.executemany(...)` 后 `changed = cursor.rowcount`，`return int(changed) if changed is not None and changed >= 0 else len(rows)`；`sync_reports()` 照旧累加该返回值。SQLite UPSERT 的 `WHERE COALESCE(events.reviewer,'')='' ... NOT EXISTS(event_reviews)` 守卫跳过的行 rowcount 不计。
- 红：`test_import_report_counts_only_rows_actually_changed`（修前返回 1 而非 0）、`test_import_report_partial_change_count`（修前返回 2 而非 1）均 failed；绿：本轮 6 passed。
- 边界：未复核重复 import 仍返 1（既有 test_events.py:92-93 断言 1==1 保持）；无行返回 0；rowcount 不可用（<0）兜底回 len(rows)。

### PREFS-11 · fixed — RiskLedger 线程/并发安全

- 位置：`src/risk_ledger.py:64-95,140-296`
- 改法：`self._lock = threading.RLock()`；`sqlite3.connect(self._path, timeout=10.0, check_same_thread=False)` + `PRAGMA busy_timeout=10000`；`put()` 在 `BEGIN IMMEDIATE` 内读 current/history 最大 version、同事务 INSERT history/current，异常 `rollback()`；`get`、`list_entries`（RLock 可重入）、`rollback`（BEGIN IMMEDIATE）、`delete`、`close` 均持锁。
- 红：跨线程 get/put 修前 `ProgrammingError: SQLite objects created in a thread...`；3 实例×6 并发 put 修前版本冲突；绿：3 实例并发 18 次 put → history version 1..18 连续、entries 1 条 version=18、无异常。
- 残余：只加了进程内 RLock + SQLite 写锁；跨进程多个 RiskLedger 实例靠 BEGIN IMMEDIATE/busy_timeout 串行（已测 3 实例线程并发）；不涉及别的表。

### PREFS-12 · fixed — review-queue 跳过合法非对象 JSON 行

- 位置：`src/main.py:164-166`
- 改法：`row = json.loads(line)` 之后加 `if not isinstance(row, dict): continue`。
- 红：jsonl 里 123/[]/null 导致 `AttributeError: 'int' object has no attribute 'get'`；绿：只显示 1 条合法记录，不崩。

### PREFS-08 · handoff（部分已修）

- 本轮可写部分：`src/events.py:421-424` 给 `EventStore.review_event` 加终态守卫：`row['status']=='resolved' and action != 'resolve'` → `ValueError('事件已处置（resolved），不能再 confirm/reject；请先撤销上次复核')`；resolved 再补 resolve 仍允许。新测试 `test_event_store_review_resolved_is_terminal` 红→绿。
- 未闭环原因：真实 UI 复核走 `src/human_review_loop.py:532-574` 的 `HumanReviewLoop.submit()`，它是直接 `UPDATE events SET status=...`，不调用 `EventStore.review_event`；该文件是别 owner，本轮按 lead 要求不动。因此通过 UI 对已 resolved 事件再 confirm/reject 仍会被写入，旧 `resolution` 仍在 DB/详情页。
- 需 review owner 在 `submit()` 加：若 `before['status']=='resolved'` 且 normalized != 'note'（以及非 resolve 的新动作）→ raise ValueError，提示先撤销；或在非 resolve 动作时把 `after['resolution']=''` 并写 WHERE。补 UI/loop 回归。

## 3. 前序已修（already_fixed 证据）

### FB-10 — already_fixed
- 前序 fix-fb09-backend 已为 feedback_tuning_optin 加了后端契约：src/preferences_r885.py:82-84（DEFAULTS 默认 False）、:88-89（_BOOL_KEYS 校验）、configs/ux_preferences.json:14,26（值 false 与 _notes）；load/update 不再 KeyError，/api/preferences 可设 true/false，feedback_tuning_r891.is_optin 只认显式布尔 true（accuracy_optin 不替代）。本轮复核未重复改。残余：ui/index.html 设置页仍无开关（ui 非本轮可写范围 → UI handoff，fix-fb09 报告已列 UI 卡片待续）。
- 证据测试：tests/test_fix_fb09_backend_r896.py（7 passed in 0.99s；含 preferences 默认键、/api/preferences 写 feedback_tuning_optin、accuracy_optin 不当 consent）；tests/test_prefs_cost_r885.py 通过（本轮 18 文件相关回归内）。

### PREFS-03 — already_fixed
- 前序 fix-prefs-r896 已改为：_alerts 按 alert_id 存、_order 存 alert_id；ingest_frame 只在与 key 相同的“未 resolved”告警里去重；tick/_manual/get_alert/alerts 全按 alert_id 取（src/alert_escalation.py:53-58,131-158,172-174,200-235）。复发后旧 ALERT-0001 仍可读且 status=resolved，alerts==[ALERT-0001, ALERT-0002]、summary=2、tick checked=2。本轮复核未改。
- 证据测试：tests/test_fix_prefs_r896.py::test_alert_recurrence_keeps_old_alert_and_unique_order（本轮通过）；tests/test_alert_escalation.py（含 dedup/summary/audit 等）通过。

### PREFS-06 — already_fixed
- 前序 fix-prefs-r896 已加：同路径 threading.RLock + 临时目录跨进程锁文件（Windows msvcrt / POSIX flock），set/update/reset_defaults 的 load→改→save 全在 with _mutation_lock(target)（src/preferences_r885.py:108-183,430-465）。并发用慢 save 复现的用例现在两字段都保留。本轮复核未改。
- 证据测试：tests/test_fix_prefs_r896.py::test_preferences_concurrent_update_and_set_do_not_lose_fields（本轮通过）；tests/test_prefs_cost_r885.py 通过。

### PREFS-07 — already_fixed
- 前序 fix-prefs-r896 已改：_as_webhook 包 urlparse 的 ValueError 为 PreferenceError；新增 UnknownPreferenceError(PreferenceError, KeyError) 供 get/set/update 未知键抛出（既让 server 现有 except PreferenceError 回 400，也兼容旧 KeyError 断言）。app/server.py 未动，现有 4904-4907 的 except 已能接住。本轮复核未改。
- 证据测试：tests/test_fix_prefs_r896.py::test_invalid_ipv6_webhook_raises_preference_error_and_does_not_write; ::test_unknown_pref_key_raises_preference_error_and_keeps_keyerror_compat（本轮通过）；tests/test_prefs_cost_r885.py 旧 KeyError 断言通过。

## 4. handoff / 未修（都写明理由与 owner；本轮未改其它 owner 文件）

### PREFS-04 — 第一轮 handoff → 第二轮已收口 fixed（见 §8）

### PREFS-10 — 第一轮 handoff → 第二轮已收口 fixed（见 §8）

### PREFS-13 — handoff
- 原因/处置：本轮不能改 src/mainpath_wiring_r884.py（别 owner）。preferences 的两个 helper 被 tests/test_prefs_cost_r885.py 16 处直接使用并导出公共 API，不能为了“去重”删掉；改 mainpath_wiring 去调用它/或删 mainpath 副本才是真修。故 handoff 给 mainpath_wiring owner（顺手统一到 prefs 的纯函数并加契约测试）。本轮未改。
- 测试：未修（handoff）；证据：mainpath_wiring_r884.py:299,434 仍为“对齐”注释 + 自实现；grep apply_human_review_gate|effective_debounce_frames 生产无调用。

### PREFS-14 — handoff
- 原因/处置：本轮不能改 dispatcher/model_roles/model_profiles/ui。单边在 preferences_r885.py 删 model_policy 会破坏 configs/ux_preferences.json 现有键、test_prefs_cost_r885 的 DEFAULTS 断言与 _notes；没有消费者代码也无法在本范围补上。handoff 给 model/调度 owner：让 dispatcher/roles 读 prefs['model_policy'] 并测试生效，或由 ui/config owner 一起下线该字段与注释。本轮未改。
- 测试：未修（handoff）；证据：全仓 grep model_policy 仅 preferences_r885.py（默认/校验）+ tests/test_prefs_cost_r885.py（本轮 18 文件回归通过）。


## 5. 测试命令与结果

```
# 新 P2 回归（未设 PYTHONIOENCODING）
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_p2_prefs_r896.py
  修前: 6 failed in 0.53s
  修后: 6 passed in 0.33s

# 相关 18 文件
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_p2_prefs_r896.py tests\test_events.py tests\test_incidents.py tests\test_alert_escalation.py tests\test_risk_ledger.py tests\test_prefs_cost_r885.py tests\test_fix_prefs_r896.py tests\test_fix_prefs01_r896.py tests\test_mainpath_orchestrator_r788.py tests\test_review_loop_r788.py tests\test_reviewloop_fix_r841.py tests\test_tracking.py tests\test_runtime.py tests\test_wiring_mainpath_r884.py tests\test_debounce_r895.py tests\test_pipeline_fixes_r896.py tests\test_continuous_learning_integration.py tests\test_evolution_gate.py
  326 passed in 26.57s

# FB-10 已修证据
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_fix_fb09_backend_r896.py
  7 passed in 0.99s
```
原始输出：`reports/fusion/qa/p2_tests_audit-prefs.txt`。

## 6. 快照 sha256（第一轮收口时，dirty 工作树；第二轮最新哈希见 §8）

```json
{
  "src/preferences_r885.py": "bd3e638f6f7862a4be3f98030c177464ea519e7e3b5cfad2364a61e7ed991760",
  "src/events.py": "52e1ff1bb78b5485be437c5b19b642115cdb3000cf73a59fe20e305b6146c7bd",
  "src/alert_escalation.py": "3e0f852ef0c5bf5352d4494dc7a425578b24885c7cae1e70be110624bd2f66e2",
  "src/incidents.py": "9970d5f2df0bc3de9ba536714bd4fcdfe2140e892725d9b19b9fec96bb103558",
  "src/risk_ledger.py": "04541f61f92f54c2687081037123c1c3a5c4554b8315dec3d004fed07fe07d34",
  "src/main.py": "da72bd07c7ac84ba8f93a66c6176b6a7c2ef7674b3bf612eaf48d06bbe88da09",
  "tests/test_p2_prefs_r896.py": "98b896725dd368978e0a0d1b9388c0276ad53d90388cbd8958147f1a1d8738a0"
}
```

## 7. 分工边界

- 第一轮未改：mainpath_wiring_r884.py、mainpath_orchestrator_r788.py、human_review_loop.py、runtime.py、app/server.py、ui/index.html、configs（仅前序 FB-09 已改；本轮未动）、其它 owner 文件。
- **第二轮（p2-handoff-alerts-ledger）**：lead 明确“全仓写权限（server/ui/mainpath 都归你，其他 agent 停手；唯一写者）”，仅改与 PREFS-04/PREFS-10 相关：app/server.py、src/alert_escalation.py、src/risk_ledger.py、ui/index.html，新增 src/alert_escalation_runtime.py、src/analysis_observers_r896.py、tests/test_p2_handoff_alerts_ledger_r896.py；未改 mainpath_wiring/orchestrator/human_review_loop/runtime/configs。
- 前序本线交付仍有效：`FIX_PREFS_r896.md`（PREFS-02/03/06/07）、`FIX_PREFS01_r896.md`（PREFS-01）、`code_audit_r896_prefs.md/.json`（14 条原审）。


## 8. 第二轮收口：PREFS-04 + PREFS-10 做成默认主链端到端（p2-handoff-alerts-ledger）

Lead 下派“最后 5 条 P2 handoff — 把 PREFS-04 + PREFS-10 做成真实可用”，并明确本轮给全仓写权限（server/ui/mainpath，唯一写者）。以下均为实际接线，不再是空壳/只读说明。

### 8.1 PREFS-04（fixed）— 默认告警升级/值班确认/持久化

- **真实主链**：`/api/analyze` 成功写回报告并 `event_store.import_report` 之后，读取 `payload['mainpath']['alert']`；若 `alert_triggered` 为真则 `EscalationRuntime.ingest_alert(alert, payload)`，然后 `tick()`。写入 `track_id = 原告警 alert_id`、`wired_into_default_pipeline=True`、`source_alert_id`、`source_report_id`；不再只依赖 replay orchestrator。
- **tick 有人调用**：`GET /api/alerts`、`GET /api/alerts/escalation` 每次读取都先 tick；analyze 完成也 tick；事件复核页打开时每 15s 轮询 `GET /api/alerts/escalation` 推进计时（页面可见时）。ack 后 `tick()` 跳过 acknowledged/resolved → 不再提醒/升级。
- **持久化**：新增 `src/alert_escalation_runtime.py::EscalationRuntime`（`threading.RLock`），状态落 `<alerts_dir>/escalation.json`（`ALERT_STATE_DIR` 或 `<project>/reports/alerts_r884`）：`manager.export_state/restore_state` + `tempfile.mkstemp`→fsync→`os.replace` 原子写；新增 `create_app` 同 project 读回（跨请求、跨重启）。
- **API**：`GET /api/alerts/escalation`（alerts/summary/audit_ok/thresholds/last_tick；读时 tick）；`POST /api/alerts/escalation/<alert_id>/ack` 与 `/resolve`（JSON `{"reviewer":"...","note":"..."}`；无 reviewer 400，未知 id 404，状态不允许 409；resolve 必须先 ack）。原有 `/api/alerts` 返回结构不变（只加 tick + note 文案更新）。
- **UI**：`ui/index.html` 的「事件复核」panel-events 内新增「告警升级 / 值班确认」区（确认人、备注/处置记录；每张卡显示 alert_id/status/risk_type/相机/创建时间/提醒次数/升级时间/确认人/原告警 id；`确认收到（停止提醒）`/`标记已处置` 按钮），`loadAlertEscalation/alertEscalationAction` 调 API；打开事件 tab 加载，15s 轮询（仅页面可见）。
- **阈值**：默认 `first_reminder_s=30`、`reminder_interval_s=30`、`escalate_after_s=120`、`max_reminders=3`；可用 env `SAFETY_ALERT_FIRST_REMINDER_S` / `SAFETY_ALERT_REMINDER_INTERVAL_S` / `SAFETY_ALERT_ESCALATE_AFTER_S` / `SAFETY_ALERT_MAX_REMINDERS` / `SAFETY_ALERT_MAX_SEND_ATTEMPTS` 调（测试用 0.05/0.05/0.12）。
- **通知语义**：原 PREFS-01 摘要通知/风险判定未改；仅新增——`notify_enabled=true` 且 `notify_webhook` 已配时，reminder/escalation 通过现有 `mainpath_wiring._notification_queue()` 发摘要 webhook（不含 URL）；未开启时只在应用内告警组/API/UI 记录（`notifications_sent` 计数来自审计 notification_sent）。`alert_escalation._notify` 原消息字段未改，旧 orchestrator 测试仍过。
- **测试（Flask test_client 端到端）**：`tests/test_p2_handoff_alerts_ledger_r896.py::test_default_path_alert_escalation_ack_stops_and_survives_restart`：第 1 帧 no trigger → escalation 0；第 2 帧同 camera 触发 → count=1 且 source_alert_id 对应、wired=True；轮询 GET 直到 status=escalated/reminders≥1/escalated_at；同 project 再 `create_app` 从 escalation.json 读回同一条；POST ack → status=acknowledged，sleep 0.12s 再 GET → reminders 不增、status 不变；POST resolve → resolved；缺 reviewer→400、未知 alert→404。
  - 结果：**4 passed in 1.04s**（新文件 4 条全过；初跑 3 passed/1 failed 是 fixture finding 没 instance/bbox，修 fixture 后绿）。
- **边界（如实）**：没有独立 daemon/background timer；无任何请求/页面轮询且无新 analyze 时，tick 不会自动推进。事件页 15s 轮询只在打开时；离线/关页会停。若将来要“完全无人值守 SLA”，需加后台定时器（本轮按最小可用没加）。
- **关键位置**：`src/alert_escalation.py`（export_state/restore_state + source fields）、`src/alert_escalation_runtime.py`（new）、`app/server.py`（create_app 内 `_get_escalation_runtime`/`_escalation_runtime`、analyze hook、3 个 alerts 路由）、`ui/index.html`（panel-events 两卡片 + JS）。

### 8.2 PREFS-10（fixed）— analyze producer → IncidentService / RiskLedger → GET/UI

- **producer 只在 analyze 成功报告写入后**：`app/server.py` `/api/analyze` 在 `report_path` 写回、`event_store.import_report(payload,...)` 之后调用 `observe_after_analyze(payload, event_store, app.config['INCIDENT_SERVICE'], app.config['RISK_LEDGER'])`；不放在 sync/GET 路径。响应增加 `payload["p2_observers"]={incidents:{ok,seen_events}, ledger:{ok,observed}}`（失败不影响 `ok=True`）。
- **IncidentService**：`create_app` 建 `IncidentService(project_root/reports/incidents.sqlite3)` 存 `app.config['INCIDENT_SERVICE']`；observer 用 `event_store.list_events(sample_id, limit=1000)` 再按 `report_id == payload['report_id']` 过滤（跳过 risk_type=analysis_failed），逐条 `event_store_observation(ev)` → `incidents.observe()`。实测 analyze 后 `/api/incidents` 出现 `state=open, zone=lab1, risk_type=reagent_management, last_event_id` 记录，health.persistent=True。
- **RiskLedger**：`create_app` 建 `RiskLedger(enabled=True, path=project_root/reports/risk_ledger.sqlite3)` 存 `app.config['RISK_LEDGER']`；observer 对非 simulated/rejected 且有 `instance_id/track_id` 或 bbox 的 finding 生成 evidence（fingerprint、summary、observed_at、bbox），`container_id = f"{report_id}:{instance_id}"`（>128 截 sha1）；新增 `RiskLedger.merge_observation(container_id, visible_image_evidence=..., last_decision=...)`：读 current 保留 `ledger_registered_facts`、按 fingerprint 合并 evidence（去重）、再 `put` 生成新 version（不会像直接 put 那样清掉登记事实）。如无 instance/bbox 或 simulated/rejected 则 skipped。
- **只读 API**：`GET /api/incidents?state=&limit=`（ok/count/incidents/health，非法 state 400，limit≤0 400）、`GET /api/risk-ledger`（ok/enabled/count/entries：container_id/status/version/fingerprint/ledger_registered_facts/visible_image_evidence/last_decision）；GET 不触发 producer，不产生新版本。
- **UI**：panel-events 内新增「事件生命周期与风险台账」区：`loadIncidentLedger()` 并行 GET 两个 API，show incidents（incident_id/state/risk_type/severity/zone/event_count/last_event_id）和 ledger entries（container_id/status/version/证据条数/风险/状态/指纹）；刷新按钮/事件 tab/15s 轮询时更新。
- **失败隔离**：observer 内每一段 try/except，server 又包一层；测试 `test_analyze_survives_broken_incident_observer` 把 `app.config['INCIDENT_SERVICE']=object()` → analyze 仍 200 ok=True，`p2_observers.incidents.ok=False`，ledger 仍写入且 GET 有记录。同样 ledger 抛错不会回滚 analyze。
- **测试**：`...::test_analyze_feeds_incidents_and_ledger_and_get_apis_show_records`（analyze→GET incidents count≥1 & ledger count≥1 & cid=report_id:inst-A & evidence/fingerprint/last_decision；GET 两次 version 不变）；`...::test_risk_ledger_merge_observation_preserves_registered_facts`（put 登记 facts → merge evidence 保留 facts、version+1、同 fp 去重合并）；`...::test_analyze_survives_broken_incident_observer`。新文件 **4 passed in 1.04s**。
- **边界（如实）**：ledger container_id 以 report 为作用域（同一物理容器跨 report 不会自动合并，因为当前无稳定 track/instance 跨报告身份）；可见证据取 finding 的 evidence 文本/bbox，不把图像推断写成 ledger_registered_facts；incidents 仍按 `(zone,risk_type,source)` 聚合，但 analysis_failed 不喂。

### 8.3 第二轮验证与命令

```
# 新 handoff 端到端（未设 PYTHONIOENCODING）
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_p2_handoff_alerts_ledger_r896.py
  4 passed in 1.04s

# targeted 17 文件（含新文件、wiring/debounce/server/UI/events/incidents/ledger/escalation/prefs/review loop）
 205 passed in 26.65s（exit 0）

# 全量后台（未设 PYTHONIOENCODING）
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests
  4255 passed, 2 skipped, 6 warnings in 177.53s (exit 0)
```

- `py_compile`：`src/alert_escalation.py src/alert_escalation_runtime.py src/analysis_observers_r896.py src/risk_ledger.py app/server.py` exit 0。
- UI 内嵌 JS：抽出 `<script>` 后 bundled node `--check` exit 0。
- **未 commit、未重启服务**（用户/lead 重启后生效）。已有运行中的服务需重启才加载新路由/UI。

### 8.4 第二轮最新 sha256

```json
{
  "src/alert_escalation.py": "cf46f991cecb4b1b82c9f6b9ccf1560db824b53ed5440a048ad8cbd1f89f7eac",
  "src/alert_escalation_runtime.py": "f305400de5485db3ba043aa06fc67cf0da2a3845c4c2d2aa3cb5159bf9d6e791",
  "src/analysis_observers_r896.py": "6fe09d5a4f15da6ac1c0cc505f41a2659278d12daca871a6f7aa9a9158d3e183",
  "src/risk_ledger.py": "c3e6f22b12f57a10dffed69c94ef1c66b13def541b2d3a9010eafe83b652c17f",
  "app/server.py": "8afb2bc0cd7aac38208292ceb4381ac42fc48e2cb3250a08ae8f02ce390cebb1",
  "ui/index.html": "c91a9f80e18ca6e97baaec9b22c51ca7696f410d1ea5bf6ff329187a5394878e",
  "tests/test_p2_handoff_alerts_ledger_r896.py": "d70386120e276ceb2e44f342daa5494facd9f0bf41650ed819a8422dfb7077dd"
}
```

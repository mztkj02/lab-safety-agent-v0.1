# r906 只读侦察：所有写操作归属登录用户 + 统一可读审计日志

> 侦察时间：2026-12-24（Asia/Shanghai）。只读源码，未启动/停止任何服务、隧道，未改任何代码；本文件是唯一写入物。
>
> 快照：`D:\XHHinfo\projects\lab-safety-agent-v0.1` 工作树，`app/server.py` 8099 行（含未提交的 r905 接入 4 行）、`src/remote_access_control_r905.py` 24102 B（untracked）。`src/accounts_r906.py` 正在由 r906-accounts 编写（本报告引用的是侦察时 WIP 内容，标“WIP/拟”）；`src/audit_r906.py` 尚未落地（标“拟”）。行号以本快照为准；WIP 模块行号可能漂移，请按函数名复核。

## 0. 先看这 9 条

1. **写路由恰好 47 个**：`app/server.py` 44 个（POST 37 / PATCH 3 / DELETE 4）+ `src/remote_access_control_r905.py` 3 个 POST（enable/disable/rotate）。另有 r904 的 2 个 POST（`/api/auth/login`、`/api/auth/logout`）与 r904 的 4 个 GET **仅在 `SAFETY_REMOTE_ACCESS=1` 时注册**，不计入 47；accounts 新路由（WIP）也不计入 47。
2. **现状没有“用户”概念**：r904 只是单专属密钥门禁（cookie `remote_sid` / `remote_key_fp`，`src/remote_access_r904.py:425-438, 607-612`），不是用户身份。现有操作者字段全是**自由文本 / 客户端自报**，只有 fusion 写路径缺省为 `"local-gui"`；其余多数允许空或要求必填但照抄 body。没有统一审计表。
3. **优先级分组**：P0（改判/删除/账号与安全，14 条）、P1（settings/profiles/inventory/模板/偏好/fusion 调权，20 条）、P2（只读探测/启动分析/产物生成，13 条）。完整清单见 §1。
4. **客户端自报 actor 的具体位置**：13 处直接读取（`server.py` 3273, 3513, 4785, 4803, 4868, 4893, 4968, 5005, 5117, 5153, 5188, 5231, 5350）+ 1 处合成假 actor（2086）+ fusion 缺省 `local-gui`（2440, 2450, 2869）。逐点替换表见 §2。
5. **可靠改法不是改 `request.json`**：在 `app/server.py` 增加一个 `_actor(legacy, default="", required=False)`，由 `accounts_r906.get_authenticated_user()` 的 `display_name` 优先、accounts 未启用时完全走旧值。不要 monkey-patch Flask 的 `_cached_json` / 重写 WSGI body（原因见 §2.2）。
6. **统一审计用 `after_request` 记 status、`teardown_request` 兜底未捕获异常**，`before_request` 只做 ctx 快照；**绝不读 request body / Cookie / Authorization**。target 只从 `request.view_args` 白名单取，query 不整体记录。
7. **不能直接复用 events.sqlite3 存审计**：`EventStore` 每次调用即开即关连接（`src/events.py:160-171`，timeout=10，无 WAL），业务写 + 审计写会加大锁竞争。审计建议独立 `reports/logs/audit_r906.sqlite3`（retention 明确不删 `reports/logs/`），WAL + busy_timeout + 短事务。
8. **一个必须统一的约束**：`reviewer` 的现有校验上限是 **50 字符**（`src/events.py:486`、`src/human_review_loop.py:622`、`server.py:5189, 5232`），而 WIP accounts 的 `display_name` 允许 **64 字符**（`src/accounts_r906.py:197`）。请 accounts 把 display_name 上限收到 50，或由 accounts 提供 actor label 截断 50 的 helper；否则 51–64 字的名字会让复核/晋升/回滚 400。
9. **r904 与 accounts 不可同时开**：r904 在开启时注册 `GET /login`(541)、`POST /api/auth/login`(551)、`POST /api/auth/logout`(626)、`GET /api/auth/status`(640)，并覆盖 `app.config["SECRET_KEY"]`(385) / `SESSION_COOKIE_NAME`(388)。WIP accounts 已做 fail-closed（`src/accounts_r906.py:1047-1052` 检测 `SAFETY_REMOTE_ACCESS` / `app.config["REMOTE_ACCESS_ENABLED"]` 后抛 `AccountsConfigError`）。保持这个互斥，不要两者都装。r905 的 3 个管理 POST 在 accounts 开启后会一并受登录 + CSRF 门禁，这是符合“所有写操作归属登录用户”的，需测试。

---

## 1. 全部写路由（47）逐条清单

计数方法：对 `app/server.py` 做 AST 解析得到 91 个路由（87 个唯一路径/方法组合 + 4 个别名装饰器）；其中写方法 44 个；再加 `install_remote_control` 内 3 个 POST。`/api/events/<event_id>/review` 与 `<action>` 是同一函数的两条路由，下面按两条分别列出，与“47”口径一致。

### 1.1 P0 — 改判 / 删除 / 账号与安全（14）

| # | Method + Path | Handler（行） | 业务动作 / 副作用 | 目前 actor/reviewer 来源 | 已有持久化操作者字段（列 / JSON key） |
|---|---|---|---|---|---|
| P0-1 | POST `/api/events/<event_id>/review` | `api_event_review` 4860–4884 | 人工复核事件（`action` 缺省 confirm；reject / change-types / note / resolve） | `server.py:4868` `data.reviewer or data.approved_by`，可空，无默认 | `events.reviewer`(events.py:188)、`event_reviews.reviewer`(events.py:203)、`human_review_actions.reviewer`(human_review_loop.py:155)，外加 `reports/review_ledger/*.jsonl` 哈希链镜像的 `reviewer` |
| P0-2 | POST `/api/events/<event_id>/<action>` | 同上（别名，action 来自 URL） | 同上；`action` 来自 path，优先于 body.action | 同上 4868 | 同上 |
| P0-3 | POST `/api/events/<event_id>/review/undo` | `api_event_review_undo` 4886–4900 | 撤销最近一次复核（写 undo 记录 + 恢复影子队列 + 证据镜像） | `server.py:4893` `reviewer or approved_by`，作者传入 `review_loop.undo` | `human_review_actions.undone_by` / `undo_review_id`（human_review_loop.py:161-162）、`event_reviews` 的 undo 行 `reviewer`（843-846）、镜像 `reviewer` / `undo_of_reviewer` |
| P0-4 | POST `/api/alerts/escalation/<alert_id>/ack` | `api_alert_escalation_ack` 4780–4796 | 确认升级告警（acknowledge） | `server.py:4785` `data.reviewer or data.by`，空则 400 | `reports/alerts_r884/escalation.json` → `manager.alerts[].acknowledged_by`、`manager.audit[]` 的 `manual_acknowledged.by`（alert_escalation.py:221,226） |
| P0-5 | POST `/api/alerts/escalation/<alert_id>/resolve` | `api_alert_escalation_resolve` 4798–4814 | 处置/关闭升级告警 | `server.py:4803` `reviewer or by`，空则 400 | 同文件 `resolved_by` / `resolution_note`、audit `manual_resolved.by`（alert_escalation.py:225-226）。UI 目前只展示 acknowledged_by（见 §4） |
| P0-6 | POST `/api/yolo/corrections` | `api_yolo_correction_create` 4918–4996 | 提交 YOLO 框选纠错（写台账，pending） | `server.py:4968` `data.reviewer`，**可空** | `memory/yolo_corrections.json` → `CorrectionRecord.reviewer`（continuous_learning.py:57；record 时写）、`status=pending`、`timestamp` |
| P0-7 | POST `/api/yolo/corrections/<correction_id>/<action>` | `api_yolo_correction_review` 4998–5018 | approve / reject 一条纠错（会影响学习/硬映射） | `server.py:5005` `data.reviewer`，空则 400 | 同文件 `reviewer`、`reviewed_at`、`status`（continuous_learning.py:237-247） |
| P0-8 | POST `/api/feedback` | `api_feedback` 5063–5174 | 提交人工纠错反馈：写 case + 新策略草案 + 数据集 + 复核账本镜像 | `server.py:5117`（record_feedback）与 `5153`（mirror_feedback）都取 `data.reviewer`，默认空 | `memory/cases.json`（list）`[].reviewer`（self_evolution.py:306）；`reports/review_ledger/*.jsonl` 的 feedback mirror `reviewer`（human_review_loop.py:568）；`dataset/experience.json`、`dataset/corrections.jsonl` 等的 `reviewer`（experience_dataset.py:139,702）；策略草案 `versions/strategy_<v>.json` 的 `change_log`（feedback_id/review_id 关联，非 operator） |
| P0-9 | POST `/api/promote` | `api_promote` 5176–5218 | 通过开发集闸门后把某策略版本设为当前生效 | `server.py:5188` `data.reviewer`，必填、≤50；类型检查 5186 | `versions/strategy_<v>.json` 与 `strategy_current.json` 的 `change_log` 中对应条目 `approved_by`（self_evolution.py:1230）；`_version_meta` 读 `approved_by`（server.py:5402） |
| P0-10 | POST `/api/rollback` | `api_rollback` 5220–5274 | 回滚到历史生效版本，或撤回冻结的反馈草案（连带 cases / 账本） | `server.py:5231` `data.reviewer`，必填、≤50；类型检查 5229；传 `approved_by=reviewer`(5257)，草案撤回另传 `reviewer`(5266) | `change_log[].approved_by`、草案 `withdrawn_by` 与 `memory/cases.json[].withdrawn_by`（self_evolution.py:614-631）；镜像 `review_ledger` 中 withdraw 记录的 `reviewer`（human_review_loop.py:601） |
| P0-11 | POST `/api/retention/run` | `api_retention_run` 7822–7862 | 按绑定 preview 真正删除过期会话/上传文件（不可逆） | **无**（`confirm` + `preview_token`，600 秒 TTL 的进程内 token，未绑定用户） | `reports/logs/retention_r896.jsonl` 有 ts/trigger/apply/ok/days/counts 但**无 actor**；`reports/logs/retention_r896_state.json` 的 `last_run`（scripts/retention_cleanup_r896.py:35-36,492-502）。任务只写 `trigger="manual"` |
| P0-12 | POST `/api/remote-access/enable` | r905 `remote_access_control_enable` 439–441 → `_post_action` 422–437 | 启动远程访问 server + Tunnelmole 隧道；首次可能生成并写入 key/session_secret | **无**；仅 localhost Host + 同源 Origin（r905:386-406） | 无操作者日志；`configs/remote_access_r904.json`（仅首次 enable 时若文件不存在，r905:274-276）；进程日志 `reports/logs/remote_access_r905_*.log` |
| P0-13 | POST `/api/remote-access/disable` | r905 443–445 | 停止隧道与远程 server | 无（同上 localhost + Origin） | 无 |
| P0-14 | POST `/api/remote-access/rotate` | r905 447–449 | 轮换远程访问 key / session_secret（旧会话与旧 key 失效），写配置并重启 server | 无（同上） | `configs/remote_access_r904.json`（r905:301-321），无 actor 记录；**响应里含一次性的新 key，绝对不能写审计** |

### 1.2 P1 — settings / profiles / inventory / 模板 / 偏好 / fusion（20）

| # | Method + Path | Handler（行） | 业务动作 / 副作用 | 目前 actor/reviewer 来源 | 已有持久化操作者字段 |
|---|---|---|---|---|---|
| P1-1 | POST `/api/settings` | `api_settings_save` 2018–2095 | 保存模型设置到 `configs/llm_config.json`（Key 用 secret_store 加密）；并同步“我的模型”到 fusion | **合成假 actor**：`server.py:2086` `actor=str(provider or "模型设置")+" / 模型设置保存"`，不读 body 也不读登录身份 | `llm_config.json` 本身**无 actor**；fusion 审计 `configs/fusion_sources_audit.jsonl.actor` 与 `configs/backups/last_edit.json.actor`（经 2853-2873） |
| P1-2 | POST `/api/settings/clear_api_key` | `_clear_saved_llm_api_key` 2097–2127，路由 2129–2131 | 清空 `llm_config.json.api_key`（不清 env、不碰档案 key） | 无 | 无 actor 字段（只把 key 写空） |
| P1-3 | DELETE `/api/settings/api_key` | 同上，路由 2133–2135 | 同上 | 无 | 同上 |
| P1-4 | POST `/api/prompt_templates` | `api_prompt_templates_save` 2274–2305 | 新建/更新用户提示词模板 | 无 | `configs/prompt_templates.json` → `user_templates[]`（id/name/task/provider/model/notes/text/created_at/updated_at），**无 actor** |
| P1-5 | DELETE `/api/prompt_templates/<template_id>` | 2307–2316 | 删除用户模板（内置只读） | 无 | 删除条目，无 actor |
| P1-6 | POST `/api/prompt_templates/<template_id>/copy` | 2318–2349 | 复制内置模板为用户模板 | body.name 只作模板名 | 新条目 created_at/updated_at，无 actor |
| P1-7 | PATCH `/api/fusion_sources` | `api_fusion_sources_update` 3465–3473 → `_fusion_apply_edit` 3256 | 修改融合来源 enabled / weight | `_fusion_apply_edit` 3273：`data.reviewer or data.actor or "local-gui"`，截 80 | `configs/fusion_sources.json` 或 `configs/model_registry.json`（无 actor）；`configs/fusion_sources_audit.jsonl.actor`；`configs/backups/last_edit.json.actor`（3390-3396, 3450-3456） |
| P1-8 | POST `/api/fusion_sources/update` | 同函数，路由 3466–3473 | 同 P1-7 | 同上 3273 | 同上 |
| P1-9 | POST `/api/fusion_sources/toggle` | `api_fusion_sources_toggle` 3475–3494 | 启用/停用来源；未给 enabled 时先读后取反，再走 `_fusion_apply_edit` | 同上 3273（在 3482 / 3493 调用） | 同上 |
| P1-10 | POST `/api/fusion_sources/weight` | 3496–3505 | 调整来源权重（0–10） | 同上 3273 | 同上 |
| P1-11 | POST `/api/fusion_sources/rollback` | 3507–3588 | 恢复上一次在线改动之前的备份（可反复回滚） | `server.py:3513` `reviewer or actor or "local-gui"`，截 80 | `fusion_sources_audit.jsonl.actor`（3546-3551）、`last_edit.json.actor`（3553-3557） |
| P1-12 | POST `/api/inventory` | `api_inventory_add` 5305–5363 | 新增/更新试剂登记表条目 | `server.py:5350` `data.by` → `annotated_by=`（可空） | `memory/lab_inventory.json` → `items[].annotated_by`、`annotated_at`、`times_updated`（lab_memory.py:390） |
| P1-13 | DELETE `/api/inventory/<path:name>` | `api_inventory_remove` 5365–5372 | 删除登记条目（`name` 是路径参数） | **无** | 删除条目，无 actor |
| P1-14 | POST `/api/profiles` | `api_profiles_add` 6138–6157 | 新建模型档案（可含 api_key，加密存储） | 无 | `configs/llm_profiles.json` → `profiles[]`（id/name/provider/base_url/model/api_key/tasks/enabled/created_at/updated_at），**无 actor** |
| P1-15 | PATCH `/api/profiles/<profile_id>` | 6159–6184 | 修改档案字段 / 更新或清空 Key | 无 | 同上，`updated_at`（model_profiles_r888.py:1258）；无 actor |
| P1-16 | PATCH `/api/profiles/<profile_id>/tasks` | 6186–6205 | 设置 recognition/risk/orchestrator 任务归属 | 无 | 同上 `tasks`、`updated_at`（1301）；无 actor |
| P1-17 | DELETE `/api/profiles/<profile_id>` | 6207–6217 | 删除档案（并清理 active 引用） | 无 | 条目删除，无 actor |
| P1-18 | POST `/api/profiles/<profile_id>/activate` | 6240–6251 | 设为默认档案 | 无 | `llm_profiles.json` → `active_default`；无 actor |
| P1-19 | POST `/api/preferences` | `api_preferences_save` 6265–6294 | 保存偏好（review gate、成本上限、retention_auto/days、webhook 等）；可能清旧准确率估算并唤醒保留期调度 | 无 | `configs/ux_preferences.json` → 字段 + 顶层 `updated_at`，**无 actor** |
| P1-20 | POST `/api/preferences/reset` | `api_preferences_reset` 6296–6315 | 重置偏好为默认，清旧估算 | 无 | 同上 `updated_at`；无 actor |

### 1.3 P2 — 只读探测 / 启动分析 / 产物生成（13）

| # | Method + Path | Handler（行） | 业务动作 / 副作用 | actor 来源 | 持久化 |
|---|---|---|---|---|---|
| P2-1 | POST `/api/twin` | `api_twin` 1876–1923 | 由报告生成示意性 2D 风险推演动画 | 无 | `reports/twin/<report_key>/twin.gif`、`contact_sheet.png`；无 actor |
| P2-2 | POST `/api/settings/test` | 2137–2245 | 用提交/当前设置测试模型连通性（会发 Key） | 无 | 不落盘；响应可能回显错误文本，**审计不得记录 body** |
| P2-3 | POST `/api/analyze` | 4166–4547 | **multipart/form-data**：上传图片/视频，跑分析流水线，写报告、同步 events、证据账本 | 无 reviewer；参数全在 `request.files` / `request.form` | `reports/sessions/...`、`reports/events.sqlite3`、review ledger 等；无操作者字段 |
| P2-4 | POST `/api/profiles/<profile_id>/test` | 6219–6238 | 探活档案端点（网络请求，可能读解密后的 Key） | 无 | 不落盘；注意探活失败仍是 HTTP 200 + `{ok:false}`；无 actor |
| P2-5 | POST `/api/feedback-tuning/draft` | 6439–6496 | 用 orchestrator 模型生成“反馈调优草案”，`write=False` | 无 | 不落盘（会调模型）；无 actor |
| P2-6 | POST `/api/benchmark/run` | 6661–6880 | 启动 benchmark 评测线程（真实调用模型，消耗费用；须 confirm=true） | 无 | `reports/benchmark_r892/<job_id>_<dataset>.json`、`reports/benchmark_r892/history_r893.jsonl`（6811-6854）；job 仅内存；无 actor |
| P2-7 | POST `/api/video/analyze` | 6924–7054 | **multipart/form-data** 上传视频，创建抽帧分析任务 | 无 | `runs/video_r892/<job_id>/input.*`、`result.json`（6944-6947, 7010-7011）；无 actor |
| P2-8 | POST `/api/video/jobs/<job_id>/stop` | 7077–7094 | 请求停止视频任务（内存 flag） | 无 | 内存 job `stop_requested`；无 actor |
| P2-9 | POST `/api/stream/probe` | 7165–7189 | 探测 RTSP/视频流；body 可含 `user`/`password`（7146，敏感） | 无 | 不落盘；**body 永不可入审计** |
| P2-10 | POST `/api/stream/snapshot` | 7191–7246 | 拉一帧保存快照 | 无 | `tmp/stream_r892/snapshots/snap_*.jpg`（7204-7236）；无 actor |
| P2-11 | POST `/api/stream/start` | 7257–7396 | 启动流抽帧分析任务（后台线程；可能产生 session/report） | 无 | 内存 job；后续分析产物；无 actor |
| P2-12 | POST `/api/stream/jobs/<job_id>/stop` | 7420–7434 | 停止流任务（内存 flag） | 无 | 内存 job；无 actor |
| P2-13 | POST `/api/retention/preview` | 7814–7820 | 只读预览保留期清理计划（不删除） | 无 | 虽不删文件，但 `retention_cleanup.run(apply=False)` 会写 `reports/logs/retention_r896_state.json.last_preview` 与 `retention_r896.jsonl` 一条 preview 审计（script:489-502）；无 actor |

### 1.4 不属于 47、但会被账号/审计设计碰到的路由

| Method + Path | 所在 | 条件 | 说明 |
|---|---|---|---|
| POST `/api/auth/login`（551）、POST `/api/auth/logout`（626） | `src/remote_access_r904.py` | 仅 `SAFETY_REMOTE_ACCESS=1` | 单密钥门禁，写 `reports/logs/remote_access_r904.log`（`action/event` 字段：login_success/login_failed/logout，含 ip/ua，无用户）；**r906 accounts 开启时 r904 必须关闭**（WIP accounts 已 fail-closed） |
| GET `/api/auth/status`（640）、GET `/login`（541） | r904 / accounts WIP | 各自 flag | r906 accounts 的 `/login`、`/api/auth/status` 为同路径新实现；WIP accounts 自身也注册 login/logout/status（`src/accounts_r906.py` 文档 16-24 行） |
| POST `/api/accounts`、PATCH `/api/accounts/<id>`、POST `/api/accounts/<id>/reset_password`、POST `/api/auth/login`、POST `/api/auth/logout`、POST `/api/auth/change_password` | accounts WIP | 仅 `SAFETY_ACCOUNTS_R906=1` | 由 accounts 模块自己的 sink 记审计（事件名 login_success / login_failed / logout / account_created / account_updated / account_password_reset / account_password_changed）；不属于 47 基线 |

---

## 2. 客户端自报 reviewer/actor/approved_by/operator：精确位置与最小改法

### 2.1 所有读取点（全部在 `app/server.py`）

| 行 | 位置 | 表达式（现状） | 必填/默认 | 最终去向 |
|---|---|---|---|---|
| 3273 | `_fusion_apply_edit` | `actor = str(data.get("reviewer") or data.get("actor") or "local-gui").strip() or "local-gui"`，切 80 | 可选，默认 `local-gui` | `_fusion_audit(actor=)`、`_fusion_record_last_edit`（3392/3452）、3325 再传给 `_sync_settings_user_model` |
| 3513 | `api_fusion_sources_rollback` | 同式 | 可选，默认 `local-gui` | `_fusion_audit`(3550)、`_fusion_record_last_edit`(3555) |
| 4785 | `api_alert_escalation_ack` | `reviewer = str(data.get("reviewer") or data.get("by") or "").strip()` | 必填（空→400） | `runtime.acknowledge(alert_id, reviewer, note)`→acknowledged_by / audit |
| 4803 | `api_alert_escalation_resolve` | 同 `reviewer or by` | 必填 | `runtime.resolve(...)`→resolved_by / audit |
| 4868 | `api_event_review` | `reviewer = data.get("reviewer") or data.get("approved_by") or ""` | 库层 `_review_text(required=True)` 校验（≤50） | `review_loop.submit / resolve` → events.reviewer / event_reviews / human_review_actions / ledger |
| 4893 | `api_event_review_undo` | 作为参数 `data.get("reviewer") or data.get("approved_by") or ""` | 库层 required | `review_loop.undo` → undone_by / undo row / ledger |
| 4968 | `api_yolo_correction_create` | `reviewer = str(data.get("reviewer") or "").strip()` | 可选（仅 ≤50 校验） | `CorrectionStore.record(reviewer=...)` |
| 5005 | `api_yolo_correction_review` | `reviewer = str(data.get("reviewer") or "").strip()` | 必填 | `store.approve/reject` → reviewer/reviewed_at |
| 5117 | `api_feedback` → `record_feedback` | `reviewer=data.get("reviewer", "")` | 可选（空串落盘） | `memory/cases.json[].reviewer` |
| 5153 | `api_feedback` → `mirror_feedback` | `reviewer=str(data.get("reviewer") or "")` | 可选 | `reports/review_ledger` mirror.reviewer（并影响 dataset） |
| 5188 | `api_promote` | `reviewer = (data.get("reviewer") or "").strip()` | 必填、≤50；5186 类型检查 | `promote_strategy(approved_by=reviewer)` → change_log.approved_by |
| 5231 | `api_rollback` | 同 promote | 必填、≤50；5229 类型检查 | `rollback_strategy(approved_by=reviewer)`、`record_draft_withdrawal(version, reviewer)` |
| 5350 | `api_inventory_add` | `annotated_by=str(data.get("by") or "")` | 可选 | `memory/lab_inventory.json` items[].annotated_by |
| 2086 | `api_settings_save` → `_sync_settings_user_model` | `actor=str(settings.get("provider") or "模型设置") + " / 模型设置保存"` | **不是用户输入，但也不是登录用户，是合成字符串** | `fusion_sources_audit.jsonl.actor`、`last_edit.json.actor` |
| 2440 / 2450 | `_fusion_audit` 参数缺省 / 兜底 | `actor: str = "local-gui"`；`(actor or "local-gui")[:80]` | 缺省/空回退 | 同上 |
| 2869 | `_sync_settings_user_model` → `_fusion_record_last_edit` | `(actor or "local-gui")[:80]` | 缺省回退 | `last_edit.json.actor` |

补充：
- 没有发现客户端传 `operator` / `approved_by` / `actor` 的其他写入口；`data.get("user")` 在 7146 是 **RTSP 用户名**（属于流地址，绝不入审计）；5653 的 `user` 是模型 prompt 内容，与身份无关。
- `/api/analyze`、`/api/video/analyze` **没有 reviewer 字段**；`/api/retention/*`、`/api/twin`、流/评测/模板/档案/偏好也都不收 actor。
- internal 自动路径（`self_evolution.py` 的 `auto_dev_loop`、`proposal` 等）不是 HTTP 自报，**不要**被“登录用户覆盖”误伤。覆盖只发生在 server.py 这些 HTTP 读取点。

### 2.2 推荐改法：逐读取点走一个 helper（不改 request JSON）

在 `app/server.py`（或放到 `accounts_r906`，推荐后者导出一个语义清楚的函数）加：

```python
# 语义：accounts 开启 → 只认会话；accounts 关闭 → 保持旧行为（body 值 / 缺省）
def _actor(legacy: Any = "", *, default: str = "", required: bool = False) -> str:
    if accounts_r906.is_enabled():
        user = accounts_r906.get_authenticated_user()   # 读 flask.g.user
        if not user:                                     # 门禁本应已拦；这里 fail-closed
            raise ValueError("需要登录后操作")
        return str(user.get("display_name") or user.get("username") or "")[:50]
    val = str(legacy or "").strip()
    if not val:
        val = default
    if required and not val:
        raise ValueError("请填写确认人")
    return val
```

> 若 accounts 在 `display_name` 校验处限制 ≤50（推荐），helper 里的 `[:50]` 可去掉；保留切片只是防线。`required` 报错文案要保留原接口的 400 文案以免旧前端/测试变红。

逐点替换（只改读取表达式，不动业务与锁）：

| 行 | 建议替换 |
|---|---|
| 3273 | `actor = _actor(data.get("reviewer") or data.get("actor"), default="local-gui")` |
| 3513 | 同 3273 |
| 4785 | `reviewer = _actor(data.get("reviewer") or data.get("by"), required=True)` |
| 4803 | 同 4785 |
| 4868 | `reviewer = _actor(data.get("reviewer") or data.get("approved_by"))`（库层仍做 required/≤50） |
| 4893 | `legacy_reviewer = data.get("reviewer") or data.get("approved_by") or ""`，调用 `review_loop.undo(event_id, _actor(legacy_reviewer), ...)` |
| 4968 | `reviewer = _actor(data.get("reviewer"))` |
| 5005 | `reviewer = _actor(data.get("reviewer"), required=True)` |
| 5117 | `reviewer = _actor(data.get("reviewer"))` 后在 `record_feedback(..., reviewer=reviewer)` 与 `mirror_feedback(..., reviewer=reviewer)` 共用同一变量（现在两处各读一次；共用一个变量也避免途中被改） |
| 5153 | 用上一行 `reviewer` 变量 |
| 5188 | `reviewer = _actor(data.get("reviewer"), required=True)`；accounts 开启时可跳过 5186 的“必须字符串”类型检查（客户端 reviewer 已被忽略；客户端传非字符串不应再导致 400），或保留也可但体验差 |
| 5231 | 同 5188（5229 类型检查同理） |
| 5350 | `annotated_by=_actor(data.get("by"))` |
| 2086 | `actor=_actor("", default=str(settings.get("provider") or "模型设置") + " / 模型设置保存")`（accounts 开启后就是登录用户 display_name） |
| 2440/2450/2869 | 不必改缺省也能工作（HTTP 调用者都显式传 actor）；若要让审计更干净，可把缺省改为 `"system"`，但会改变旧测试期望，**建议不动** |

**为什么不在 Flask 入口统一改 `request`：**
1. Flask/Werkzeug 的 `request.get_json()` 把解析结果缓存在 `request._cached_json` 上，不是公开可变 API；直接改它依赖 Werkzeug 内部实现、版本间可能变化，且 handler 里普遍用 `request.get_json(silent=True)`（有些在 `if not isinstance(data, dict)` 之后才读，路径不同）。
2. `/api/analyze`（4166-4225）与 `/api/video/analyze`（6924-6941）是 **multipart/form-data**（`request.files` + `request.form`），`request.get_json(silent=True)` 返回 `None`；这类请求没有 reviewer 字段，强行注入 JSON 会破坏上传解析/浪费内存。
3. `/api/fusion_sources/toggle` 在未给 `enabled` 时会读 body 后**再构造 `{**data, "enabled": not current}`** 调 `_fusion_apply_edit`（3484-3493）；`/api/prompt_templates/<id>/copy` 对无 JSON 体的跨站 simple request 有专门拦截（2321-2329）。入口改写 body 可能绕过这些形状检查或让 `data is None` 分支失效。
4. 直接在 WSGI 层重放 body/`CONTENT_LENGTH` 风险高（multipart 流、编码、`request.files` 已消费流）。
5. 一个“读点 helper”只有 13 行改动，每个字段出现在哪、落哪张表都明确，可被 grep/测试逐个断言；比在 before_request 里拼一个假的 merged JSON 更可审计。
6. 仍可在 before_request 做**只读**的安全网：accounts 已由 `g.user` 提供；若担心有遗漏的写路由，可在 after_request 里检查「本次写操作 action 未记录到 actor 且 accounts 开启 → 记一条 `audit_missing_actor` 警告」或在测试里用路由遍历逼出遗漏（见 §6 测试建议）。

**不能直接覆盖的边界情况：**
- `get_json(silent=True)` 对非 JSON、空 body、错误 Content-Type 返回 `None`；写路由如 copy/toggle 等把 `None` 当 `{}` 或拒绝。入口 helper 绝不能在非 JSON 请求上调用 `request.get_json()`。
- `/api/settings` 的 `api_key`、`/api/profiles/*` 的 `api_key`、流 body 的 `user/password`、`preview_token`、`X-CSRF-Token` 都是敏感值：**审计提取 target 时不得回显任何 body/header**。
- 当 accounts 开启但某个 handler 在自己文件里再读 `data.get("reviewer")`（目前没有），只改 server.py 的读点会漏；因此建议对 `app/server.py` 做一次 `reviewer|approved_by|actor` 的 grep 断言，并在 §6 测试里加“带伪造 reviewer 的请求落盘值必须等于登录 display_name”。

### 2.3 历史数据与内部产物

- 历史 `reviewer` 里的 `auto_dev_loop`、`local-gui`、`gui`、空串、真实姓名保持原样；**不做自动迁移/回填**。新审计表上线后从空开始，旧记录仍在原表里可读。
- `reviewer` 列是 TEXT 快照：用户改名后旧记录显示旧名，审计行同时保存 `actor_user_id` / `actor_username` / `actor_display`（见 §3），可按 id 关联。
- 如果以后要“按账号查复核记录”，用统一审计表的 `actor_user_id` 关联原 `event_id`；不要在 `events` / `event_reviews` 加外键（会牵动导出、旧测试、账本哈希）。审计表记录 `action` + `target_type=event` + `target_id`，原表继续存显示名文本。

---

## 3. 统一审计 hook 设计

### 3.1 三个 hook 的分工（结论：after_request 主记录，teardown_request 兜底，before_request 只做快照）

| Hook | 用途 | 为什么 |
|---|---|---|
| `before_request` | 仅建立轻量 ctx：`method`、`endpoint`（`request.endpoint`）、`path`（模板路径）、白名单后的 `view_args`、开始时间、`g.user` 快照；不做 DB 写 | `after_request` 能拿 response 与 status；`before_request` 提前返回（401/403）时 `after_request` 仍会执行，但若 audit 的 before 没跑到，after 需能自愈建立最小 ctx（见下） |
| `after_request` | **主路径**：`status = resp.status_code`，写一条 `http_status` / `status`（<400 success，否则 failure） | 能看到最终状态码；必须在函数内 return resp；日志写失败必须 try/except，不能改变业务响应。注意若 response 是流式/异常，after 可能不跑 |
| `teardown_request` | 若 after_request 没记录（未捕获异常，`exc is not None`），补记 `status=failure`, `http_status=500`, `error_code=type(exc).__name__`；不要在这里拿 response（拿不到） | Flask 在请求上下文拆卸时总会调；已有 `_retention_release_active`（7659）不受影响（多个 teardown 可共存） |

补充：
- 仅记录 `POST/PUT/PATCH/DELETE`（当前无 PUT）。GET/HEAD/OPTIONS 不记（“所有写操作”）。建议也限制 `request.path.startswith("/api/")` 或显式包含 r905 路径；目前写路由全在 `/api/` 下。
- 用 `g` 上的一处 `_audit_ctx`；`after_request` 标 `done=True` 防止 teardown 重复；`teardown_request` 异常时 `getattr(g, ...)` 防御，无 ctx 直接返回。
- **注册顺序（关键）**：WIP `accounts_r906.get_authenticated_user()` 只读 `flask.g.user`（`src/accounts_r906.py:1477-1486`），而 `g.user` 是 accounts 自己的 `before_request` 里才赋值（1130-1149）。因此：
  1. 先 `accounts_r906.install_accounts_access(app, project_root)`（其 before_request 在所有请求最前面把 `g.user` 设好；也不会覆盖别人）；
  2. 再 `audit_r906.install_audit(app, project_root)`（这时 audit 的 before_request 一定能看到 `g.user`；对 accounts 门禁提前 401 的写请求，audit 的 before 不会运行，但 **after_request 仍会运行**，用 `g.user`（None 或已解析）＋ `request.endpoint/view_args` 现场补一个最小 ctx 记录失败即可）；
  3. 最后保持 `remote_access_r904.install_remote_access(app, project_root)`（1862）。r904 与 accounts 互斥（见 §5）。
- 如果放在 `audit.install` 里注册的 after_request 在 accounts 的 after_request 之前/之后：Flask 的 after_request 按注册**逆序**执行，顺序不影响记录，只要日志函数不依赖 headers 被谁改即可。r904 自己也有 after_request（519-531）只加安全头。
- 若 accounts 关闭、只开 audit（可选的 `SAFETY_AUDIT_R906=1`）：`g.user` 不存在，actor=None，`auth_mode="legacy"`，`_actor` fallback 走旧 body —— 旧行为不变但能落审计；此时 `/api/auth/*` 只可能是 r904 开启时，也可被通用 hook 记录（见下“去重”）。

### 3.2 status / 异常 / 成功的口径

- 默认 `success = (http_status < 400)`。注意有些接口 **HTTP 200 但 `{ok:false}`**（`api_profiles_test` 注释 6237-6238：探活失败 = 200 + ok:false；`/api/settings/test` 可能类似）。通用 hook 不应解析 JSON；要精准就在这些 handler 末尾设 `g.audit_override_status = "failure"` 或自定义 outcome。
- 401/403/400/404/409/500 → `status="failure"`；审计要记失败吗？建议记（尤其是 401/403 的写尝试），便于安全审计；但 `status` 需与 `http_status` 区分：`status` 是业务结果，`http_status` 是协议码。通用 hook 先按 HTTP 判定。
- `teardown_request(exc)` 的 `exc` 可能是 None（正常）或异常类/实例；`_audit_ctx["done"]` 已 True 则跳过。异常响应由 Flask error handler 生成并经过 after_request 时已记录，teardown 不重复。
- 建议把业务异常（`ValueError`→400）留给 after_request 的状态码，不要把 `error_code` 强行从异常文本提取（可能含敏感信息）；只记异常**类名**。

### 3.3 target / query / body 的提取规则（防泄露）

**只存这些：**
- `request.endpoint`（如 `api_event_review`、`api_fusion_sources_update`、`remote_access_control_enable`）
- `request.method`
- 路由模板（`request.url_rule.rule`）与 `request.blueprint`/无
- `request.view_args` 的**白名单键**：`event_id`, `alert_id`, `correction_id`, `profile_id`, `template_id`, `job_id`, `name`, `review_id`（若存在）。`<path:name>` 在 inventory 删除里是试剂名，可能含用户自定义中文/符号；可保留但限长（如 ≤120 字符并去掉控制字符）；inventory 的 `name` 与 fusion 的 `name` 用 endpoint 映射到不同 `target_type`（`inventory_item` / `fusion_source`）。
- 查询参数：**不整体记录**。这些写路由没有必须记录的 query（`request.args` 在写路由里基本不用；若以后用，用白名单键）。
- 可选非文本字段（只由 handler 显式设 `g.audit_details` / `g.audit_summary`）：`version`、`action`、`dataset`、`profile_id`、`sample_id`、`correction_id`、`feedback_id`、`deleted.counts` 等。**不要从 response JSON 自动抠**（响应可能带 `api_key` 预览或错误详情）。
- IP：`request.remote_addr`（可配合 r904 的 `_client_ip` 逻辑，但记录 IP 本身是审计需要；r904 的实现 `195-206` 可参考）。User-Agent 可不记或截断；建议不记（非必要）。
- `request_id`：每个请求生成 uuid hex 前 16；便于同一请求的 accounts sink 事件与业务日志关联。若 accounts sink 在 handler 内触发，可以通过 `g._audit_request_id` 共享。

**绝不记录：** `request.get_data()/get_json()` 解析的 body 原文、`request.form`、`request.files`、任何 header、Cookie、`Authorization`、`X-CSRF-Token`、`Set-Cookie`、session id、password/password_hash、`api_key`、`key`、`preview_token/preview_id`、RTSP URL/user/password（7146 / `_r892_stream_url` body 7130-7151）、模型输出/错误 message 原文。审计 `details_json` 若要扩展，采用**字段白名单**（而不是黑名单删 `api_key|password|token`；现有 `_R896_TUNING_SECRET_KEY_RE` 6320 是黑名单式，只适合展示清理，不适合做审计唯一防线）。

**target_type 映射（endpoint → type/id）：**
- `api_event_review` → `event` / view_args.event_id；`api_event_review_undo` → `event` / event_id
- `api_alert_escalation_ack|resolve` → `alert` / alert_id
- `api_yolo_correction_create` → `correction` / 新建 id（handler 内 `g.audit_target_id = record.correction_id`）；`api_yolo_correction_review` → `correction` / correction_id
- `api_feedback` → `feedback` / `feedback_id`（handler 拿到 `feedback_id` 后设 `g.audit_target_id`）
- `api_promote|api_rollback` → `strategy_version` / body.version（handler 内设，因为不是 URL 参数）
- `api_inventory_add|remove` → `inventory_item` / name；`api_inventory_remove` 的 name 是 URL path
- `api_profiles_*` → `profile` / profile_id（POST 新建的 id 由 handler 设）
- `api_prompt_templates_*` → `template` / template_id（POST 新建 id 由 handler 设）
- `api_fusion_sources_*` → `fusion_source` / name
- `api_settings_clear_api_key|delete api_key` → `credential` / `llm_config.api_key`
- `api_retention_run|preview` → `retention_plan` / `preview_id`（注意 **不要存 token 本身**；存 plan 的 `days` 或计数即可；token 是能力凭证）
- `api_video_jobs` → `video_job` / job_id；`api_stream_jobs` → `stream_job` / job_id；`api_benchmark_jobs` → `benchmark_job` / job_id；`api_stream_snapshot` → `stream_snapshot`（无 id）；`api_twin` → `report` / sample_id（handler 设）
- r905 `remote_access_control_*` → `remote_access` / `"runtime"`；**不存新 key 或 link**（link 的 URL 也属敏感）
- accounts 事件 → 由 sink 的 actor/target 提供；target 可能是 user id/public user dict（不存 password hash）

### 3.4 建议的 action 名与“人话”短消息（手写核心）

规则：`action` 用小写点分稳定标识；`summary` 默认 `"{display_name} {中文动作}"`（actor 前缀由记录器统一加，handler 只写动作），不要回显敏感值；`details` 只放必要 id/前后状态。通用兜底：`"{actor} {method} {rule}"` 对 P2 已够。**需要手写的核心路由**如下（其余可先用通用兜底 + 后续补）：

| 路由 | action | 短消息模板（不含 actor 前缀） |
|---|---|---|
| POST `/api/events/<event_id>/review`、`/<action>` | `event.confirm` / `event.reject` / `event.change_types` / `event.note` / `event.resolve`（按实际 action 映射；未知走 `event.review`） | “确认事件 {event_id}” / “驳回事件 {event_id}” / “把事件 {event_id} 改判为 {correct_risk_type}” / “给事件 {event_id} 加备注” / “处置事件 {event_id}” |
| POST `/api/events/<event_id>/review/undo` | `event.undo_review` | “撤销事件 {event_id} 的最近一次复核” |
| POST alerts ack / resolve | `alert.acknowledge` / `alert.resolve` | “确认告警 {alert_id}” / “处置告警 {alert_id}” |
| POST `/api/yolo/corrections` | `correction.create` | “提交框选纠错（{sample_id}：{original}→{corrected}）” |
| POST `/api/yolo/corrections/<id>/<action>` | `correction.approve` / `correction.reject` | “通过纠错 {correction_id}” / “驳回纠错 {correction_id}” |
| POST `/api/feedback` | `feedback.submit` | “提交纠错反馈（样本 {sample_id}，{original}→{correct_risk_type}）” |
| POST `/api/promote` | `strategy.promote` | “把策略 {version} 设为当前生效” |
| POST `/api/rollback` | `strategy.rollback`；若是撤回草案 `strategy.withdraw_draft` | “回滚到策略 {version}” / “撤回策略草案 {version}” |
| POST `/api/retention/run` | `retention.run` | “执行保留期清理（删除 {deleted.sessions} 个会话、{deleted.uploads} 个上传）” （计数从 handler 结果取，不记路径清单） |
| POST `/api/remote-access/enable` | `remote_access.enable` | “打开远程访问” |
| POST `/api/remote-access/disable` | `remote_access.disable` | “关闭远程访问” |
| POST `/api/remote-access/rotate` | `remote_access.rotate` | “轮换远程访问密钥” |
| POST `/api/settings` | `settings.save` | “保存模型设置（{provider} / {model}）” |
| POST `/api/settings/clear_api_key`、DELETE `/api/settings/api_key` | `settings.clear_api_key` | “清除已保存的模型 API Key” |
| PATCH/POST fusion 更新 / toggle / weight / rollback | `fusion_source.update` / `fusion_source.toggle` / `fusion_source.weight` / `fusion_source.rollback` | “修改融合来源 {name} 的启用/权重” / “启用/停用融合来源 {name}” / “把 {name} 权重调为 {weight}” / “回滚融合来源改动” |
| POST `/api/profiles` / PATCH / PATCH tasks / DELETE / activate | `profile.create` / `profile.update` / `profile.tasks` / `profile.delete` / `profile.activate` | “新建模型档案 {name}” / “修改模型档案 {profile_id}” / “设置档案 {profile_id} 的任务归属” / “删除模型档案 {profile_id}” / “把档案 {profile_id} 设为默认” |
| POST `/api/preferences`、`/reset` | `preferences.update` / `preferences.reset` | “保存偏好” / “重置偏好为默认” |
| POST `/api/inventory`、DELETE | `inventory.upsert` / `inventory.delete` | “登记/更新试剂 {name}” / “删除试剂 {name}” |
| POST `/api/prompt_templates`、DELETE、copy | `prompt_template.save` / `.delete` / `.copy` | “保存提示词模板 {name}” / “删除提示词模板 {template_id}” / “复制模板 {template_id}” |

P2 可先用通用兜底（`twin.simulate`、`settings.test`、`analysis.start`、`profile.test`、`feedback_tuning.draft`、`benchmark.run`、`video.analyze`、`video.stop`、`stream.probe`、`stream.snapshot`、`stream.start`、`stream.stop`、`retention.preview` 等）；其中 `analysis.start`、`video.analyze`、`stream.start` 建议手写一句 “开始分析（sample_id/job_id）”，对用户可读性收益最高。

实现方式：handler 在 return 之前设 `g.audit_action / g.audit_summary / g.audit_target_type / g.audit_target_id / g.audit_details`（`audit_r906.annotate(...)` helper 更好）；`after_request` 读 `g` 合并进通用 ctx。**不要**在 handler 里直接写审计行（否则 after_request 会重复且拿不到最终 status）。accounts sink 例外（登录/账号操作由 accounts 自己触发，见 §3.5）。

### 3.5 与 accounts sink 的衔接、去重

r906-accounts 提供的契约（见 `src/accounts_r906.py` 顶部注释 42-49）：
`register_audit_sink(fn)` / `set_audit_sink(fn)`；回调 `fn(event, actor=<public user dict|None>, target=<public user dict|None>, summary=str, status="success"|"failure", **details)`；事件名 `login_success / login_failed / logout / account_created / account_updated / account_password_reset / account_password_changed`；details 仅 ip、尝试用户名、changes 等白名单，无密码/hash/cookie/sid/csrf。

建议：
- `audit_r906` 暴露 `record_auth_event(event, *, actor=None, target=None, summary="", status="success", details=None)`（r906-accounts 在等的精确方法名；lead 接线做 adapter）：
  ```python
  accounts_r906.set_audit_sink(
      lambda event, actor=None, target=None, summary="", status="success", **details:
          audit_r906.record_auth_event(event, actor=actor, target=target,
                                       summary=summary, status=status,
                                       details={k: v for k, v in details.items()
                                                if k in AUDIT_AUTH_DETAIL_KEYS})
  )
  ```
  `record_auth_event` 内部从 `flask.request` 取 method/path/ip/request_id（如无请求上下文则置空）；`summary` 为空时用映射（如 `"登录成功"` / `"登录失败（用户名：..."）`）；**绝不接受/写入密码、hash、cookie、sid、csrf**（accounts 已保证，audit 仍做 key 白名单二次防线）。
- **不要重复记录**：通用 after_request 对 `/api/auth/*` 与 `/api/accounts*` 的写请求，在 `accounts_r906.is_enabled()` 为 True 时跳过（accounts sink 已记：login/logout/account 管理/change_password）。accounts 关闭但 r904 开启时，`POST /api/auth/login|logout` 是 r904 的单密钥登录，应由通用 hook 记（action 建议 `remote_access.login` / `remote_access.logout`，只记 status/ip/attempt username 不可得则空；r904 自己也有文本日志）；这样两条产品线都覆盖且不双记。
- sink 是全局注册（`accounts_r906.register_audit_sink` 模块级）；测试多 app 切换时要注意 `clear_audit_sinks()` 或 install 时重置，避免一个测试的 sink 串到另一个 app（accounts 已有 `clear_audit_sinks`，见 WIP 353 行附近）。
- 若 accounts 的 sink 在 handler 内先写了一条，而通用 after_request 也写了（例：`/api/accounts` 未跳过），可用 `g._audit_emitted = True` 去重；以跳路径为第一策略。

### 3.6 审计存储与可读接口（拟）

- 独立 SQLite：`reports/logs/audit_r906.sqlite3`（retention 只碰 reports/sessions、uploads，`reports/logs/` 明确保留，scripts/retention_cleanup_r896.py:11 注释）。不放进 `events.sqlite3`。
- 建议表（字段名可按 r906-audit 实现微调）：
  ```
  audit_events(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,                    -- UTC ISO8601
    request_id TEXT NOT NULL DEFAULT '',
    actor_user_id INTEGER,               -- NULL = legacy/未登录/system
    actor_username TEXT NOT NULL DEFAULT '',
    actor_display TEXT NOT NULL DEFAULT '',
    actor_role TEXT NOT NULL DEFAULT '',
    auth_mode TEXT NOT NULL,             -- account | anonymous | legacy
    method TEXT NOT NULL,
    route TEXT NOT NULL,                 -- request.endpoint
    action TEXT NOT NULL,                -- 点分 action
    target_type TEXT NOT NULL DEFAULT '',
    target_id TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,                -- success | failure
    http_status INTEGER,
    error_code TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER,
    ip TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}'
  )
  ```
  索引：`(ts)`, `(actor_user_id, ts)`, `(action, ts)`, `(target_type, target_id, ts)`。
- 写库：per-request 开新连接（或 after_request 时现开现关），`sqlite3.connect(path, timeout=5..10)`；`PRAGMA journal_mode=WAL`、`PRAGMA busy_timeout=5000`（可用 `PRAGMA synchronous=NORMAL`）；事务只包一条 INSERT，立即提交关闭。不要把连接挂在 app 全局再跨线程用；如复用需 `check_same_thread=False` + 每线程连接 + 锁，远不如现开现关简单（accounts WIP 已用每操作连接 + WAL，可参考 `src/accounts_r906.py:411-437`）。如果完全不想碰 SQLite，退路是 `reports/logs/audit_r906.jsonl` + 进程内 `threading.Lock` 追加（现有 fusion/retention 风格），但查询/分页/索引不如 SQLite，且并发多进程追加在 Windows 要加锁；**推荐 SQLite**。
- 读接口（建议 `audit_r906` 注册，仅登录用户，最好 admin）：
  - `GET /api/audit/events?limit=50&before_id=&action=&actor_id=&target_type=&target_id=&status=&from=&to=` → `{ok:true, events:[{id,ts,actor:{id,username,display_name,role},action,target_type,target_id,summary,status,http_status}], next_before_id}`；`limit` 最大 100~200；`q` 自由搜索默认不做（避免模糊扫全表）。
  - 可选 `GET /api/audit/actions` 返回字典 label 列表。**不要**提供写/删审计的 HTTP 接口（审计只追加；如需保留期另设离线脚本）。
  - 未登录按 accounts 门禁返回 401（accounts 已对所有 `/api/` 未登录返回 401）；普通成员能否看全部人日志需产品定：若限制 admin，用 `g.user.role != "admin"` → 403 `audit_admin_required`；至少不能匿名可读。
- 审计失败策略：同步写；`try/except` 包住，失败用 `logger.error`（只记异常类名与 request_id，不记 body），**不回滚业务、不把成功业务改成 500**（先按可用性优先）；若合规要求审计不可丢，后续可对 P0 路由加故障计数/告警。记录完成后再返回响应，保证“已返回的写操作都有日志”在正常路径成立（after_request 里同步写，不是后台队列）。
- 启动/请求量：WAL + 单条 INSERT 属于毫秒级；不要为每条 GET 写。

---

## 4. 现有“已记录的操作者”展示：字段、UI 与需要改的地方

### 4.1 已有持久化操作者字段 → 读/展示点

| 存储（写入点） | API/读取 | UI（`ui/index.html` 行） | accounts 上线后 |
|---|---|---|---|
| `events.reviewer` / `reviewed_at`（events.py:188/192；P0-1/2） | GET `/api/events`、`/api/events/<id>`（`reviews` 列表来自 `event_reviews`） | 3708 徽标 `${event.reviewer}`；3870 “最近复核人” `${event.reviewer}` + 时间；3847 复核历史 `${review.reviewer}` | 新写入自动是登录 display_name；旧值原样显示。无需改字段名；标签可改“复核人（账号显示名）”。 |
| `event_reviews.reviewer/action/status/reviewed_at`（events.py:198-207；undo 追加行） | 事件详情 `reviews`（human_review_loop:469、900+） | 3847-3850 复核历史：`REVIEW_ACTION_LABELS[review.action] · review.reviewer` | 同上；历史 `auto_dev_loop` 等保留展示。 |
| `human_review_actions.reviewer / undone_by`（human_review_loop.py:151-162；P0-1/2/3） | 复核/一致性/准确率统计内部读取；可能不在主 UI | 不直接显示（审计用）；若做审计页可列为来源 | 不再新增客户端自报值（随 `_actor` 生效）。 |
| `reports/review_ledger/*.jsonl` + evidence mirrors `.reviewer`、`.undone_by`（P0-1/2/3/8/10） | `/api/evidence/verify` 等 | 不显示 | 继续由传入的 reviewer 写；确保 `_actor` 在调用前生效。 |
| `memory/cases.json[].reviewer`（self_evolution.py:306；P0-8） | feedback 返回 `cases` / 调优预览等 | 7233 “撤回（确认人：${done.reviewer}）”；案例 reviewer 可能只做后端统计 | 新值=显示名；历史含 `auto_dev_loop` 保留。 |
| `versions/strategy_<v>.json` `change_log[].approved_by` / `withdrawn_by`；cases[].withdrawn_by（self_evolution.py:1230, 614-631；P0-9/10） | `_version_meta`（server.py:5402）→ versions API；`/api/versions` 等 | 7285-7310 版本列表 “审批：${d.approved_by}”；7283 版本 meta | 新值=显示名；`withdrawn_by` 目前 UI 可能未显示，可补。 |
| `reports/alerts_r884/escalation.json` `manager.alerts[].acknowledged_by` / `resolved_by`、`manager.audit[]` `by`（alert_escalation.py:150-151,221-226；P0-4/5） | GET `/api/alerts/escalation`（snapshot 含 alerts） | 7512 只显示 `a.acknowledged_by`（“确认人 ...”）；`resolved_by` 未见展示 | 建议告警行同时显示 resolved_by/resolved_at；历史值原样。 |
| `memory/yolo_corrections.json` `reviewer` / `reviewed_at`（continuous_learning.py:57,237；P0-6/7） | GET `/api/yolo/corrections` → `correction.reviewer` | 4168 框选结果 “提交人 ${record.reviewer}”；4181-4188 审批也提交 reviewer | 新值=显示名；审批人=当前登录用户。 |
| `memory/lab_inventory.json` items[].`annotated_by` / `annotated_at`（lab_memory.py:390；P1-12） | GET `/api/inventory` → items[].annotated_by | 3429 表格 “${it.annotated_by || '—'}” | 新值=显示名；删除操作目前无历史字段（靠审计）。 |
| `configs/fusion_sources_audit.jsonl.actor`、`configs/backups/last_edit.json.actor`（P1-7~11 + P1-1 合成 actor） | 无专用 API；文件直读 | 未见 UI 展示（搜索 `actor` 无展示；确认 `configs/backups/last_edit.json` 只是回滚元数据） | 新值=登录显示名；P1-1 不再是 “provider / 模型设置保存” 假人。 |
| `configs/llm_config.json`、`llm_profiles.json`、`prompt_templates.json`、`ux_preferences.json`、`lab_inventory.json`（删除）、`remote_access_r904.json` | 各自 GET | n/a | **完全没有操作者字段**：只在审计表体现；如产品要求“档案卡片显示最后修改人”，需要另加字段/读取审计，不建议改这些 schema（会牵动加解密/旧测试）。 |
| `reports/logs/retention_r896.jsonl`（P0-11、P2-13） | GET `/api/retention/status` 读 state 的 last_run/last_preview | 区间未显示操作者 | 只有 trigger/apply/counts，无 actor；审计表补齐。 |

### 4.2 报告 / 导出

- **PDF/报告**：`src/report_pdf_r875.py` 未发现写/显示 `reviewer`/`approved_by`（grep 只有“复核人 签字：____ 日期____”空白签字栏，1094 行）；`/api/report/<sample_id>`、`/api/report/.../pdf`、`/api/analysis_records` 都来自报告 JSON/模板，不输出操作者。**不需要改 PDF**；若产品要在报告里显示“账号复核人”，需另行设计（目前只有自由文本审核，报告是分析快照）。
- **导出**：`src/experience_dataset.py` 的 `dataset/experience.json`（139 行）与 `dataset/sft_*.jsonl`/`corrections.jsonl` 记录含 `reviewer: case["reviewer"]`（702 行）。这些会自然带出新的 display_name，历史样本保留旧值（含 `auto_dev_loop`）。如果导出要脱敏/换用户名，属于产品定义，本任务不自动改。
- `feedback_tuning_r891.py` 的 preview 明确 “不含 reviewer 姓名”（1178 行注释/实现），无需改。
- 报告/事件导入：`server.py:1062-1063` 注释确认 `import_report` 不把 `finding.reviewer` 写进 events（events.reviewer 只由复核动作写）；所以报告里自带的 reviewer 不会污染事件复核人，无需处理。

### 4.3 UI 需要改的输入与发送点（交给 r906-uiplan；这里只列后端约束）

**账号开启时这些自由输入应隐藏或改为只读“当前登录用户 display_name”**（服务器会忽略其值；留着可被误认为可冒名）：
- `#eventQuickReviewer`（1310-1311）、`#eventReviewer`（1326-1327）及两者互相同步（4250-4251）；提交处 3770-3784、3912-3923。
- `#alertEscalationReviewer`（1354）；提交处 7520-7525；告警 ack/resolve 共用。
- `#bboxReviewer`（1400-1401）；提交处 4130-4142、4181-4188；审批处 4168。
- `#fbReviewer`（1438-1439）；提交处 7179-7193。
- 代码里硬编码的 `reviewer: 'gui'` / `'gui'`：3275、3312、3343（fusion toggle/weight/rollback）→ 服务器会覆盖；UI 可去掉字段。
- `prompt()` 要用户填“确认人”的位置：7318-7328（promote）、7334-7344（rollback）、7352-7364（withdraw/rollback 草案）→ 账号模式不再弹输入，直接确认动作（或显示“将以 <显示名> 记录”二次确认，但不发送 reviewer）。
- 响应消息里回显的 reviewer（7233、7328、7344、7363、7520 等）可改为显示服务端返回的 actor 或当前用户；历史行照旧。
- **CSRF**：accounts 开启后所有非 GET 请求须带 `X-CSRF-Token`（accounts WIP 1162-1167 校验，token 从 `/api/auth/status` 的 `csrf_token` 或 JS 可读 cookie `labscope_csrf` 取；cookie 只在 GET 响应设置）。现有所有 `fetch(..., {method:'POST'...})` 需统一包一层加 header；登录/登出 UI 由 uiplan 设计。401/403 时跳 `/login?next=...`，不要静默重试。
- 当前登录显示名来源：`GET /api/auth/status` → `user.display_name`（WIP accounts 契约）。侧栏/复核表单只读显示它；不要在 JS 里用 `localStorage` 的自报名字。

---

## 5. 注意事项与易踩坑

### 5.1 默认关闭 / 旧测试不挂
- accounts WIP：`SAFETY_ACCOUNTS_R906=1` 才 `install_accounts_access`，否则 no-op（`src/accounts_r906.py:1041-1042`）。audit 建议同理：**accounts 开启时自动挂**；单独可设 `SAFETY_AUDIT_R906=1`（默认 off），不该在 accounts 未启用时改变任何响应/DB。`_actor` 在 accounts 未启用时必须保持原逻辑（body > default），旧测试（空 reviewer→400、缺省 `local-gui`、`gui`）原样通过。
- 新环境变量/配置不要作为 import 时副作用（r904 用惰性 import Flask 做得好，可照做）；`accounts_r906.py` / `audit_r906.py` 不应在 import 时打开 DB 或注册路由。
- 测试可能 `create_app(tmp_path)` 多次：模块级审计 sink 是全局的，需在每次 install 时 `set_audit_sink` 覆盖/卸载；accounts 已提供 `clear_audit_sinks()`。audit store 路径用传入的 `project_root`（不要用模块级默认根），否则 tmp_path 测试会写到真实仓库。
- 默认关闭时 `/login`、`/api/auth/*` 仍可能由 r904 在 `SAFETY_REMOTE_ACCESS=1` 下提供；不要把 accounts 的 `/login` 路由无条件注册（会改变默认 UI/测试）。

### 5.2 并发 / 多线程 SQLite
- `EventStore._connect`（events.py:159-171）和 `HumanReviewLoop._connect`（195-207）：**每次操作新连接 + timeout=10 + finally close**；默认 journal（无 WAL）。`human_review_loop` 还有进程内 `_evidence_critical` 锁跨 SQLite 写 + JSONL mirror。
- 审计表必须独立 DB；连接 per-call（after_request 同步开、INSERT、commit、close）或 per-thread；不要用模块级单连接共享到多 flask 线程（即使 `check_same_thread=False` 也要自己串行化）。写事务只包单条 INSERT，不要在持有 `fusion_lock`/`_YOLO_CORRECTION_LOCK`/`_evidence_critical` 时写审计（after_request 在 handler 返回后已释放业务锁；如果 handler 里手写要特别小心）。
- 若用 JSONL 退路：追加需 `threading.Lock`（现有 `_fusion_audit` 没显式锁但调用方持 `fusion_lock`；retention 有自己的 `_RUN_LOCK`），Windows 上 `open(...,'a')` 并发写要避免。
- 不要修改 events.sqlite3 的表结构或 PRAGMA journal_mode（会与现有哈希链/测试/旧 DB 兼容性相关）；新审计 DB 自设 WAL 即可。
- SQLite schema 初始化要幂等（`CREATE TABLE IF NOT EXISTS`），多线程同时首个请求触发建表可能竞争；在 `install_audit` 里建一次（加锁）或连接初始化重试。

### 5.3 读-写闭包 / 竞态
- 保留期：`POST /api/retention/preview` 发 token（进程内 `_retention_previews` 带锁/过期/一次性，server.py:7731-7765, 7835-7839），`run` 校验 prefs 指纹 + 候选 hash，删除在 `_RUN_LOCK` 内比对 `expected_delete_paths`。审计记 `retention.run` 时应带 preview 的 days/counts（handler 有），**不要记 token**。可选增强：把 preview 绑定 `user.id`（现在任何登录用户拿到 token 即可用；token 是能力凭证）；不改也不影响归属审计。
- 现有的 “写前读” 操作（fusion toggle 先读 enabled 再取反，3485-3493；profiles/prompt/preferences 的 load-modify-save 在各模块锁内；yolo 在 `_YOLO_CORRECTION_LOCK` 内；retention 的 preview→run 二次校验）加 `_actor` **只改读取 reviewer 的表达式**，不要改变锁范围/事务边界。actor 应在请求入口一次性快照（`g.user` 已由 accounts 早绑定；`_actor` 每次读 `g.user` 是同一请求值，没问题）。
- 不要为了让“审计和业务原子”把审计 INSERT 塞进现有 JSON/SQLite 业务锁或同一事务：跨文件/跨库无法原子；会让业务写被审计锁拖慢。推荐业务成功后独立写；唯一例外是 accounts 自己的 DB 可在同事务写审计（accounts 实现自行决定）。
- 长请求期间管理员改了用户名/禁用账号：请求已通过门禁，`g.user` 是快照；审计按快照 actor 记，业务 reviewer 用快照 display_name；这是可接受语义，不要中途重读 DB 换名。

### 5.4 Cookie session / CSRF / 与 r904 的关系
- Flask `session` 是**签名 cookie**（客户端可读不可改）。r904 把 sid 存 cookie、服务端 `sessions: dict` 放进程内存（r904:405），多进程部署会失效；WIP accounts 把会话放自己的 SQLite `sessions` 表（存 sid hash、csrf、session_version、过期，accounts:395-401, 750），支持登出/改密撤销全部会话，更稳。两者都设 `SECRET_KEY`（r904:385，accounts:1080 `store.get_session_secret()`）与 `SESSION_COOKIE_NAME`（r904:388，accounts:1077-1086）——所以**同时启用必然冲突**。
- WIP accounts 的 cookie：`__Host-labscope_account`（HTTPS）或 `labscope_account_insecure_test`，`HttpOnly=True, Secure=secure_cookie, SameSite=Lax, Path=/, Domain=None`，`PERMANENT_SESSION_LIFETIME` 由 idle/absolute 控制（accounts:1075-1086）；另有 **JS 可读** `labscope_csrf` cookie（SameSite=Lax, Secure 视配置, HttpOnly=False，accounts:1183-1186）供前端读 token，但服务端只信 `X-CSRF-Token` header。审计绝不能记录 cookie 值/csrf。
- r904 的 before_request（493-517）会先拦截非白名单路径；若两者都开（不该发生，accounts fail-closed），`/api/accounts` 未登录会先得 r904 401 而不是 `account_auth_required`。保持互斥即可，不需要在 audit 里处理。
- r906 契约含 `must_change_password`；将来若门禁对 must_change_password 用户限制写路由，请只在 accounts 守卫里拦，不改变 `_actor`。审计记 `auth_mode="account"`。
- 页面安全头（X-Frame-Options 等）两模块重复设置无妨；`SESSION_COOKIE_SECURE` 在本地 HTTP 测试必须用不安全名（accounts 已支持 env `SAFETY_ACCOUNTS_COOKIE_SECURE=0`，r904 对应 `SAFETY_REMOTE_COOKIE_SECURE`）。

### 5.5 其他
- **display_name 50 字符约束**（§0 第 8 条）请务必在 accounts 侧解决（建议 `_clean_display_name` 改上限 50 并回归它的测试，或者 `_actor` 截断 50；前者更不易产生歧义）。同时 `reviewer` 的库层 `_review_text` 会拒绝控制字符/空串（events.py:486 附近）。
- `api_promote` 5186 / `api_rollback` 5229 对 body.reviewer 的非字符串类型检查：accounts 模式下客户端 reviewer 已无意义，若保留旧检查，恶意传 `{"reviewer": 123}` 会 400（不是安全洞，但会无谓拒绝合法动作）；建议只在 accounts 关闭时校验。
- `/api/feedback` 有两处读取（5117、5153）；若只改一处，mirror 会继续记客户端值——务必共用变量。
- `/api/fusion_sources/toggle` 内部再调用 `_fusion_apply_edit({**data, ...})`，后者读 3273 的 `data["reviewer"]` 仍是原始 body；改 3273 helper 就自动覆盖，不要只在 toggle 外改。
- `api_settings_save` 2086 的 `actor=...` 是传给 `_sync_settings_user_model`，后者调 `_fusion_audit` + `_fusion_record_last_edit`；**这里目前不是用户自报但会伪装成“模型设置保存”的人**，accounts 开启后应改成 display_name。
- `api_yolo_correction_create` 4968 允许空 reviewer（旧数据可能空）；accounts 开启后 helper 必须返回登录用户，不能保留空。
- `request.endpoint` 对 `POST /api/events/<id>/review` 与 `/<action>` 都是 `api_event_review`；靠 `action`（path 或 body）区分 action 名，审计 target 用 `event_id`。
- r905 的 `/api/remote-access/*` 响应可能含新 key/link（rotate/enable），审计只记 action/status，**绝不能把 response JSON 存进审计**；它们由 r905 自己的 localhost/Host/Origin 检查 + accounts 全局门禁共同保护（accounts 开启时本机浏览器需先登录）。
- `app/server.py:7659` 已有 teardown（retention active paths）。新增 teardown 不要 `return` 掉别人/不要依赖 g 一定存在；Flask 会按注册顺序逆序调用全部。`teardown_request` 在异常时会传 exc，不要抛新异常（try/except 包住）。
- `app/server.py:31` 已 `from flask import Flask, g, jsonify, request, send_file, send_from_directory`，但**没有 `session`**；accounts/audit 模块自己 import Flask 局部符号，不要把 session 混进 server 全局（r904 开启时才设置 SECRET_KEY 的旧行为不要改变）。

---

## 6. 推荐文件分工与 `app/server.py` 接入点

### 6.1 模块职责（以现有 WIP 名称为准）

| 文件 | 负责 | 关键接口/现状 |
|---|---|---|
| `src/accounts_r906.py`（r906-accounts WIP） | 账号表、PBKDF2 密码、会话表（WAL）、登录限流、/login 页、登录/登出/改密、admin 账号 API、CSRF、`g.user`/`g.csrf_token`、审计 sink 注册 | `install_accounts_access(app, project_root) -> bool`、`get_authenticated_user()`、`get_csrf_token()`、`is_enabled()`、`register_audit_sink/set_audit_sink/clear_audit_sinks`、`init_admin(...)`/CLI `python src\accounts_r906.py init-admin --root . --username admin --display-name ...`；契约见顶部注释 16-49 行。**不属于本报告改动范围**。 |
| `src/audit_r906.py`（r906-audit 拟/在建） | 独立 SQLite audit 表 + WAL；`install_audit(app, project_root)` 注册 before/after/teardown；白名单 target/summary 注解（`annotate(action=..., summary=..., target_type=..., target_id=..., details=...)`）；`record_auth_event(event, *, actor=None, target=None, summary="", status="success", details=None)`；`GET /api/audit/events`（建议）；actor 解析/脱敏常量 | 依赖 accounts 的 `is_enabled`, `get_authenticated_user`, `set_audit_sink`（惰性 import）。可先实现无读接口版，读接口另派。 |
| `app/server.py` | ① 行 ~58 附近 `import accounts_r906, audit_r906`（或至少 audit）；② `create_app` 内约 1850-1862 接线（见 6.2）；③ 13 个 `_actor` 读点替换（§2.2）；④ 关键 handler 设 `g.audit_*` 注解（§3.4）；⑤ 可选：request 级摘要不再手写 | 不能改 r904/r905 的既有语义；r905 的 4 行集成保留。 |
| `src/remote_access_control_r905.py` | 无需改；它的 3 个 POST 自动被全局 hook 覆盖（受 accounts 门禁 + 自己 localhost/Origin 检查） | 若希望动作日志更精确可在 route 里 `g.audit_action="remote_access.enable"`，但函数是模块内嵌套，操作 `g` 需 import；非必须（通用 endpoint 兜底）。 |
| `ui/index.html`（r906-uiplan 负责） | 去掉 reviewer 输入/硬编码 `gui`；显示当前用户；全写请求加 `X-CSRF-Token`；401 跳登录；新增“审计日志”页（若做） | 见 §4.3 行号清单。 |
| `tests/` | `test_accounts_r906.py`（已有 WIP）、建议 `test_audit_r906.py`、`test_server_actor_r906.py` | 见 6.4。 |

### 6.2 `app/server.py` 接线顺序（具体）

当前 `create_app` 相关位置：
- `1850-1858`：`@app.before_request guard_local_host()`
- `1860-1862`：注释 + `remote_access_r904.install_remote_access(app, project_root)`
- `7886`（现末尾，未提交 r905 接入）：`remote_access_control_r905.install_remote_control(app, project_root)`
- `7659-7666`：现有 `@app.teardown_request _retention_release_active`

推荐在 `remote_access_r904.install_remote_access(...)` **之前**（约 1860，紧跟 guard_local_host）：
```python
# r906：多账号门禁+身份（WIP；默认 SAFETY_ACCOUNTS_R906=1 才启用）
accounts_r906.install_accounts_access(app, project_root)
# r906：统一写操作审计（accounts 开启时自动；或 SAFETY_AUDIT_R906=1）
audit_r906.install_audit(app, project_root)
```
理由：
1. accounts 的 `before_request` 必须最先设置 `g.user`（audit 的 before_request 以及所有 handler 才看得到）；accounts 自己检查到 r904 同时开启会抛 `AccountsConfigError`（fail-closed），放在 r904 前也保证不会先注册 r904 路由再报错。
2. audit install 在 accounts 之后：其 `before_request` 能读到 `g.user`；accounts 门拒绝的写请求，audit after_request 仍执行（用 `request.endpoint` + `g.user` 兜底记录失败）。
3. 最后 r904 install（1862 原有）——accounts 开启时为 no-op 或被 accounts 抛错；r904 单独开启（旧部署）时 audit 仍可记录 `/api/auth/*` 的单密钥登录（如果 audit 单独开着），或按默认 off 完全不介入。
4. r905 接入保持在 7886：所有 before_request 是全局的，r905 的 3 个 POST 自动经过 audit → accounts → r904。无需修改 r905 代码。
5. 如果不想在 broadcast 里先注册 audit 模块（r906-audit 未交付），先用开关：
   `if os.getenv("SAFETY_ACCOUNTS_R906") == "1": ...` 但要与模块内 `is_enabled()` 同一判定（大写/值校验别写两套）；建议直接调用两个模块的 install，让模块自己决定 no-op。
6. `app.extensions` 可用 `app.extensions["accounts_r906"]` / `["audit_r906"]`；但 `g` 是请求级，不要放全局。
7. 不要在 `create_app` 里调用 `init_admin`/建账号（首管理员只能 CLI，WIP 契约 2）；不要默认生成初始管理员。

### 6.3 handler 注解示例（在 `server.py`）

```python
# api_event_review 尾部，return 之前：
audit_r906.annotate(
    action={"confirm": "event.confirm", "reject": "event.reject",
            "change-types": "event.change_types", "note": "event.note",
            "resolve": "event.resolve"}.get(action, "event.review"),
    target_type="event", target_id=event_id,
    summary=f"{'确认' if action == 'confirm' else ...}事件 {event_id}",  # 建议简洁映射
)
```
`annotate` 只写 `flask.g`，不落盘；`after_request` 统一合并。对新建对象：
```python
# api_yolo_correction_create 4996 前
audit_r906.annotate(action="correction.create", target_type="correction",
                    target_id=record.correction_id,
                    summary=f"提交框选纠错（{sample_id}：{original}→{corrected}）")
```
`api_feedback` 在末尾拿 `feedback_id` 注解；`api_promote/rollback` 用 `body.version`；`api_profiles_add` 用 `view["id"]`；stream/video/benchmark 用 `job_id`；`api_retention_run` 用 `res["deleted"]` 计数。没有注解的 P2 路由走通用 `"{method} {rule}"` 摘要，审计不缺失。

### 6.4 测试建议（给实现/验收）
1. **路由盘点测试**：遍历 `app.url_map.iter_rules()`，对每个 `POST/PUT/PATCH/DELETE` 规则断言存在审计产物（或 action 映射）；断言当前写方法规则数 = 47（不含 accounts 新路由时）；防止以后新增写路由漏审计。
2. **冒用测试**（accounts flag on，test client 登录后）：带 `"reviewer": "恶意假名"` 调 P0-1、P0-4、P0-6、P0-8、P0-9、P1-12、P1-7，断言落盘 reviewer/annotated_by/approved_by/actor == 登录用户 display_name、且审计 `actor_user_id` 正确；用 `"approved_by"`、`"actor"`、`"by"`、`"operator"` 各变体。
3. **旧行为测试**：accounts 未设置时同一请求仍按旧 body/缺省落盘（含空 reviewer → 原 400 文案；fusion 缺省 `local-gui`）。
4. **审计失败记录**：带伪造 reviewer 的空/非法请求（401/403/400）仍能被审计表看到（尤其 accounts 门禁提前返回的 401：audit before 没跑，after 兜底生效）；401 未登录 `/api/events/...` 尝试有记录且 actor 空。
5. **脱敏测试**：审计 DB 全表文本不得出现测试用 API key、密码、RTSP user/password、cookie/sid、csrf token、preview_token；检查 `details_json` 白名单。用 `-wal`/`-shm` 文件也一样。
6. **并发**：N 线程同时 POST 复核 + GET 读取，断言无 `database is locked`、审计行数不丢不重（同一请求只 1 行）；`teardown` 不重复写。
7. **r904/accounts 互斥**：两者 env 同时开，`create_app` 应抛 `AccountsConfigError`（或明确 500 提示配置冲突），绝不静默选择其一；仅 r904 开（accounts off）时旧 r904 行为/测试不变。
8. **UI**（uiplan）：账号模式复核表单无 reviewer 输入；所有写 fetch 带 `X-CSRF-Token`；401 跳登录；历史记录仍显示旧 reviewer。

### 6.5 可接活清单（给 lead 排期）
- **A. accounts→audit adapter + 50 字上限**：accounts 把 display_name 限制到 50；audit 提供 `record_auth_event` 并 `set_audit_sink` 适配；测试双 flag 互斥。（r906-accounts / r906-audit / lead）
- **B. audit_r906 核心**：独立 SQLite（reports/logs）+ before/after/teardown + 白名单 target + `annotate` + 脱敏 + `/api/audit/events`（admin）。（r906-audit）
- **C. server actor 收口**：§2.2 的 13 个读点 + 2086 合成 actor，`_actor` helper；若 accounts 未就绪先按接口打桩（不启用时零行为变化）。（server 改动，依赖 A/B 的接口名）
- **D. server 审计注解**：§3.4 P0/P1 核心 action + summary；P2 先兜底。（可分批，与 B 并行）
- **E. UI 去自报 + CSRF header + 显示当前用户 + 审计页**（r906-uiplan，依赖 C 的 API 形态与 accounts status 契约）。
- **F. 回归/冒用/脱敏/并发测试**（§6.4）。

---

## 7. 未做 / 边界

- 本报告是静态只读侦察：没有启动 Flask、没跑 pytest、没写任何数据/配置；行号/计数来自 AST 与逐段阅读（脚本只在内存中解析，不落盘）。`src/accounts_r906.py` 是 WIP（读时 64KB、2026-12-24 02:01），其行号/接口可能随后续提交改变；`src/audit_r906.py` 在侦察结束时尚未出现，本报告对它的接口均为**建议/拟**，不是现状。
- 47 的计数口径：`app/server.py` 44 个写方法路由 + r905 3 个；未含 r904 条件路由、accounts 新路由、以及 Flask 自动生成 HEAD/OPTIONS。若把 r904 的 2 个 POST 或 accounts 的写接口算进“全部写接口”，数字会更大；建议在验收测试里按 `url_map` 重新生成清单断言，而不是硬编码 47。
- 未审查无关旧漏洞；未改任何代码/测试/配置；未启停服务或隧道。
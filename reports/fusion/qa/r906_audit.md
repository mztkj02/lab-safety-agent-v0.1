# r906 统一操作审计日志（audit_r906）交付报告

日期：2026-12-24（Asia/Shanghai）
状态：完成，可接线；未改 `app/server.py`、`ui/index.html`，未启动服务/隧道，未 commit。
写入文件：`src/audit_r906.py`、`tests/test_audit_r906.py`、本报告。

## 1. API 与接线

```python
# src/audit_r906.py
log = install_audit_r906(app, project_root)   # -> AuditLog；幂等；app.extensions["audit_r906"] = log
get_audit_r906(app)                           # -> AuditLog | None
AuditLog(path).record(event, summary, *, action=None, actor_id=None, username=None,
                      display_name=None, method=None, path=None, target_type=None,
                      target_id=None, status=None, result="ok", details=None,
                      ip=None, request_id=None, ts=None) -> int
AuditLog(path).recent(after_id=None, limit=100)        # -> list[安全 dict]
AuditLog(path).recent_page(after_id=None, limit=100)   # -> {items, latest_id, has_more, has_gap, has_older, limit, after}
audit_sink(event, actor=None, target=None, summary="", status="success", **details)
record_auth_event(event, username=None, display_name=None, actor_id=None,
                  result="ok", summary="", status=None, details=None)
audit_route_coverage(app) / audit_known_endpoints()
```

- 推荐接线（顺序任选一种）：
  1. `install_audit_r906(app, project_root)`；然后 `install_accounts_access(app, project_root)`；
  2. 或先 accounts 再 audit。`install_audit_r906` 会尝试 `accounts_r906.register_audit_sink(audit_r906.audit_sink)`；
     accounts 的 `install_accounts_access(..., audit_sink=audit_r906.audit_sink)` 也可以（同一函数，注册会去重）。
  - **不要传 lambda/adapter**：若 audit 已自动注册了 `audit_r906.audit_sink`，再注册一个不同函数会一笔账号事件落两条。
  - accounts gate 必须在 `before_request` 中设置 `g.user`；本模块不注册 before_request。建议先 accounts、再 audit，after_request 先记到最终 status。
- 默认数据库：`<project_root>/reports/audit_r906.sqlite3`（按 lead 要求；r906-recon 建议的 `reports/logs/` 未采用）。
  `SAFETY_AUDIT_R906_DB` 可在安装前覆盖；`SAFETY_AUDIT_R906_BUSY_TIMEOUT_MS` 默认 8000。
- accounts 事件自动调用 `audit_sink`（请求内排队到 after_request，用真实 HTTP status 落库并跳过自动记录；请求外立即落库）。
  账号事件在库内归一为 `account_login` / `account_login_failed` / `account_logout` / `account_create` /
  `account_update` / `account_reset_password` / `account_change_password`；summary 仍用 accounts 传入的中文摘要。
- accounts 显式 `actor=None` 时不回填 g.user（失败登录保持 actor_id=NULL；尝试的用户名只从 accounts 显式 details 取）。
- 查询路由：`GET /api/audit/recent`，由 accounts gate 拦截登录；本模块路由内还兜底 `_current_actor_fields()`，
  没有 g.user/签名 session 用户则 401 `account_auth_required`。登录成员均可读，无角色限制；GET 不写审计。

## 2. 查询契约（已告知 r906-uiplan）

`GET /api/audit/recent?after=<非负整数 id>&limit=<1..200, 默认100>`；>200 截为 200；非法 after/limit → 400。

```json
{
  "ok": true,
  "items": [{
    "id": 12, "ts": "2026-12-24T01:56:03.123Z",
    "actor": {"id": 7, "username": "alice", "display_name": "Alice 审核员"},
    "event": "event_review:reject", "action": "reject",
    "summary": "驳回事件复核（evt_001）",
    "target": {"type": "event", "id": "evt_001", "label": "事件 evt_001"},
    "result": "ok", "status": 200,
    "method": "POST", "path": "/api/events/evt_001/reject", "request_id": "…"
  }],
  "latest_id": 12, "has_more": false, "has_gap": false, "has_older": true,
  "limit": 100, "after": null
}
```

- 无 `after`：取最近 N 条，**items 按 id 升序**（方便前端 append）；`latest_id`=当前最大 id，初始 `has_more=false`；
  `has_older` 表示还有更旧记录（当前页满时）。有 `after`：`id>after` 升序最多 limit 条。
- `after` 满页且 `items[-1].id < latest_id` 时 `has_more=true` 且 `has_gap=true`：前端应继续用末条 id 追页，**不要直接跳到 latest_id**；
  追到 `has_more=false` 或空页即可。`has_gap` 是 `has_more` 的缺口提示别名，绝不用它删/跳日志。
- `result` 只有 `"ok"`（2xx/3xx）或 `"error"`（4xx/5xx；手动 sink 语义失败也为 error）。`status` 为最终 HTTP 整数（请求外手工事件可空）。
  无账号时 `actor` 仍返回对象 `{id:null, username:<尝试名或 null>, display_name:null}`。
- `details` 不在列表返回；`action` 由 `details_json.action` 还原，详情仍只存库内且白名单化。
- `ts` 为 UTC ISO8601 毫秒 + `Z`。

## 3. 存储 / 安全 / 事实边界

- 独立 SQLite 表与 lead 指定字段完全一致：`audit_log(id INTEGER PK AUTOINCREMENT, ts, actor_id, username,
  display_name, event, method, path, target_type, target_id, summary NOT NULL, status, result, details_json, ip, request_id)`。
  索引：ts、event、actor(actor_id,id)、request_id（id 主键自带）。
- `journal_mode=WAL`、每连接 `PRAGMA busy_timeout`（默认 8000ms）/synchronous=NORMAL；每次操作新建连接并 close。
- 进程内 `threading.Lock` 串行写 + 对 `SQLITE_BUSY/LOCKED` 指数退避重试；多 AuditLog 实例同库也可用。
- 只追加：无 update/delete API；触发器 `audit_log_no_update` / `audit_log_no_delete` 拒绝 UPDATE/DELETE。
  retention 是独立脚本，只动 `reports/sessions`、`reports/uploads` 和 `reports/logs` 垃圾桶，不碰 `reports/audit_r906.sqlite3`。
- 自动 hook 不读取 body/query/headers/Authorization/Cookie；`path` 存 `request.path`（query/fragment 截掉）。
  actor 只取 `g.user`（dict：id/username/display_name）或 Flask 签名 session 里的 user/account/user_id/username；**不信 body/query/header 的 reviewer/actor**。
  IP 自动取 `request.remote_addr`；accounts sink 只在其显式 details.ip 时使用（accounts 自己只在直连回环时采用 CF/XFF）。
  target 只取 `request.view_args` 的 event_id/alert_id/correction_id/profile_id/template_id/job_id/name/user_id。
- 自动 details 基本为空（仅 action）；手工 `details` 只允许 `_DETAIL_WHITELIST`：
  action/event_id/alert_id/correction_id/profile_id/template_id/job_id/record_id/name/username/ip/role/enabled/
  dry_run/confirm/days/count/deleted_count/kept_count/changes/sensitive_changed/http_status/reason/revoked。
  只保留标量/短列表（changes 支持 accounts 的 `{field:{before,after}}`，字段仅 enabled/role/display_name）；
  值含 password/passwd/secret/token/cookie/authorization/bearer/api key/credential/csrf/session_id 等直接丢弃；
  整个 details_json 上限 1600 字符。**绝不接收请求体全文**。
- 失败路径：after_request 对 4xx/5xx 记 result=error+status；未处理异常由 teardown_request 兜底（仅在 after_request 未记时；500/error）；
  已记录则 `g` 标记跳过，绝无重复。安装幂等（返回同 log，不重复 hook/路由）。
- **MVP 边界（不夸大）**：自动记录在 after_request，**不与业务写同事务**。业务已提交但进程在 after_request 前崩溃→漏记；
  业务回滚而 after_request 仍执行→可能多记“成功”；accounts 手工事件请求内也是先排队，同样有提交后崩溃丢事件窗口。
  要做到业务成功与审计原子化，后续需业务路由显式调用 AuditLog/共享 SQLite 事务，本模块不做。
  只读 GET 不自动写审计；手动 `audit_sink` 属于显式事件。

## 4. 自动 event/action/target 映射与覆盖清单

基于 `request.endpoint` / method / view_args 的字典（`_STATIC_ROUTE_SPECS` + 2 个动态函数）：
`api_event_review` → `event_review:<action>`（confirm/reject/change-type/note/resolve 等；默认 confirm），
`api_yolo_correction_review` → `yolo_correction:<action>`（approve/reject），target 均从 view_args 拼接。
其余包括：settings_save/clear/delete/test、prompt_template、fusion_source、analysis_run、alert ack/resolve、
feedback、version promote/rollback、inventory、profile_*（模型资产变更）、preferences、feedback_tuning、benchmark、
video/stream 任务触发和停止、retention preview/run、remote_access_control、r904 旧 remote_login/logout、
accounts_r906 六个写路由。未登记 endpoint → `event="write_request"`，action=HTTP 方法小写，summary=“未登记写操作：METHOD path”，
仍然记一条且带 actor/status/result（fallback 测试覆盖）。

覆盖口径：r906-recon 的 47 条 = `app/server.py` 44 条 URL rule（37 POST/3 PATCH/4 DELETE，对应 42 个唯一函数 endpoint，
其中 api_event_review、api_fusion_sources_update 各 1 函数挂 2 条 rule）+ r905 3 条 POST；
再加 r904 条件 2 条 POST + accounts_r906 8 条写路由 + r905 通道切换 1 条 = **56 个唯一写 endpoint**
（含后续新增的 `accounts_r906_setup_submit`、`accounts_r906_accounts_force_logout`、`remote_access_control_channel`）。
静态测试从四份源码 AST 提取写 endpoint，结果 **mapped 56 / unmapped 0**（下方完整清单；新增映射已由 lead/本模块补入）。

已覆盖 endpoint（56；静态 AST 输出，另含新增 3 个）：

```
accounts_r906_accounts_create, accounts_r906_accounts_force_logout, accounts_r906_accounts_patch, accounts_r906_accounts_reset_password,
accounts_r906_setup_submit,
accounts_r906_change_password, accounts_r906_login_submit, accounts_r906_logout, api_alert_escalation_ack,
api_alert_escalation_resolve, api_analyze, api_benchmark_run, api_event_review, api_event_review_undo,
api_feedback, api_feedback_tuning_draft, api_fusion_sources_rollback, api_fusion_sources_toggle,
api_fusion_sources_update, api_fusion_sources_weight, api_inventory_add, api_inventory_remove,
api_preferences_reset, api_preferences_save, api_profiles_activate, api_profiles_add, api_profiles_delete,
api_profiles_tasks, api_profiles_test, api_profiles_update, api_promote, api_prompt_templates_copy,
api_prompt_templates_delete, api_prompt_templates_save, api_retention_preview, api_retention_run,
api_rollback, api_settings_clear_api_key, api_settings_delete_api_key, api_settings_save, api_settings_test,
api_stream_job_stop, api_stream_probe, api_stream_snapshot, api_stream_start, api_twin, api_video_analyze,
api_video_job_stop, api_yolo_correction_create, api_yolo_correction_review, remote_access_control_disable,
remote_access_control_channel, remote_access_control_enable, remote_access_control_rotate, remote_login_submit, remote_logout
```

**未映射写 endpoint：[]**（空）。运行时若出现新未登记写路由，仍由 `write_request` fallback 记录，
并且 `audit_route_coverage(app)` 会把它列在 `unmapped`（真实 app.url_map 的启动报告可用）。

## 5. 测试与实测证据

命令（repo `.venv`，Python 3.12.14 / Flask 3.1.3 / sqlite 3.53.1）：

```
.\.venv\Scripts\python.exe -m pytest tests\test_audit_r906.py -q
12 passed in 1.96s
```

覆盖（`tests/test_audit_r906.py`，11 个测试）：

- 安装/环境覆盖/幂等；写请求恰好 1 条；GET 不写（含查询自身）；4xx/5xx 记录；未登记 POST/PUT fallback；未处理异常 500。
- actor 强断言：请求 body/query/header 伪造 reviewer/actor/username，仍只取 signed session→g.user（alice/Bob）；
  密码/API key/Authorization/Cookie/query token 全部不入任何字段。
- `event_review:reject`、`event_review:undo` 映射、path arg target、中文摘要、API 条目字段/顺序/target label。
- 游标：无 after 最近 N 条升序；after id>after 升序；满页 `has_more/has_gap`；越界空页；非法 after/limit 400；未登录 401。
- limit 截断：205 条时 `after=0&limit=500` 只回 200 条 + has_more，续页拿剩余 5 条；`recent(limit=999)` 最多 200。
- 并发：8 线程（共享/独立 AuditLog 实例混用）×20 条=160，无异常、无 database locked、无丢行、id 唯一、integrity_check ok、WAL。
- retention 模拟删除业务表/业务文件后审计行仍在（且可直接追加）；直接 SQL DELETE/UPDATE audit_log 均被触发器以 IntegrityError 拒绝。
- details 白名单/1600 字符上限/敏感键值丢弃/changes 嵌套 before-after 仅保留 enabled/role/display_name。
- accounts sink：请求内手工事件仅一条（不重复自动 fallback）、status 用真实 200/401、失败登录 actor_id NULL 且尝试名可见（不读请求体）；
  `login_success/login_failed` 归一 `account_login/account_login_failed`；请求外 `audit_sink`/`record_auth_event` 立即落库返回 id。
- 静态四源码写 endpoint 覆盖（56/0），dummy app url_map coverage；无 env 时默认路径 `<project_root>/reports/audit_r906.sqlite3`。
- 账号首次设置：`account_setup`（accounts 手工 sink；无 summary 时兜底“首次设置创建 OP（群主）”，action=setup/target 推断 account）。

额外集成冒烟（真实 `accounts_r906.install_accounts_access` + 本模块，临时目录，不写仓库）：
先 `install_audit_r906` 再 `install_accounts_access`；登录 200 → `account_login` 条目 actor=管理员/status 200；
已登录+CSRF 调一个未映射写路由 → 1 条 `write_request`；匿名错误密码 401 → `account_login_failed` actor_id NULL/status 401；
匿名 GET `/api/audit/recent` 401 且审计行数不变。`INTEGRATION_OK`。

## 6. 风险 / 后续（务必告知 lead/UI）

1. **非原子**：见 §3 最后一段；这是明确 MVP 边界。真正事务原子化需后续逐路由手写事务审计，不能宣称已完成。
2. accounts sink 请求内排队到 after_request 才落库；业务账号写已提交但响应结束前进程崩溃，事件遗失窗口存在。
   accounts 已保证“写失败不发事件”；`audit_sink` 内部异常吞掉（logger.exception），审计失败不改业务响应。
3. `has_more/has_gap` 只在 after 满页且末尾 id<latest_id 为 true；UI 不可用 latest_id 覆盖游标。
4. 路由内兜底鉴权依赖 g.user/签名 session；若只开了 r904 单密钥模式（没有 accounts g.user），`/api/audit/recent` 会 401；
   这是按“登录成员可读、accounts gate 拦截”的契约，legacy remote-only 不在支持范围。accounts 已与 r904 互斥。
5. 默认 DB 在 reports 根下（按 lead 指定）。当前 retention 不扫此路径；如果以后写“清空 reports 下所有旧文件”的清理器，必须把该 DB 加白名单，否则会被误删。
6. 账号 display_name 可 64 字而业务 reviewer 上限 50 是 lead/accounts 的另项问题，本 audit 的 actor/display_name 长度上限 120/100，不受影响。
7. 接线时如 audit 已自动注册 sink，不要再传 adapter lambda（否则同事件两条）；传 `audit_r906.audit_sink` 或省略即可。

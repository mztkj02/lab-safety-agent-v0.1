# 逐行代码审计 · code_audit_r896_prefs

- 审计员：audit-prefs（独立审查）｜日期：2026-12-21（Asia/Shanghai）｜快照：19:00 前未变的 8 个文件
- 范围：`src/preferences_r885.py`(498) + `src/notifier_r885.py`(348) + `src/alert_escalation.py`(236) + `src/incidents.py`(617) + `src/events.py`(436) + `src/risk_ledger.py`(269) + `src/runtime.py`(523) + `src/main.py`(523) = **3450 行**
- 覆盖：**3450/3450（100%）**，全部用 read 工具按行号顺序分段通读；未读：无。
- 基线：`tests/test_prefs_cost_r885.py tests/test_alert_escalation.py tests/test_incidents.py tests/test_risk_ledger.py tests/test_runtime.py` → **148 passed in 3.99s**
- 约束：只写本报告 md/json；临时脚本在 `D:\XHHinfo\tmp`；未改 app/src/ui/tests，未联网调模型，未读 .env/key，未 commit，未删数据。

## 0. 结论摘要

共 **14 条**：P0=**0** / P1=**2** / P2=**12**；分类 BUG 8 / DESIGN 2 / MISSING 4 / SECURITY 0；r883 仍存在 0 条（旧审计未覆盖这些主题）。

最重 3 条：
1. **PREFS-01（P1 MISSING）**：webhook 通知开关存了没人读，`notifier_r885.py` 无任何生产调用，告警只落盘不发送。
2. **PREFS-02（P1 BUG）**：EventStore 已 resolve 的事件无法关闭 incident（适配器固定 lifecycle=active，clear 永远 False）。
3. **PREFS-03（P2 BUG）**：告警 resolved 后复发会覆盖旧 alert（get_alert 旧 id=None）且 alerts 列表重复、计数与 summary 矛盾。

> 直接回答 lead 的关注点：**通知是否真发** → 否，`notify_enabled=true` 也不会有任何外发；`alert_escalation` 只在 replay orchestrator 用 `RecordingNotifier`。**预持久化/默认值** → 通知/升级状态都在内存且未接线；incidents/risk_ledger 的 SQLite 写好了但零调用。**并发/锁** → `preferences.update` 丢更新、`RiskLedger` 跨线程崩/并发版本冲突、`PipelinePool` 全局名额被排队者占用（PREFS-05/06/11）。**事件/账本一致性** → resolved 不能关 incident、resolve 后还能 confirm 且旧处置记录残留、import 计数把复核跳过当导入（PREFS-02/08/09）。**CLI 启动** → `--help`/`versions`/`status` 实测正常，`review-queue` 遇合法非对象 JSON 行崩（PREFS-12）。

## 1. 总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---|
| PREFS-01 | P1 | MISSING | Webhook 通知从未接线：notify_enabled/notify_webhook 只保存、全仓无生产调用，告警实际只落盘不发送 | `src/notifier_r885.py:222-245；src/mainpath_wiring_r884.py:116-144；src/mainpath_orchestrator_r788.py:144,277-285；app/server.py:3731-3739` | 确认 |
| PREFS-02 | P1 | BUG | EventStore 的 review=resolved 无法关闭 incident：适配器固定写 lifecycle="active"，状态机永远看不到 clear | `src/incidents.py:118-125,140,314；src/events.py:26,399-436` | 确认 |
| PREFS-03 | P2 | BUG | 同一 track 的告警 resolved 后再触发：旧 alert 被覆盖丢失，_order 追加同 key → alerts 列表重复且与 summary 计数矛盾 | `src/alert_escalation.py:131-152,166-186,221-226,232-236` | 确认 |
| PREFS-04 | P2 | MISSING | 默认告警通路没有升级/复诵：AlertEscalationManager 只在不可达的 replay orchestrator 里构造，tick 无人调用，状态纯内存 | `src/mainpath_wiring_r884.py:18-21；src/mainpath_orchestrator_r788.py:144,277-285；src/alert_escalation.py:42-61` | 确认 |
| PREFS-05 | P2 | DESIGN | 排队等同项目并发名额时仍占着全局许可 → 其他项目被『全局并发上限』假超时 | `src/runtime.py:188-206,288-302` | 确认 |
| PREFS-06 | P2 | BUG | preferences.update/set 的读-改-写无锁：并发保存会静默丢掉彼此字段 | `src/preferences_r885.py:313-366` | 确认 |
| PREFS-07 | P2 | BUG | 偏好校验对坏输入抛 ValueError/KeyError（非 PreferenceError），/api/preferences 只 catch PreferenceError → 用户输入变 500 | `src/preferences_r885.py:162-179,357-366；app/server.py:4892-4907` | 确认 |
| PREFS-08 | P2 | BUG | 事件 resolve 后还能再 confirm/reject：status 被改写但旧『处置记录』清不掉，详情页同时展示矛盾信息 | `src/events.py:399-436；src/human_review_loop.py:539-561；ui/index.html:3464-3470` | 确认 |
| PREFS-09 | P2 | BUG | import_report/sync_reports 的 imported 计数把被复核保护跳过的行也算成导入成功 | `src/events.py:288-330,332-350` | 确认 |
| PREFS-10 | P2 | MISSING | IncidentService 与 RiskLedger 两套带 SQLite 的持久状态机全仓零生产调用（只在 tests），无 API/UI 入口 | `src/incidents.py:1-22,318-617；src/risk_ledger.py:1-7,64-269` | 确认 |
| PREFS-11 | P2 | BUG | RiskLedger 连接默认 check_same_thread=True 且 put 无锁无事务：换线程就崩，并发 put 会版本冲突 | `src/risk_ledger.py:74-86,153-166,231-256` | 确认 |
| PREFS-12 | P2 | BUG | review-queue 遇到合法 JSON 的非对象行（123、[]、null）直接 AttributeError，整条命令崩 | `src/main.py:153-173` | 确认 |
| PREFS-13 | P2 | DESIGN | human_review gate 有两份实现：preferences 的 apply_human_review_gate / effective_debounce_frames 无生产调用，mainpath 另写一份 → 测试绿但生产走另一条 | `src/preferences_r885.py:381-477；src/mainpath_wiring_r884.py:289,424-447,575-602` | 确认 |
| PREFS-14 | P2 | MISSING | model_policy 偏好没有任何消费者/UI 输入：文档称由调度层解释，实际全仓无人读 | `src/preferences_r885.py:76,182-192；configs/ux_preferences.json 的 _notes.model_policy` | 确认 |

## 2. P1 详情

### PREFS-01 · P1 · MISSING — Webhook 通知从未接线：notify_enabled/notify_webhook 只保存、全仓无生产调用，告警实际只落盘不发送

- **位置**：`src/notifier_r885.py:222-245；src/mainpath_wiring_r884.py:116-144；src/mainpath_orchestrator_r788.py:144,277-285；app/server.py:3731-3739`
- **证据原文**：notifier 的唯一入口 `if prefs.get("notify_enabled") is not True: return _result(status="skipped", ...)` 在 app/src 内没有任何调用方：全仓检索 notifier_r885 只命中自身与 tests/test_prefs_cost_r885.py；`effective_prefs()` 只返回 human_review_enabled / alert_debounce_frames / high_risk_immediate（无 notify_*）；主链注释原文『告警候选仅落盘/展示，pending_human_confirmation；不自动确认，不发送真实通知。』AlertEscalationManager 只在 replay 用的 orchestrator 里被构造，且默认 notifier=RecordingNotifier()。
- **触发条件**：用户通过 /api/preferences 或配置文件设 notify_enabled=true、notify_webhook=https://...，然后走 GUI 上传 /api/analyze 或 CLI analyze 产生告警候选（alert_triggered_this_frame=true）。
- **影响**：不会发出任何 HTTP 请求，也没有失败记录/重试队列；高风险仍只能靠人盯页面。用户按 docs/NOTIFY_r885.md:3『在设置里主动开启并填写 URL 后才会发』配置后仍然收不到，属于空头功能。UI 偏好表单也没有 notify 控件（只有 schema/API 有）。
- **修法**：在真实告警触发点（mainpath alert_triggered 或人工确认后）调用 notifier.notify，payload 只带告警摘要（title/message/risk_type/报告 id，不带密钥、图片、完整证据），用后台队列/线程避免阻塞请求，并把返回 status/host/error 写入告警审计；或删除 notify_* 字段与文档承诺。
- **测试建议**：monkeypatch opener 或本地 http.server：enabled+URL→恰好 1 次 POST 且 body 合规；disabled/空 URL→0 次；走 /api/analyze 产生 alert 后断言有 delivery 结果/审计记录；webhook 失败不影响主分析。
- **信心**：确认｜r883 仍存在：否
- **复现**：全仓 grep：`notifier_r885` 仅 `src/notifier_r885.py` + `tests/test_prefs_cost_r885.py`；`effective_prefs()` 返回键见 mainpath_wiring_r884.py:119-127。

### PREFS-02 · P1 · BUG — EventStore 的 review=resolved 无法关闭 incident：适配器固定写 lifecycle="active"，状态机永远看不到 clear

- **位置**：`src/incidents.py:118-125,140,314；src/events.py:26,399-436`
- **证据原文**：`lifecycle = raw_lifecycle or ("resolved" if raw_status in _RESOLVED_STATUSES else "active")`（incidents.py:118-119）；适配器最后一项写死 `"lifecycle": event.get("lifecycle", "active")`（:314）。EventStore 没有 lifecycle 列，review_event(resolve) 只把 status 改为 resolved。
- **触发条件**：已有同 zone/risk_type/source 的 open incident；调用 store.review_event(event_id,'resolve',...) 后按模块 docstring:14-17 的集成方式 `incidents.observe(event_store_observation(store.get_event(id)))`。
- **影响**：已复现：event status=resolved、适配后 lifecycle=active、clear=False → observe 返回 action=duplicate、incident 仍 open，冷却与复发逻辑都不会执行。『已处置』的事件在事件生命周期里永远关不掉。
- **修法**：`event_store_observation` 不要无条件填 lifecycle='active'：event 有 lifecycle 才传，否则映射 status（resolved→resolved）；或让 `_observation` 在 lifecycle 缺省/active 时也看 raw_status 是否属于 _RESOLVED_STATUSES。
- **测试建议**：import_report→seed incident（source=event_store）→review_event('resolve')→observe(event_store_observation(get_event(id))) 断言 action='resolved'、state='resolved'、cooldown_until 非空；高传感器告警仍不能被视觉 resolved 关闭（现有测试）。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_prefs_repro_r896.py 第1段：`1 event status: resolved has lifecycle key: False` / `1 adapted lifecycle/kind: active visual` / `1 observe review-resolved action: duplicate ... state: open` / `1 clear flag: False`。

## 3. P2 详情

### PREFS-03 · P2 · BUG — 同一 track 的告警 resolved 后再触发：旧 alert 被覆盖丢失，_order 追加同 key → alerts 列表重复且与 summary 计数矛盾

- **位置**：`src/alert_escalation.py:131-152,166-186,221-226,232-236`
- **证据原文**：固定 key=cam::track::risk；复发时 `self._alerts[key] = alert; self._order.append(key)`（:150）；`get_alert` 在 `_alerts.values()` 里按 alert_id 查找（:222）；`alerts` 属性按 `_order` 展开（:226）；`summary()` 却用 `len(self._alerts)`（:235）。
- **触发条件**：ingest_frame(now_s=0) 创建 ALERT-0001 → acknowledge/resolve → 同 camera/track/risk 再次 ingest_frame(now_s=3)。
- **影响**：已复现：get_alert('ALERT-0001') → None（旧告警、ack 人与历史都不可查）；len(alerts)=2 但两条都是 ALERT-0002、summary()['alerts']=1；orchestrator snapshot 的 alert_candidates/alert_summary 会互相矛盾，tick 对同一 alert 遍历两次（checked=2）。
- **修法**：用 alert_id 作为告警主键存全部历史；_order 存 alert_id；按 alert_key 只维护“当前活动 alert”索引；复发保留旧记录。
- **测试建议**：resolve 后复发：旧 alert_id 仍能 get_alert 且状态 resolved；alerts 返回两个不同 id；summary.alerts==len(alerts)==2；tick checked==2 不重复处理同一对象。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_prefs_repro_r896.py 第2段：`alerts ids: ['ALERT-0002','ALERT-0002'] len:2 summary:1 order:['c1::t1::spill','c1::t1::spill']`；另一条实测 `old get_alert: None`。

### PREFS-04 · P2 · MISSING — 默认告警通路没有升级/复诵：AlertEscalationManager 只在不可达的 replay orchestrator 里构造，tick 无人调用，状态纯内存

- **位置**：`src/mainpath_wiring_r884.py:18-21；src/mainpath_orchestrator_r788.py:144,277-285；src/alert_escalation.py:42-61`
- **证据原文**：mainpath_wiring_r884.py:18-21 自述『没接什么：完整 MainpathOrchestrator replay 状态机（… AlertEscalation …）』；全仓 grep AlertEscalationManager 只命中 orchestrator 与 tests；app/server.py 没有 import mainpath_orchestrator_r788；全仓 grep `.tick(` 无对 alert_manager.tick 的调用；manager 的 `_alerts/_order/_audit` 都在实例内存。
- **触发条件**：在 GUI 真实分析（mainpath_wiring）产生 alert 候选后等待 30s/120s，或重启服务。
- **影响**：用户路径上没有首提醒、升级、重复提醒、ack/resolve 的入口与调用；告警状态也没有持久化，重启即丢。告警升级的状态机/审计链测试虽全绿，但产品不可达。
- **修法**：在真实 mainpath 之后接入 manager（含持久化 SQLite/JSON），用后台定时器或按请求懒 tick；提供 ack/resolve API 与页面入口；注入真实 notifier（见 PREFS-01）。
- **测试建议**：端到端：真实分析产生 alert→tick(now+30/120)→有提醒/升级记录→ack→不再提醒→重启后状态仍在；未接入前不应宣称有升级功能。
- **信心**：确认｜r883 仍存在：否
- **复现**：grep 结果：AlertEscalationManager 只有 src/mainpath_orchestrator_r788.py:144 一处实例化；无 alert_manager.tick 调用。

### PREFS-05 · P2 · DESIGN — 排队等同项目并发名额时仍占着全局许可 → 其他项目被『全局并发上限』假超时

- **位置**：`src/runtime.py:188-206,288-302`
- **证据原文**：analyze 先 `_acquire_semaphore(self._global_semaphore, "全局", ...)` 并置 global_acquired=True（:191-194），之后才对 project_semaphore 等待（:202-204）；等待项目名额期间全局 BoundedSemaphore 名额不释放。
- **触发条件**：global_limit=2、project_limit=1、acquire_timeout=0.4：线程 A 在项目 P 分析 1.5s，B 排队等 P 的项目名额；随后 C、D 访问其他项目。
- **影响**：已复现：B 占住第 2 个全局名额等 P；C/D 收到 `PoolTimeoutError: 分析队列繁忙：全局并发上限 2 ... 超时`，而实际只有 A 在分析（其他项目实例为 0）。跨项目排队被一个忙项目拖到超时，违反 global_limit 表示“全局同时分析数”的直觉。
- **修法**：先拿项目名额再拿全局名额（避免占着一种等另一种），或用单个 Condition 统一分配两种配额、等待时不持有名额；至少等待项目名额前释放全局名额。
- **测试建议**：上述多线程时序：A 运行 + B 等同一项目时，另一项目的请求应在 acquire_timeout 内成功（不计全局超时）；同时保持 global_limit 下并发不超过 2 的断言。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_pool_repro_r896.py / audit_pool_repro2_r896.py：`C_wait`、`D_other_project` 均 `PoolTimeoutError ... 全局并发上限 2`，A 正常 ok。

### PREFS-06 · P2 · BUG — preferences.update/set 的读-改-写无锁：并发保存会静默丢掉彼此字段

- **位置**：`src/preferences_r885.py:313-366`
- **证据原文**：update: `current = load(path); current.update(dict(patch)); return save(current, path)`；set 同样 load→改→save。save 用整份 normalized 文档 os.replace，全程无文件锁、版本号或 CAS。
- **触发条件**：两个客户端同时 POST /api/preferences 不同 patch（或一个 set 一个 update）；两线程都在对方 save 前 load 到同一旧文档。
- **影响**：已复现：A 用旧快照设 workers_default=3 并保存，B 用另一个旧快照设 retention_days=30 并保存 → workers_default 又回 8，A 的保存静默丢失。UI 每次提交全部字段，两个标签页同时操作同样会互相回退开关。
- **修法**：对 load-modify-save 加跨线程/跨进程文件锁（锁文件 + 超时）并在锁内重读；或把偏好放 SQLite 用事务；至少 update 应在锁内只合并 patch 而不是拿调用方旧全量文档覆盖。
- **测试建议**：两线程/两进程用 Barrier 对齐后各 update 不同键，最终两键都生效；重复 100 轮无丢失。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_prefs_repro_r896.py 第4段：`4 after two stale saves: 8 30`（workers_default 应为 3）。

### PREFS-07 · P2 · BUG — 偏好校验对坏输入抛 ValueError/KeyError（非 PreferenceError），/api/preferences 只 catch PreferenceError → 用户输入变 500

- **位置**：`src/preferences_r885.py:162-179,357-366；app/server.py:4892-4907`
- **证据原文**：`_as_webhook` 中 `parsed = urlparse(text)` 没有 try/except；update 未知键 `raise KeyError(f"未知偏好项：{', '.join(unknown)}")`；server 的 POST 处理器只有 `except prefs_mod.PreferenceError:`。
- **触发条件**：POST /api/preferences {"notify_webhook":"http://[::1"} 或 {"bogus":1}（API 支持任意 patch 对象）。
- **影响**：实测 `_as_webhook('http://[::1')` → ValueError: Invalid IPv6 URL；`update({'bogus':1})` → KeyError。Flask 未捕获 → 500/HTML，前端只看到通用失败，不知道哪个字段错。正常的参数校验失败应回 400 JSON。
- **修法**：_as_webhook 用 try/except ValueError 包 urlparse 并抛 PreferenceError；update 的未知键改抛 PreferenceError；route 再兜底 catch (PreferenceError, KeyError, ValueError) 回 400 {ok:false,error}。
- **测试建议**：参数化 API 测试：未知键、非法 IPv6、非字符串 webhook、NaN/负数数值 → 400 且 ok:false（不是 500）。
- **信心**：确认｜r883 仍存在：否
- **复现**：实测：`_as_webhook('http://[::1')` → ValueError Invalid IPv6 URL；`update({'bogus':1})` → KeyError '未知偏好项：bogus'。

### PREFS-08 · P2 · BUG — 事件 resolve 后还能再 confirm/reject：status 被改写但旧『处置记录』清不掉，详情页同时展示矛盾信息

- **位置**：`src/events.py:399-436；src/human_review_loop.py:539-561；ui/index.html:3464-3470`
- **证据原文**：review_event 的 UPDATE: `resolution = CASE WHEN ? = 'resolve' THEN ? ELSE resolution END`（:431）→ 非 resolve 动作保留旧值；HumanReviewLoop.submit 对已 resolved 的事件没有状态守卫，直接把 status 写成 confirmed/rejected；UI 详情无条件渲染 `<dt>处置记录</dt><dd>${esc(event.resolution || '—')}</dd>`。
- **触发条件**：先 POST /api/events/<id>/resolve 填『现场已处置』，再对同一事件 POST /api/events/<id>/confirm 或 /reject（UI 操作列没有禁用）。
- **影响**：已复现：status=confirmed，但 resolution 仍为『现场已处置』，复核历史同时有 resolve 与 confirm。审计时终态被随意回退、处置记录与新结论矛盾。
- **修法**：在 EventStore.review_event 与 HumanReviewLoop.submit 加状态机：resolved 后仅允许 undo/重开，不允许 confirm/reject；或非 resolve 动作把 resolution 清空（旧值仍可在 event_reviews 历史查）。
- **测试建议**：resolve→confirm 应报错（或确认后 resolution 为空）；resolve→reject 同理；undo→再 confirm 应成功；检查详情页不展示旧处置记录。
- **信心**：确认｜r883 仍存在：否
- **复现**：实测：`confirmed | 现场已处置 | [('resolve','resolved','现场已处置'),('confirm','confirmed','')]`。

### PREFS-09 · P2 · BUG — import_report/sync_reports 的 imported 计数把被复核保护跳过的行也算成导入成功

- **位置**：`src/events.py:288-330,332-350`
- **证据原文**：UPSERT 带 `WHERE COALESCE(events.reviewer,'')='' AND COALESCE(events.reviewed_at,'')='' AND NOT EXISTS (SELECT 1 FROM event_reviews WHERE event_id = events.event_id)`（:322-326），被过滤的行 0 变化；函数结尾无条件 `return len(rows)`（:330），sync_reports `imported += self.import_report(...)`（:348）。
- **触发条件**：对已复核（reviewer 非空或有 review 行）事件所在的 report 再次 import，例如报告文件 mtime 变了触发 sync_reports；或手工 import_report。
- **影响**：已复现：首次 import=1；review(reject) 后再次 import 仍返回 1，但数据库 0 行变化。调用方/日志会以为这 N 条被导入（即使全部被保护跳过），掩盖未更新的事实。
- **修法**：逐条用 cursor.rowcount 统计真实变化；返回 {seen, inserted, updated, skipped_reviewed} 并让 sync_reports 汇总真实变化；日志/接口分开显示。
- **测试建议**：review 后重导断言 updated=0、skipped_reviewed=N；新增未复核事件仍计 inserted=1；混合场景计数正确。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_prefs_repro_r896.py 第5段：`5 import 1st: 1` / `5 import 2nd after review: 1`。

### PREFS-10 · P2 · MISSING — IncidentService 与 RiskLedger 两套带 SQLite 的持久状态机全仓零生产调用（只在 tests），无 API/UI 入口

- **位置**：`src/incidents.py:1-22,318-617；src/risk_ledger.py:1-7,64-269`
- **证据原文**：全仓 grep `IncidentService|event_store_observation|RiskLedger` 仅命中两文件自身定义 + tests/test_incidents.py、tests/test_risk_ledger.py；app/server.py 无 import；两模块 docstring 自述 integration/prototype 但没有任何调用方。
- **触发条件**：用户在 GUI/CLI 中想查看跨帧事件生命周期（ack/resolve/冷却/复发/升级）或登记/查询风险台账。
- **影响**：功能完全不可达：事件只能逐条复核，跨帧告警不会生成/合并 incident，也没有台账可录可查。测试通过会给维护者『已有此能力』的假象。
- **修法**：若保留：server 加 /api/incidents、/api/ledger 路由和 CLI，报告入库后调用 observe/put；若不做，从产品代码移出实验原型并在文档中标明。
- **测试建议**：端到端：import_report→IncidentService.observe→/api/incidents 可查，ack/resolve 生效；RiskLedger put/get/rollback 经 API 可用；无路径时 health.degraded 为真。
- **信心**：确认｜r883 仍存在：否
- **复现**：Select-String 全仓：IncidentService/event_store_observation/RiskLedger 仅命中自身 + tests（结果见代码审计脚本输出）。

### PREFS-11 · P2 · BUG — RiskLedger 连接默认 check_same_thread=True 且 put 无锁无事务：换线程就崩，并发 put 会版本冲突

- **位置**：`src/risk_ledger.py:74-86,153-166,231-256`
- **证据原文**：`self._db = sqlite3.connect(self._path)`（默认 check_same_thread=True），类里没有 threading.Lock；put 先 `SELECT version ...` 和 `SELECT MAX(version)...` 算版本，再 INSERT history/INSERT OR REPLACE current，其间无 BEGIN IMMEDIATE（:153-166）。
- **触发条件**：在与创建 RiskLedger 的线程不同的线程里调 get/put（Flask 工作线程、线程池）；或两个实例并发对同一 container 调 put。
- **影响**：已实测：跨线程 `get` → ProgrammingError: SQLite objects created in a thread can only be used in that same thread。两实例并发 put 可都算到 version=1 → 后写 IntegrityError（ledger_history PRIMARY KEY(container_id,version)），且 history/current 两条写语句非原子，可能只落一半。
- **修法**：连接加 check_same_thread=False 并用 RLock 包住所有操作，或每次调用新建连接；写路径 BEGIN IMMEDIATE + busy_timeout，并在 IntegrityError 时重试版本计算。
- **测试建议**：线程池并发 20 次 put/get 同一 container 无异常且 version 连续；跨线程 get 可用；两实例并发 put 只有一条成功或重试后版本不冲突。
- **信心**：确认｜r883 仍存在：否
- **复现**：实测创建后在线程里 get('c1') → ProgrammingError（SQLite objects created in a thread can only be used in that same thread）。

### PREFS-12 · P2 · BUG — review-queue 遇到合法 JSON 的非对象行（123、[]、null）直接 AttributeError，整条命令崩

- **位置**：`src/main.py:153-173`
- **证据原文**：`row = json.loads(line)` 只捕获 json.JSONDecodeError（:159-163）；随后 `if args.reason and row.get("reason")`、`print(f"- {row.get('timestamp', '')}...")`（:164-173）没有 isinstance(dict) 守卫。
- **触发条件**：reports/review_queue.jsonl 中混入一行 `123` / `[]` / `null`（手工编辑或旧版本写坏）后运行 `python src/main.py review-queue`。
- **影响**：已复现：先打印『待复核检测共 1 条：』，随后 AttributeError: 'int' object has no attribute 'get'，队列里其他合法记录也看不到。
- **修法**：json.loads 后 `if not isinstance(row, dict): 记 warning 并 continue`；坏行统计带行号输出；或把读取移到 try 中。
- **测试建议**：jsonl 含 1 个对象 + 123 + [] + '{bad' → 正常展示对象并提示坏行数，不抛异常，退出码 0。
- **信心**：确认｜r883 仍存在：否
- **复现**：D:\XHHinfo\tmp\audit_main_queue_repro_r896.py：`待复核检测共 1 条：` 后 `AttributeError: 'int' object has no attribute 'get'`。

### PREFS-13 · P2 · DESIGN — human_review gate 有两份实现：preferences 的 apply_human_review_gate / effective_debounce_frames 无生产调用，mainpath 另写一份 → 测试绿但生产走另一条

- **位置**：`src/preferences_r885.py:381-477；src/mainpath_wiring_r884.py:289,424-447,575-602`
- **证据原文**：全仓 grep `apply_human_review_gate|effective_debounce_frames` 只命中 preferences_r885.py 自身定义/docstring/__all__；mainpath_wiring_r884.py 注释『与 prefs-cost-r885 apply_human_review_gate 对齐』并自己实现 human_review_gate 与 required frames（:424-447,575-602）。
- **触发条件**：任一方改 gate 规则/默认值（例如 human_required 的判定或防抖帧数），只更新或测试 preferences 版本。
- **影响**：两份规则有漂移风险；preferences 的单元测试不能证明主链行为，评审读 prefs 实现会得出错误的安全结论；修一个 bug 可能另一个仍生效。
- **修法**：让 mainpath 调用 preferences 的纯函数（或把公共逻辑抽到一个模块），删除另一份；加契约测试对同一输入断言两份输出一致。
- **测试建议**：参数化表：human_review_required=True/False、review on/off、high_risk_immediate 各组合，prefs API 与 mainpath 实现输出逐字段相等；生产路径 monkeypatch 公共函数验证被调用。
- **信心**：确认｜r883 仍存在：否
- **复现**：grep：两函数只在 src/preferences_r885.py 出现；mainpath_wiring 有同名概念的另一份实现。

### PREFS-14 · P2 · MISSING — model_policy 偏好没有任何消费者/UI 输入：文档称由调度层解释，实际全仓无人读

- **位置**：`src/preferences_r885.py:76,182-192；configs/ux_preferences.json 的 _notes.model_policy`
- **证据原文**：全仓 grep `model_policy` 只命中 src/preferences_r885.py 与 tests/test_prefs_cost_r885.py（feedback_tuning 里没有该键）；ui/index.html 的偏好表单（:1441-1458）没有此控件，server/mainpath/dispatcher 也不读 prefs['model_policy']；configs 的 _notes 却写『由模型调度/角色层解释，例如 auto / cheap / quality』。
- **触发条件**：用户通过 /api/preferences 写 model_policy=cheap/quality，期待调度跟随。
- **影响**：设置静默无效：调度仍由 model_profiles/注册表决定；校验只保证是 ≤64 字符无空白字符串。这条字段在 schema/docs 中给出虚假控制感。
- **修法**：要么把该键接给 dispatcher/roles 作为策略并测试生效，要么从 DEFAULTS/校验/_notes 删除。
- **测试建议**：设置 model_policy 后断言 dispatcher 候选顺序/行为变化；若删除，prefs 校验应报未知键且 UI 不展示。
- **信心**：确认｜r883 仍存在：否
- **复现**：Select-String 全仓 `model_policy`：仅 preferences_r885.py + tests/test_prefs_cost_r885.py（无 app/server、ui、mainpath、dispatcher）。

## 4. 已读行号范围（100% 覆盖）

| 文件 | 行数 | 已读行号 | read 分段 |
|---|---:|---|---|
| `src/preferences_r885.py` | 498 | 1-498 | 1-260, 261-498 |
| `src/notifier_r885.py` | 348 | 1-348 | 1-348 |
| `src/alert_escalation.py` | 236 | 1-236 | 1-236 |
| `src/incidents.py` | 617 | 1-617 | 1-310, 311-617 |
| `src/events.py` | 436 | 1-436 | 1-435, 436 |
| `src/risk_ledger.py` | 269 | 1-269 | 1-269 |
| `src/runtime.py` | 523 | 1-523 | 1-260, 261-523 |
| `src/main.py` | 523 | 1-523 | 1-270, 271-523 |
| **合计** | **3450** | **全部** | — |

未覆盖：无（没有跳行、没有只 grep）。跨文件只读查看了：`src/mainpath_wiring_r884.py:55-144`（偏好读取/生效字段）、`src/mainpath_orchestrator_r788.py:125-346`（AlertEscalation 接入与 tick 缺失）、`src/human_review_loop.py:500-640`（事件复核状态）、`app/server.py:1484-1520,3731-3739,3938-3983,4850-4995`（调用方与守卫）、`ui/index.html:1441-1460,3378-3470,4770-4816`（偏好控件/事件详情）、`docs/NOTIFY_r885.md:1-60`。

## 5. 交叉引用 / 不重复计数

- PIPE-01（audit-pipeline）：默认 GUI 无 camera_id → 防抖永远到不了 2 帧；与 PREFS-01/04 一起构成『告警实际不到人』，不计入本报告计数。
- PIPE-02（audit-pipeline）：CLI main.py analyze 绕过 r884 主链失败兜底；本报告 main.py 未重复计。
- PIPE-03 / PIPE-07（audit-pipeline）：PipelinePool 复用 config.dispatch 串报告、inventory_block 陈旧；属 runtime.py 但已在 pipeline 审计报告计过，本报告不重复。
- CT-01 / CT-02（audit-bench）：max_cost_usd_per_execution 无消费者、未知单价 fail-open；本报告仅确认同为 preferences 无消费者，已在 bench 报告计过，不重复。
- UI1-02（audit-ui1）：retention_days 无运行时消费者；另有 scripts/cleanup_by_prefs_r885.py（默认 dry-run），本报告不重复，建议 lead 按 UI1-02 归口。
- PIPE-08：关闭 review 生成的 record_only 线索回流 queue；属 mainpath_wiring，本报告不重复。
- audit-feedback FB-02：accuracy_optin 的『仅本机』被当外部 LLM 同意；本报告不重复。

## 6. 已核对未报告（防误报）

- notifier_r885：重定向被 _NoRedirectHandler 阻断；错误文本 _redact 去 URL/userinfo/query secret；WeCom/DingTalk 2xx 但 errcode≠0 判 error；disabled 不建 Request。已核对设计正确。
- preferences_r885：_write_atomic 用 mkstemp+fsync+os.replace，.bak 尽力保存，_notes/_disclaimer 等 extras 保留（旧文件合法时）；validate 布尔/NaN/范围检查齐全。
- alert_escalation：审计链 prev_hash 串接 verify_audit 可验；clock regression fail closed；ack 需要人工、resolve 前必须 ack；重试上限；非 alert 帧忽略。
- incidents：SQLite BEGIN IMMEDIATE + active 部分唯一索引 + 锁；高传感器告警不能被视觉 normal clear；冷却后重开新建 id；降级 memory 的 health 明示。以上实现正确（未接线的 MISSING 见 PREFS-10）。
- runtime：冷启动只创建一个实例、factory 异常清理占位、失败实例销毁重建、max_size LRU 淘汰、idle TTL prune 均核对正确（既有 42 个相关测试通过）；PREFS-05 是额外时序缺陷。
- events：uuid5 稳定 event_id 幂等导入、已复核 finding 签名变化时抛错保护、事件审核历史写入同一事务；list_events 的 LIKE 通配符转义正确。
- risk_ledger：ledger_registered_facts 与 visible_image_evidence 分 lane、结论字段拒绝写入证据、过期 prior_usable=False、rollback 追加新版本不丢历史。
- main.py：--help / versions / status 实际启动成功（status 退出码 0）；输出报告路径与 pipeline._save_report 一致；review-queue 的 --reason/--limit 参数正常（除 PREFS-12 坏行）。
- 未发现新的 P0；未发现 r883 已提且仍存在的条目（r883 两份审计未覆盖这些文件/主题）。

## 7. 复现脚本

- `D:\XHHinfo\tmp\audit_prefs_repro_r896.py`
- `D:\XHHinfo\tmp\audit_pool_repro_r896.py`
- `D:\XHHinfo\tmp\audit_pool_repro2_r896.py`
- `D:\XHHinfo\tmp\audit_main_queue_repro_r896.py`

## 8. 快照 sha256

```json
{
  "src/preferences_r885.py": "e8ce34a9d4c061f2cdc4de7623ff5477e058c6ed9ff76f7f87c2ed528eae8989",
  "src/notifier_r885.py": "625d85b7d74dc3bd82f88771897d011b3f7658069b328285ae092ef723af6176",
  "src/alert_escalation.py": "d99cc58cdd98074ad2f95bd289c490b9981e23700a374d6ed396d6abda326ec4",
  "src/incidents.py": "9df38a750cc3b00c643ec3fac59e102481c6fe02697b90c9016e80b4cbb6ecc7",
  "src/events.py": "1011487e44b5e8db2f6a26a32f089d726d956093c9d200a97f286b3ebaf04677",
  "src/risk_ledger.py": "31b14c2eca2f444e1a95de2f4ef335eea9f88324c8ff87ed6c532f3050be5b68",
  "src/runtime.py": "4861d73dcd3850af7435da7790cd1e051b83421c75c201435a78025f830917aa",
  "src/main.py": "9b0327dcdf2808ba90b186daf54c472547c145542ed8a289ce68d7c2e19ca009"
}
```

JSON 版本：`reports/fusion/qa/code_audit_r896_prefs.json`（同内容结构化）。

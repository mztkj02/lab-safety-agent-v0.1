# FIX_PREFS01_r896 — webhook 通知接到真实 alert_triggered

- 修复人：audit-prefs｜日期：2026-12-22（Asia/Shanghai）
- 修改：`src/notifier_r885.py`（+ AsyncNotifier 后台队列）、`src/mainpath_wiring_r884.py`（通知接线/摘要/审计/偏好读取）；新增 `tests/test_fix_prefs01_r896.py`
- 未改 `app/server.py` / `ui/index.html`（audit-bench 独占）；未改 `src/mainpath_orchestrator_r788.py`、`src/preferences_r885.py`；未 commit、未重启、未删数据、未打印 key。
- 原始测试输出：`reports/fusion/qa/fix_prefs01_r896_pytest.txt`
- 依据：`reports/fusion/qa/code_audit_r896_prefs.md` PREFS-01

## 1. 改法

### 1.1 `wt=alert_triggered` 才发，且只有开了偏好才发

`src/mainpath_wiring_r884.py:1089`（wire_analysis 在算出 alert 之后、写 payload["mainpath"] 之前）：

```
_enqueue_alert_notification(alert, payload, prefs, alerts_dir)
```

`_enqueue_alert_notification`（:951）条件：

- `alert["alert_triggered"] is True`（只触发的那一帧；`alert_active` 持续的后续帧不重发；幂等/重复帧本来就不会 trigger）；
- `prefs["notify_enabled"] is True`；
- 有 alert_id 且 alerts_dir 不为 None。

`effective_prefs()` 新增 `notify_enabled` / `notify_webhook`（:129-130）并支持 overrides（:150-152）；未开启时 wire 不做任何通知相关动作，行为与修前一致。

### 1.2 后台单 worker 队列，不阻塞 /api/analyze

`src/notifier_r885.py:345-421` 新增 `AsyncNotifier`：

- 惰性启动 1 个 **daemon** 线程，`queue.Queue(maxsize=100)`；
- `submit()` 用 `put_nowait`，永不等待；队列满 return False（不抛）；
- worker 调 `notify(event, prefs)`（默认 sender），再调 callback；sender 或 callback 抛异常都只吞掉，不杀 worker；
- `wait_idle(timeout)` 等 pending（含 callback 写完审计）归零——供测试和优雅退出使用，不在请求路径里调用；
- `pending` / `dropped` 只读属性。

`mainpath_wiring` 侧 `_notification_queue()`（:848）每次进程只建一个 AsyncNotifier；`wait_for_notifications(timeout)`（:859）导出给测试。

### 1.3 payload 只带摘要

`_notification_summary`（:936-949）只构造：

```
title          固定 "LabScope 告警：待人工确认"
message        "连续 N 帧自动候选达到阈值；风险类型：…。这是待人工确认的告警候选（未自动确认），请人工复核。"
risk_type      逗号拼接的风险类型 str
risk_types     风险类型 list
report_id      报告 id
alert_id       告警 id
```

没有 finding.evidence / findings / bbox / 图片路径 / 完整复核文本 / 任何 prefs 或 URL。`notifier.build_payload` 的 generic 信封只会再包 schema/source/sent_at/title/text/event。

`wire_analysis` 返回的 `preferences` 改为脱敏副本（:1124）：去掉 `notify_webhook`，只留 `notify_webhook_configured` bool；`payload["mainpath"]["preferences"]` 也只加 `notify_enabled` bool，不带 URL。因此 `report.json` 和返回对象里都不会出现 webhook token。

### 1.4 投递结果写告警审计（不写凭据）

回调 `_record_notification_result`（:883-934）在持 `_shared_debounce_lock(state.json)` 的锁内：

1. 向 `<alerts_dir>/notifications.jsonl` 追加一条 `alert-notification-r885-v1` 记录（alert_id/report_id/camera_id/recorded_at/notification）；
2. 重写 `<alerts_dir>/alerts.jsonl` 中 alert_id 相同的记录，加 `"notification": {...}`（临时文件 + fsync + os.replace 原子替换）。

`notification` 只取 notifier 返回的 `ok / status / attempted / reason / http_status / error / format / host`（:867-880），**不写 URL**；`host` 是 `hostname[:port]`，`error` 是 notifier 已 `_redact` 的文本（截 500 字符）。`notifications.jsonl` 中不含 `http://` 或 `token=`。同步写入的在内存 `alert["notification"]` 是 `{"status":"queued","alert_id":...}`；最终结果以后台审计文件为准。

队列满时（`submit` False）：`alert["notification"]` = dropped/notification_queue_full，并同样写一条 notifications.jsonl 审计。

### 1.5 小同步

- `AlertDebouncer` 新建告警记录的 `note` 原文「不发送真实通知」→ 说明“仅用户开启 notify_enabled 后异步发送摘要 webhook”（:757 附近）。模块 docstring 第 4 条同步更新。
- `build_run_record` 的 `alert_brief` 增加 `notification`（同步时为 queued / dropped），让检测级账本也能看到已派发。

## 2. 测试

新增 `tests/test_fix_prefs01_r896.py`（本地 `127.0.0.1` ThreadingHTTPServer mock HTTP，关闭后 `shutdown/server_close`；不联网）：

1. **触发→后台发送→审计**：两帧 auto 才 trigger；第一帧不发；第二帧 wire_analysis 在 mock webhook 故意慢 0.7s 时返回 **< 0.5s** 且 `notification.status=queued`；`wait_for_notifications(5)` 后恰好 1 次 POST；body 的 event 只含摘要 6 键、含/不含预期字段；`alerts.jsonl` 中该条有 `notification.status=sent / ok=True / host=127.0.0.1:<port>`；`notifications.jsonl` 1 条；URL 的 token 不在 POST body、alert 记录、notifications.jsonl 中；第三帧 alert_active 仍 true 但 triggered=false → 不再发第二封。
2. **返回/落盘不带 URL**：`json.dumps(wire_analysis(...))` 无 SECRET/token=；`out["preferences"]` 无 `notify_webhook`、有 `notify_enabled=True`。
3. **disabled**：notify_enabled=false → 两帧 trigger 后 0 次 POST、无 notification 字段、无 notifications.jsonl。
4. **失败路径**：mock HTTP 500 + `{"errcode":500,"errmsg":"boom"}` → 审计 `status=error / ok=False / reason=http_error / http_status=500 / error 含 HTTP 500 / host 正确`，且 token 不在审计中。

命令与结果（原始输出见 `fix_prefs01_r896_pytest.txt`）：

```
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_fix_prefs01_r896.py
  修前（先写测试）: 3 failed, 1 passed in 2.49s
  修后:              4 passed in 3.32s

.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider \
  tests\test_fix_prefs01_r896.py tests\test_wiring_mainpath_r884.py tests\test_debounce_r895.py \
  tests\test_pipeline_fixes_r896.py tests\test_fix_prefs_r896.py tests\test_prefs_cost_r885.py \
  tests\test_mainpath_orchestrator_r788.py
  → 169 passed in 21.05s
py_compile src\notifier_r885.py src\mainpath_wiring_r884.py tests\test_fix_prefs01_r896.py → exit 0
```

改后 sha256 前 12 位：`mainpath_wiring_r884.py b1d7cf825063`（1250 行）、`notifier_r885.py 747073754791`（427 行）、`tests/test_fix_prefs01_r896.py f8b6b3d5c9c7`。

## 3. 残余 / 未做（需其他 owner）

- **app/server.py 文案仍是旧的**（按 lead 范围未改）：`GET /api/alerts` 的 `note` 仍写「…不发送真实通知」（:3944 附近），`api_alerts` docstring 与 analyze 注释同理；需 server owner 改成“仅用户开启 notify_enabled 时异步发送摘要”。`ui/index.html` 的告警横幅也仍可能显示旧文案，且未展示 `notification` 状态（新增字段在 `alerts.jsonl` 和 `/api/alerts` 响应中已被 `recent_alerts()` 原样返回，不需要改接口）。
- **响应里的 alert.notification 是 queued**：后台完成结果只在 `alerts.jsonl` / `notifications.jsonl` 审计中；`report.json` 是同步落盘，不会回写最终 sent/error。需要时由前端/轮询 `/api/alerts` 看 notification。
- **docs/NOTIFY_r885.md** 第 21 行「设置页接好之前…手动 set」现在可通过偏好页/API 配置（设置页仍无 notify 控件，本轮不动 ui）；文档中的推荐 p.set('notify_webhook', …) 仍可用。
- 真实进程退出时 daemon worker 若仍有 pending 通知会丢（设计上的取舍，不阻塞请求）；测试/优雅退出可调 `wait_for_notifications()`。
- 只在 `mainpath_wiring` 的真实告警点接线；离线 `mainpath_orchestrator_r788.AlertEscalationManager` 仍是 mock（PREFS-04 未做）。PREFS-01 审计中其余项（PREFS-04 起）未动。
- 本报告不重复计：169 passed 里已覆盖 `test_wiring_mainpath_r884` 的 server 集成、`test_debounce_r895`、`test_pipeline_fixes_r896`、`test_prefs_cost_r885`。

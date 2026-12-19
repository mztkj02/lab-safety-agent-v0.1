# 告警送达/值班升级状态机原型（r758；shadow/mock only）

- 模块：`src/alert_escalation.py`；测试：`tests/test_alert_escalation.py` **13 passed**；零网络/零真实微信发送（RecordingNotifier仅内存记录）。
- **原型/影子；未接默认pipeline/未接真实通知渠道/无真实值班/SLA阈值未验证；不自动确认finding。**

## 状态机
- 输入：orchestrator帧结果（`alert_triggered_this_frame` / `alert_candidate_after_debounce`）→按 `(camera,track,risk_type)` 去重创建 alert。
- `pending_ack` → 到`first_reminder_s`发reminder→`reminded`；到`escalate_after_s`→`escalated`；reminder总数受`max_reminders`限制；`reminder_interval_s`可配。
- 人工`acknowledge(alert_id, by, note)` → `acknowledged`，停止提醒/升级；`resolve(...)`需先ack → `resolved`；未知/重复操作返回错误。`resolved`后同key再次alert触发新建alert（序号+1）。
- **永不自动确认**：alert/notification均`confirmed=False, confirmed_findings=0, auto_confirm=False, shadow_only=True, wired_into_default_pipeline=False`。
- 时钟回退→fail-closed（`clock_regression_fail_closed`，不发提醒/不接受ack/resolve）；畸形帧不崩；非alert帧忽略。
- mock sender失败：单次通知最多重试`max_send_attempts`（默认3）；失败记`notification_failed`审计事件，后续timick仍可成功；`RecordingNotifier.sent/attempts`可验。
- 哈希链审计：alert_created/dedup_seen/reminder/escalation/manual_ack/manual_resolve/notification_sent/failed；`verify_audit()`检测tamper（prev_hash/record_hash链）。

## 默认参数（仅原型建议，不是SLA验收）
`first_reminder_s=30`、`escalate_after_s=120`、`max_reminders=3`、`reminder_interval_s=first_reminder_s`、`max_send_attempts=3`；均构造时可调并校验范围。

## 测试覆盖（13 passed）
生命周期（pending→reminded→escalated→ack→resolve）、边界t=29/30、t=120提醒+升级、ack后不再发、resolve需ack、去重同key/不同track/不同risk、resolved再发新建、非alert/畸形帧、阈值自定义/边界、max_reminders上限、时钟回退fail-closed、sender失败重试与审计、输入不mutate/永不自动确认、审计链tamper检测、AST确认无网络/微信import、summary计数。

## 限制/下一步
- 仅内存状态/mock通知；**不是真实送达**；未做真实通知渠道签名/重试队列/去重持久化；无真实值班表/轮班升级/电话/IM；SLA阈值未经验证。
- 未接orchestrator默认，需要上层显式调用；下一步：接正式通知渠道+值班表+演练+持久化（见r758 evidence store任务）+与orchestrator/human review queue集成；仍非验收。

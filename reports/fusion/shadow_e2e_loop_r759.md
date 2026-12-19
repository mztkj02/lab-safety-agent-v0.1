# Shadow 端到端闭环回放（r759；合成重复帧接线演示）

- **组件接线/证据链回放，不是真实视频/精度/验收；mock通知，无真实微信/值班/默认接入。**
- 输入：`kimi_normal30_structured_fields_r751.json` commons_006 `reagent_management` 结构化风险候选，**同一候选在 t=0,1,2s 重复3帧**（仅触发2帧防抖），t=10s 放缺证据PPE候选→human_review。

## 1. 帧决策/防抖/账本

| 帧 | t | 帧决策 | alert_candidate | alert_triggered | human_queue | ledger_index |
|---|---:|---|---|---|---|---:|
| e2e-risk-0 | 0.0 | risk_candidate | False | False | False | 0 |
| e2e-risk-1 | 1.0 | risk_candidate | True | True | False | 1 |
| e2e-risk-2 | 2.0 | risk_candidate | True | False | False | 2 |
| e2e-human-0 | 10.0 | human_review | False | False | True | 3 |

- ledger条目=4，verify=True；初始queue=1。

## 2. 持久化/重启/回滚

- store.append_run: ledger added=4 queue added=1 ok=True；二次append幂等=4。
- 重新实例化store：ledger verify=True (n=4)；audit verify=True；queue条数=1。
- 人审状态：in_review→closed（reviewer human-A；queue最终status=closed；confirmed仍False/不自动确认）；mark ops=[True, True]。
- rollback_to(1)：ok=True kept=2 backup存在=True；rollback后verify=True。

## 3. 告警升级（mock）

- 由alert_triggered帧创建：[{'ok': True, 'events': ['created'], 'created': True, 'alert_id': 'ALERT-0001'}]；alert_id=ALERT-0001。
- tick31 events=[('reminder', True)]；tick121 events=[('reminder', True), ('escalation', True)]；ack={'ok': True, 'alert_id': 'ALERT-0001', 'status': 'acknowledged'}；resolve={'ok': True, 'alert_id': 'ALERT-0001', 'status': 'resolved'}；ack后tick200 events=[]。
- alert最终状态在ack前=escalated；notifications_sent=3；mock_only=True；confirmed_findings=0；manager audit verify=True。

## 4. 结论与边界
- 闭环检查={'ok': True, 'no_auto_confirm': True, 'mock_only': True}：orchestrator→持久化→mock提醒/升级→人工ack/resolve→重启verify/人审状态/回滚全部跑通。
- **仅证明组件接线/证据链可持久化可验证；帧是同一结构化候选重复，不是真实视频；mock非真实送达；同dev Kimi AI非人工gold；非独立/非准确率/非验收/非默认。**
- 下一步：真实视频回放/真实检测候选、真实通知与值班演练、人工复核UI、持久化接默认前评审、独立test验收。

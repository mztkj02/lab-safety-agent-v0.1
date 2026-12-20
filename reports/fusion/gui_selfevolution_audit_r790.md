# GUI × 自进化 接线审计与修补（r790，2026-12-20晚）

## 结论（先看）
- GUI确实接了自进化主链：`纠错反馈(/api/feedback)→案例记忆+经验包→策略草案→策略版本(/api/versions)→晋升(/api/promote)`；另有人工复核、试试剂登记、框选纠错、模型设置等DIY入口。
- **查出3个真问题（已修）**：
  1. **统计闸门被绕过（高）**：`promote_strategy`只在`dev_metrics.accepted is False`时拦；GUI反馈即时生成的草案**没有dev_metrics字段**→`accepted`是None→不拦→点“确认并晋升”直接生效，绕过“开发集闸门”。v0.10/v0.11/v0.12/v0.13等也处于无gate/未评测状态却能点“切换到此版本”。
  2. **没有回滚入口（高）**：`self_evolution.rollback_strategy()`（配置+规则库快照一起回退）存在，CLI能用；但server没有`/api/rollback`、GUI没有回滚按钮。只有“切换到此版本”走promote，不还原规则快照。
  3. **版本页看不到闸门/审批人（中）**：`/api/versions`只回版本号；GUI把未评测草案、历史版本都当“草案/历史”给“切换到此版本”；v0.9-rules-fast带后缀，晋升正则也拒绝它（回滚需要）。
- **已修**：
  * `app/server.py`：`/api/promote`现在要求`gate_accepted is True`，否则400明确“未过开发集统计闸门…只是回历史请用回滚”；新增`/api/rollback`（必须reviewer；只允许active/superseded/retired历史生效版本；调rollback_strategy还原规则快照）；`/api/versions`新增`details`（status/gate_accepted/approved_by/can_promote/can_rollback/changes）；新增`_version_meta`/`_current_version`。
  * `src/self_evolution.py`：版本号正则允许`-rules-fast`后缀（否则回滚到v0.9-rules-fast会失败）。
  * `ui/index.html`：反馈提交补填纠错人并传`reviewer`；版本页显示“已过闸门/闸门拒绝/历史版本/未评测+审批人”，仅`can_promote`显示“晋升为当前策略”，历史版本只给“回滚到此版本”；新增`rollback()`调`/api/rollback`（要求确认人）；恢复高危提示原文（修test_gui_high_risk_ppe_r773文案断言）。
- **验证**：`/api/versions` details14项正确；`POST /api/promote v0.10→400`、`v0.13→400`；`/api/rollback v0.10→400`（草案不能回滚）、缺reviewer→400；inline JS `node --check` OK；pytest：evolution/gate/GUI/a11y/high-risk/forecast **72 passed**，reviewloop+mainpath **16 passed**。

## 剩余未接（不是bug，是DIY缺口，下一步）
- **跑开发集统计闸门**没有GUI按钮/接口：现在反馈生成的草案会被正确挡住“不能直接晋升”，但用户要先用CLI/脚本跑dev闸门（写`dev_metrics.accepted=true`）才能晋升；GUI没解释路径→下一步加“运行开发集闸门/查看dev指标”。
- `evolution_v2`难例挖掘+统计闸门、`experience_dataset`经验包导出/下载、`knowledge_base`重建、`continuous_learning`增量导出、`calibration`阈值/置信度校准：**后端有，GUI未暴露**。
- reviewloop新加的`/api/review-loop/feedback`与`/api/events/<id>/review/undo`后端已存在（16 tests过），**GUI还没接撤销按钮/反馈面板**。
- 自进化无单独“自进化”页签：藏在“纠错反馈+策略版本”里；建议顶部值班台加“自进化状态（案例数/待评草案/上次晋升）”。

## GUI控件静态审计（死按钮/空控件）
- 80个`<button|input|select|textarea>` id：**未发现纯死按钮**；`bboxX1..Y2`由数组绑定、`tab-*`由`selectTab`用，非死；动态按钮`promoteInline`/`approveBbox`在渲染后绑定。
- `dutyReviewBtn`→设`eventQueueOnly=true`+`selectTab(events)`→`selectTab`会`loadEvents()`，通。
- 设计上“空/不能点”的场景：离线（`state.live=false`）时下载/反馈/框选/复核会明确提示需后端；未分析时反馈/下载/框选会提示先分析——这是有意的，不是死按钮。
- 工作区存在被限流中断的GUI值班台改造（dutyCockpit/结果摘要/快捷复核等，未commit部分）；JS语法通过、72测试过，但**真浏览器桌面/手机截图复核尚未完成**（下一步）。
- 高危提示文案曾被改成白话导致既有测试断言失败；已恢复含“PPE缺失豁免/才要求PPE全套”的原文。

## 允许用户DIY操作与接线表
| DIY能力 | GUI入口 | 后端 | 状态 |
|---|---|---|---|
| 换模型/API地址/Key/测试连接 | 模型设置 | /api/settings,/api/settings/test | 已接 |
| 高危实验开关（PPE是否计） | 场景分析 | /api/analyze high_risk_experiment | 已接 |
| 试剂/物品登记/删除 | 试剂登记 | /api/inventory GET/POST/DELETE | 已接 |
| 事件复核(确认/驳回/处置) | 事件复核 | /api/events/<id>/review等 | 已接（撤销未接GUI） |
| 框选纠错→确认应用 | 框选纠错 | /api/yolo/corrections | 已接 |
| 纠错反馈→生成草案 | 纠错反馈 | /api/feedback | 已接；现要求填纠错人 |
| 晋升草案 | 策略版本 | /api/promote | 已修：必须gate accepted=true |
| 回滚历史版本 | 策略版本 | /api/rollback（新） | 已修：新接 |
| 运行差分析/消融开关 | 高级设置 | /api/analyze flags | 已接 |
| 导出报告md/json | 报告 | /api/report | 已接 |
| 开发集闸门/阈值/经验包导出 | 无GUI | 后端有(evolution_v2/calibration/experience_dataset) | **未接** |

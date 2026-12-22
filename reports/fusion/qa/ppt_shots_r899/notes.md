# PPT 截图说明（r899）

环境：仓库 HEAD 的 ui/app（含 r19）+ 隔离副本 `D:\XHHinfo\tmp\gui_human_e2e_r897_20261222124854` 的 configs/reports 数据；真 Flask（cwd=副本根），headless Edge 空白临时 profile，CDP，1440×900 PNG。
状态：`/api/status` → `mode=api, source=llm_profile, model=deepseek/deepseek-v4.1-flash, has_api_key=true`；顶栏 pill=`模型 API`；consoleErrors=0、pageErrors=0。
操作：逐页点 tab；「分析报告」初次为空，先从「分析记录」点唯一记录 risk_104 的「打开」，再切报告页截；「模型评测」下拉选了可用档案 R897（默认项是 legacy gpt-4o-mini，标注不可用）。

| 文件 | 标题 | 空白? | 关键文字 |
|---|---|---|---|
| settings_after_fix.png | 模型设置 | 否 | 顶栏 pill「模型 API」；「模型设置」「多模型 / API Key 管理」「选哪个模型？三档参考」 |
| settings_profiles.png（补充） | 模型设置→档案列表 | 否 | 「当前生效（优先）：模型档案 R897 Human E2E CommandCode（deepseek/deepseek-v4.1-flash）· 来源：风险分析档案」；「共 2 个档案 · 启用 2 · 已配 Key 1」；R897 项「Key 已配置 · ***」 |
| benchmark.png | 模型评测 | 否 | 已选 R897 Human E2E CommandCode · 模型 deepseek/deepseek-v4.1-flash · 用途 识别 · 来源 模型档案 ·「可用」；开始评测 |
| records.png | 分析记录 | 否 | 「共 1 条分析记录」；risk_104 / 2026-12-22 20:51:11 / 高风险 2 / api /「风险 10 条（高 2，待复核 8）· 首要：个人防护没穿齐」；打开 |
| events.png | 事件复核 | 否 | 「共 8 条事件，已显示 8 条，待复核队列 8 条」；试剂管理异常·不确定·证据不足；确认成立/驳回误报/改类型 |
| stream.png | 监控流 | 否 | 「监控流接入」；RTSP/RTMP/HLS 输入框；品牌模板 海康威视 Hikvision；测试连接/抓一帧预览/开始采集（1 FPS） |
| report.png | 分析报告 | 否 | 「安全分析报告：risk_104」；模式 api；策略版本 v0.9-rules-fast；模型调用 3 次；风险明细 ppe_missing / high / confirmed |
| inventory.png | 试剂登记 | 否 | 「相容性提醒 4 条（规则推理，不是模型判断）」；丙酮 + 高锰酸钾 高风险；乙醇 + 高锰酸钾 高风险；登记 / 更新 |
| versions.png | 策略版本 | 否 | v0.9-rules-fast「当前生效」审批 pending_api_evaluation；v0.1–v0.13 历史/草案/待验收；晋升 / 回滚按钮 |

说明：八张指定截图均非空白、均为 1440×900。settings 页较长（scrollHeight≈3967），一张屏放不下 pill 与档案列表：settings_after_fix.png 保顶部 pill；另附 settings_profiles.png 滚动到档案区，展示「全部模型档案」两条（顶栏不在该屏内）。
复现脚本与原始诊断：`_capture_r899.mjs`、`_serve_r899.py`、`_diagnostics.json`（同目录）。截图仅用于界面证据，未调用模型。

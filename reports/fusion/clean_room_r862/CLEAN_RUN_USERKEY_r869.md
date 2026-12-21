# 用户自有 Key 干净客户端实跑（clean-run-userkey-r869）

- 执行：`cleanrun-userkey-r869`（子 Agent）；时间：2026-12-21 13:55–14:12（Asia/Shanghai）；正式探针 14:04:17–14:05:47
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`（HEAD `96b4c6a2ffb7ca9fce088d8369022a67b25d5518`，分支 `1218noon`）；**未 commit**
- 本轮端口：**8171**（快照服务）+ CDP **9493**；`8000` 的 lead server（pid 142436）全程未动，收尾仍 200
- 临时副本：`D:\XHHinfo\tmp\clean_run_r869\app`（从 `dist/lab-safety-agent-clean/` 复制，159 文件；已删除）
- 写入范围：本报告、`reports/fusion/clean_room_r862/userkey_r869/`、`work/userkey_cdp_probe_r869.mjs`、`work/scan_userkey_r869.py`
- Key 来源：**User 级环境变量 `ZHIPU_API_KEY`**（49 字符）。只在探针进程内存 / 页面密码框 / 临时副本 `configs/llm_config.json` 出现；**未打印、未写入证据或报告**；收尾先清零、再删副本。

## 0. 结论

**可用（流程级 PASS）。** 干净包（159 文件）复制到全新临时目录，用**用户自己的 ZHIPU key** 走通：
首屏/空态 → 模型设置选「智谱 GLM（glm-4v-flash）」→ 填 key → 测试连接成功 → 保存 → 选样例 `flammable_01` → 真模型分析 70.8 s → 4 条 finding（含 bbox）→ 事件复核确认 1 条 → 账本 1 条哈希记录 → v0.14 待确认草案（current 仍 `v0.9-rules-fast`）→ UI 下载 MD/JSON → 清理。

- 探针 **24/24 检查通过**，15 张截图；浏览器 **0 console error/warning、0 JS exception、0 网络失败、0 HTTP≥400**；服务端日志 **0 Traceback、0 个 4xx/5xx**（58×200 + 1×304，其余为启动提示行）。
- 关键时延：服务就绪 **1.14 s**；测试连接 **0.6 s**（服务端 `/api/settings/test` 325 ms）；保存 **1.2 s**；`/api/analyze` **70.7 s**（报告 `duration_ms=70621`，`model_calls=7`，`frame_count=1`）；整轮探针 **90.5 s**。
- **这不是准确率/效果验收**：n=1、单样例、单模型（glm-4v-flash）。4 条 finding 为 3 uncertain + 1 rejected，**0 confirmed**，1 处冲突；并出现 **同名 risk_type 重复**（见 P2-1）。整体仍 **NO-GO**，所有输出需人工复核。
- **P0 = 0，P1 = 0**；P2 问题见 §5。

## 1. 做法与边界

| 项 | 事实 |
| --- | --- |
| 复制 | `dist/lab-safety-agent-clean` → `D:\XHHinfo\tmp\clean_run_r869\app`；159/159 文件；SHA256 集合与 dist 完全一致；无 `.env`；`configs/llm_config.json` 的 `api_key` 长度 0；`reports/` 只有 `.gitkeep`；`memory/cases.json=[]`、`inventory.items=[]` |
| dist 未污染 | 跑完复核：dist 159 个文件的 SHA256 集合与开跑前一致（`postrun_precleanup.json`）；`dist/lab-safety-agent-clean_r862.zip` 未动 |
| 起服务 | cwd=副本；`D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8171`；先确认 8171 无监听；无 `SAFETY_LLM_*` 环境变量；launcher pid 139788 → 实际 worker 136520；stdout/stderr 分文件落证据；1.14 s 就绪 |
| 浏览器 | Edge headless CDP：`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`（Edg/159.0.4402.55），viewport 1440×1000；Node v24.22.3（DSH bundled）；独立临时 user-data-dir（跑完删除） |
| Key 注入 | 调用方从 User 级环境变量读入**探针进程环境** `ZHIPU_API_KEY`，页面用 `HTMLInputElement` 原生 setter 填入 `#setApiKey`（`type=password`）；未使用 `.env`，未传给 server 进程 |
| 截图 gate | 每张截图前跑 DOM 守卫：key 不在 body.innerText / outerHTML / 任何非 password 字段；持 key 的字段必须 `type=password`。**17 次守卫全部 safe，0 张跳过**；另人工目检 01/04/05/06/08/08b/11/12/13（04/05 为掩码圆点，06 已变「已配置 Key（留空保留）」占位符） |
| 未做 | 真实人工上传图（用 app 自带样例 `flammable_01.png`，同一 `/api/analyze` multipart 链路）、视频/流式、驳回/改类型/回滚/晋升按钮、r868 提示词模板弹窗、框选纠错/bbox 页面、精度评测 |

## 2. 逐步结果表

时间均为 2026-12-21 Asia/Shanghai。`E/` = `reports/fusion/clean_room_r862/userkey_r869/`。

### A. 前置 / 启动

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| A1 | 13:56:55 | 复制 dist → 全新临时目录 | **通过**：159/159，SHA256 一致；无 `.env`；key 长度 0；`reports` 仅 `.gitkeep`；cases `[]`、inventory 0 | `E/preflight.json`、`E/dist_before_sha256.txt`、`E/copy_initial_sha256.txt` |
| A2 | 13:57:22 | 在副本起 8171 服务 | **通过**：**1.14 s** 就绪；`/api/status` → `mode=mock`、`has_api_key=false`、`strategy=v0.9-rules-fast`、`versions=14`；权重缺失 warning 存在；8000 pid 142436 未动 | `E/status_initial.json`、`E/server_pid.txt`、`E/server_stdout.log`、`E/server_stderr.log` |
| A3 | 14:04:17 | 探针启动 | Edge CDP 连上；key 从 User env 读到（仅记录长度/指纹，不记录值） | `E/cdp_probe_result_r869.json`、`E/probe_console.log` |

### B. 首屏 / 空态

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| B1 | 14:04:18 | 打开 `http://127.0.0.1:8171/` | **通过**：`title=场景分析 · LabScope`；`state.live=true`、`eventsLoaded=true`；顶栏「本地服务在线」 | `E/01_first_screen_blank_mock.png` |
| B2 | 14:04:18 | 首屏空态 | **通过**：顶栏「模拟模式」；黄条「未检测到视觉模型…」；demoNotice 可见；「本地权重缺失，已跳过本地 YOLO（仅 VLM）…」新增提示可见（r864） | 同上 |
| B3 | 14:04:18 | 布局/样例 | **通过**：3 个样例按钮、0 破图、无横向溢出（bodyScrollWidth 1425 ≤ innerWidth 1440） | 同上 |
| B4 | 14:04:19 | 事件复核空态 | **通过**：「显示 0 条事件，待复核队列 0 条。」+ 友好说明；queue 0 | `E/02_events_empty_state.png` |
| B5 | 14:04:20 | 策略版本初始 | **通过**：14 个版本；current=`v0.9-rules-fast`（UI 与 API 一致） | `E/03_versions_initial.png`、`E/versions_before.json` |
| B6 | 14:04:20 | 试剂登记空态 | **通过**：0 条 + 友好引导 | `E/cdp_probe_result_r869.json`（step） |

### C. 模型设置：智谱预设 → 用户 key → 测试连接 → 保存

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| C1 | 14:04:21 | 模型设置初始 | **通过**：模式=模拟模式；provider=openai、`https://api.openai.com/v1`、`gpt-4o-mini`、`data_uri`；`#setApiKey` 为 `type=password`、placeholder「请输入 API Key」 | `E/cdp_probe_result_r869.json`（settingsInitial） |
| C2 | 14:04:22 | 选「智谱 GLM」预设（真实 change 事件） | **通过**：`provider=zhipu`、`base_url=https://open.bigmodel.cn/api/paas/v4`、`model=glm-4v-flash`、`image_format=base64`、override=false | 同上（preset） |
| C3 | 14:04:22 | 在 `#setApiKey` 填入用户 key | **通过**：原生 setter+input；inputLen=49、`readSettings().api_key.length=49`、type=password、不回显；截图守卫 safe | `E/04_settings_key_filled.png`（**掩码圆点**） |
| C4 | 14:04:22→23 | 点「测试连接」 | **通过**：**0.6 s** 出现「**连接成功：glm-4v-flash**」；`POST /api/settings/test` 200（325 ms） | `E/05_settings_test_connection.png` |
| C5 | 14:04:23→25 | 点「保存设置」 | **通过**：1.2 s；「设置已保存；环境变量仍优先。…」；`/api/settings` `has_api_key=true, key_source=config`；`/api/status` `mode=api`、`model=glm-4v-flash`、`base_url=bigmodel…`；副本 `configs/llm_config.json`：provider=zhipu、api_key 长度 49、`api_key == supplied`=true、override_env=false | `E/06_settings_saved.png`、`E/settings_after_save.json`、`E/status_after_save.json` |

> 运行环境从「模拟模式」变为「真实模型 API」；顶栏「模型 API」。

### D. 选样例 → 真模型分析 → 结果 / 过程 / 报告 / 下载

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| D1 | 14:04:26 | 选样例「热源操作」`flammable_01.png` | **通过**：`state.file={name:'flammable_01.png', size:1564083}` | `E/07_sample_selected.png` |
| D2 | 14:04:26→14:05:37 | 点「运行分析」（真实 `/api/analyze` multipart） | **通过**：**70.8 s**（`/api/analyze` 70,669 ms；报告 `duration_ms=70621`）；`mode=api`、`analysis_mode=multi_agent`、`strategy_version=v0.9-rules-fast`、`frame_count=1`、`model_calls=7`、`tool_calls=0`、`analysis_errors=[]`、`analysis_failed=false` | `E/08_analysis_result.png`、`E/analysis_report_redacted.json` |
| D3 | 14:05:38 | 结果内容 | **通过**：headline「发现 4 项线索，3 项需要复核」；flags 高风险 0 / 待复核 3；指标 发现风险 4 / 需要复核 3 / 分析用时 70.6 秒；banner「分析已完成，处理 1 帧。结果仍需人工复核。Agent 意见分歧 1 处…」；4 条 finding 详见 §3 | `E/08_analysis_result.png`、`E/08b_result_findings.png` |
| D4 | 14:05:39 | 「分析过程」页 | **通过**：570 字符、3 个 trace 卡片（perception→risk→review/仲裁） | `E/09_trace_tab.png` |
| D5 | 14:05:40 | 「分析报告」页 | **通过**：报告原文 1,284 字符可读 | `E/10_report_tab.png` |
| D6 | 14:05:42 | UI 下载「下载 Markdown 报告」+「下载 JSON 结果」 | **通过**：`Browser.setDownloadBehavior` 落盘；MD **37,726 B**（sha256 `28700c0c…4732b`，**与服务端 session MD 完全相同**）；JSON **82,080 B**（sha256 `9a058b31…18cd9`，解析后与 `state.report` **深度相等**；服务端 session JSON 84,619 B，仅序列化空白差异） | `E/downloads/`、`E/cdp_probe_result_r869.json`（downloads） |

### E. 事件复核

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| E1 | 14:05:43 | 分析后打开「事件复核」 | **通过**：`queue_count=3`（3 条 uncertain：`flammable_near_heat`×2、`reagent_management`×1）；事件总数 4（rejected 的 spill 不在队列）；「显示 3 条事件，待复核队列 3 条。」 | `E/11_events_queue_after_analysis.png` |
| E2 | 14:05:44 | 打开首条 → 复核人 `r869-验收员` → 说明 → 动作「确认事件成立」→ 保存 | **通过**：提示「复核结果已保存。」；事件 `evt_39b2c3297d2a5046bfff6afa` → `status=confirmed, reviewer=r869-验收员, reviewed_at=2026-12-21T14:05:44+08:00`；队列 3→2；`/api/review-loop/feedback` count=1（confirm 1 / effective 1 / undone 0） | `E/11b_event_detail_before_review.png`、`E/12_event_reviewed.png`、`E/event_after_review.json`、`E/feedback_after_review.json` |

> 复核动作是**验收演练**（为验证写回/账本/草案链路），不是对图片的真人安全判定；复核说明已如实写明「非真实人工判定」。被确认的是队列首条、对应 §3 中置信度 0.00 的重复 `flammable_near_heat`（不是 0.49 那条）。

### F. 版本 / 账本 / 副作用

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| F1 | 14:05:47 | 打开「策略版本」 | **通过**：14→**15**；新增 `v0.14`，`status=pending_human_confirmation`；**current 仍 `v0.9-rules-fast`**（未被擅自晋升） | `E/13_versions_after_review.png`、`E/versions_after_review.json` |
| F2 | 14:05:47 | 证据链 / 账本哈希 | **通过**：`feedback.evidence = {ok:true, ledger_records:1, review_mirrors:1, feedback_mirrors:0, errors:[], first_bad_index:null, head_hash:0f28e9de…e1461}`；`ledger.jsonl` 1 条（index 0，prev_hash=64 个 0，record_type=`review_action_mirror_r841`）；自验 `verify_ledger → ok:true, n_records:1, errors:[]`；文件 sha256 `8eb77019…b401f4`（1,549 B）；**head 与 API 一致** | `E/ledger_verify_r869.json`、`E/run_artifacts/review_ledger/*`、`E/feedback_after_review.json` |
| F3 | 14:05:47 | 复核副作用 | **通过**：`cases.total_cases=1`（新增 1 条纠错案例）；`versions=15`；`feedback.count=1`；未自动晋升 | `E/final_status.json`、`E/run_artifacts/cases.json` |
| G1 | 14:05:47 | 报告媒体 / 最新结果 | **通过**：`/api/report/flammable_01/frames` 200（0 帧，单图预期）；`/media` 200 `image/png` 1,564,083 B；`/api/latest` 200（report_id `20261221_140426_812753_flammable_01`）；`/api/report/flammable_01` 200 | `E/cdp_probe_result_r869.json`（reportEndpoints）、`E/final_*.json` |

### H. 收尾

| # | 时间 | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| H1 | 14:10:54 | 停 8171、清零副本 key、删临时副本、查泄漏 | **通过**：仅停 8171（owner 136520 / launcher 139788）；8000 pid 142436 仍监听且 HTTP 200；`configs/llm_config.json` `api_key` 49→0；临时根目录已删除；无残留 msedge（匹配 temp root 0 个）；evidence/dist 扫描 0 key 命中 | `E/key_zeroed_state.json`、`E/cleanup_actions.json`、`E/leak_scan_afterzero.json`、`E/leak_scan_postcleanup.json` |

## 3. 分析结果详情（glm-4v-flash，flammable_01）

报告 ID：`20261221_140426_812753_flammable_01`；`generated_at` 14:05:37。

`summary`：`total=4, effective=3, by_status={uncertain:3, rejected:1}, by_severity={uncertain:4}, high_risk=0, needs_human_review=1, pending_review=3, conflict_count=1, analysis_failed=false, analysis_error_count=0`。

| # | risk_type | severity / status | conf | needs_human_review | rule_id | bbox | location | evidence（原文） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `flammable_near_heat` | uncertain / uncertain | 0.49 | false | RR-FLAMMABLE-HEAT-001 | `[250,350,450,550]` | 右下角 | 具备热源与候选物品的关系线索，但关键事实不足 |
| 2 | `reagent_management` | uncertain / uncertain | 0.49 | false | RR-REAGENT-LABEL-001 | `[250,350,450,550]` | 右下角 | 标签状态未知，且没有可见 GHS/可读标签证据 |
| 3 | `flammable_near_heat` | uncertain / uncertain | 0.00 | false | RR-FLAMMABLE-HEAT-001 | `[]` | 未知 | 具备热源与候选物品的关系线索，但关键事实不足 |
| 4 | `spill_or_obstruction` | uncertain / **rejected** | 0.00 | true | RR-SPILL-OBSTRUCTION-001 | `[]` | chemistry_lab | 该物品明确不构成通道阻塞 |

- **冲突 1 处**：`spill_or_obstruction` — 风险分析 Agent 判 `uncertain`，证据复核 Agent 判 `rejected` → 仲裁「采纳复核意见，判定为误报，交人工确认」，`needs_human_review=true`；该条不在待复核队列。
- **bbox**：finding 有 `bbox` 字段（不是 `bbox_xyxy`）；#1/#2 为 `[250,350,450,550]`（同一右下角候选物），#3/#4 为 `[]`（0 置信度/被驳回）。未在结果卡逐条渲染 bbox（事件详情页有「bbox」行，截图 12 显示「—」）；**框选纠错/bbox 页面本轮未走查**。
- 待复核队列 3 条 = #1、#2、#3（`uncertain`）；`queue_count=3` 与 `summary.pending_review=3`、结果卡「待复核 3」、headline「3 项需要复核」一致。
- `summary.needs_human_review=1` 是 r864 明确的「逐条优先复核标记」口径（仅 #4 为 true），**不再当队列数**；两者并存需读文档（见 P2-3）。
- 观察：轨迹「分析用时 70.6 秒」；UI 指标里的「需要复核 3」对应 `pending_review`（不是 `model_calls`）；`model_calls=7`、`tool_calls=0`。

## 4. 耗时

| 项 | 耗时 | 来源 |
| --- | --- | --- |
| 副本 → 服务就绪 | **1.14 s** | Start-Process → 首次 `/api/status` 200（13:57:22） |
| 探针全程 | **90.5 s**（14:04:16.6→14:05:47.1） | `cdp_probe_result_r869.json` `total_s` |
| 首屏 live | 1.9 s（probe t+0.0→1.9） | probe timeline |
| 测试连接 | 点击→提示 **0.6 s**（613 ms；POST 325 ms） | `testConnection` |
| 保存设置 | 点击→提示 **1.2 s**（1232 ms；POST 15 ms） | `afterSettings.saveMs` |
| 真实分析 | **70.8 s** 墙钟（POST 70,669 ms；报告 70,621 ms） | `analysisElapsed_s`、apiCalls |
| 下载 MD+JSON | ~3.5 s（14:05:39→42） | timeline |
| 复核 + 版本 + 账本 | ~4 s（14:05:43→47） | steps |
| 全流程（含 13:57:22 起服务到 14:05:47 收尾） | ~8 分 25 秒 | 含人工/脚本步骤 |
| 清理 | 14:10:54 | `cleanup_actions.json` |

浏览器侧其他 API（完整 25 条在 `cdp_probe_result_r869.json → apiCalls`）：`/api/gateway_status` 2,611 ms、`/api/ai_overview` 9–11 ms、`/api/settings` 9–11 ms、`/api/versions` 6–12 ms、`/api/events/review-queue` 4–9 ms、`/api/events/<id>/confirm` 19 ms。全部 200。

## 5. 问题项

### P0（阻断）— 无
### P1（严重）— 无

### P2（轻 / 结果质量与文案）

1. **P2-1 重复 risk_type：`flammable_near_heat` 出现 2 条（#1 conf 0.49 有 bbox；#3 conf 0.00 无 bbox、位置未知），证据文本相同。**
   - 结果：「发现 4 项线索」实际只有 3 类风险；待复核队列 3 条里 2 条同名；首条被确认的是 0.00 置信度那条（#3，`reviewed_at 14:05:44`），用户容易误以为确认了 0.49 那条。
   - 可能来源：感知层同时给出「玻璃瓶（identity uncertain）」和「可能存在易燃物质（placeholder，confidence 0.0）」，规则链各自生成 finding 后未去重；与 `strategy_current.json` 提示词「同一 risk_type 只输出一次」不符。**未修源码**。
   - 建议：上游按 `risk_type` 去重/保留最高置信度一条，或过滤 0 置信度占位 finding；或在 UI 标注重复。
2. **P2-2 保存成功提示有误导**：无任何 `SAFETY_LLM_*` 环境变量时，保存后仍提示「设置已保存；**环境变量仍优先**。如需此页接管，请勾选“允许此页配置覆盖环境变量”后重新保存。」但实际已生效（`mode=api`、`key_source=config`，运行环境显示「真实模型 API」、分析真实调用成功）。建议按是否存在环境变量分支文案，或改成中性提示。
3. **P2-3（口径说明，非缺陷）**：`summary.needs_human_review=1` 与 `summary.pending_review=3` 并存；UI/headline 已按 r864 使用 `pending_review`（与队列 3 一致），但直接读 JSON/导出结果的用户可能把 `needs_human_review` 误当队列数；建议文档/字段注释更醒目。
4. **P2-4（上游旧状态）**：策略版本页 `v0.13` 仍显示「待人工验收（agent_iteration_20261218）」，与新 `v0.14 待人工验收` 并存，而 current 是 `v0.9-rules-fast`（审批 `pending_api_evaluation`）。当前生效/新草案均正确，仅历史状态易困惑（r862 K6 已知未改）。
5. **P2-5（限制，非缺陷）**：干净包不含 `.pt` 权重（本地 YOLO/化学相检测跳过）；页面、`/api/status`、`/api/gateway_status` 已明确提示（r864 修复可见），主链路只走 VLM+规则。`/api/fusion_sources` 的缓存缺失状态本轮未走查（仅接口存在）。
6. **P2-6（观察）**：UI 导出的 JSON 82,080 B 与服务端 session JSON 84,619 B 字节数不同，但解析后与 `state.report` 深度相等（序列化空白差异），MD 与服务端 MD 完全一致；不是内容不一致。

### 未验证 / 边界（不计问题）
- 仅 1 张样例、1 次真实调用、1 个模型（glm-4v-flash）；模型非确定性，换图/换模型结果可能不同。**不可由本轮推出准确率或安全可信结论**（整体仍 NO-GO）。
- 未走查：真实上传（拖拽/文件选择）、视频/流式、bbox 框选页面、驳回/改类型/回滚/晋升、r868 提示词模板、模型网关/融合来源 UI 弹窗、重启后持久化复访。
- 本轮复核为验收演练（确认了 1 条），不是人工安全结论。

## 6. 清理与密钥扫描

- **先清零再删除**：停 8171 → `configs/llm_config.json` `api_key` **49 → 0**（`E/key_zeroed_state.json`）→ 删整个 `D:\XHHinfo\tmp\clean_run_r869`（含 app 与 edge 调试文件）→ 确认 8171 无监听、无匹配 temp root 的 msedge。
- **8000 未动**：收尾 `8000` 仍由 pid **142436** 监听，`GET /api/status` = 200。
- 扫描器 `work/scan_userkey_r869.py`（不打印 key/匹配内容，只报计数与路径）：
  - 清理前：evidence 67 文件 → key 0、`sk-` 0、前缀 token 0；dist 159 文件 → 0/0/0；临时 app 208 文件 → **key 1（仅 `configs/llm_config.json`，符合预期）**、`sk-` 0、前缀 token 1（同一 key）。
  - 清零后：evidence / dist / 临时 app 全部 0/0/0（`E/leak_scan_afterzero.json`）。
  - 最终：evidence（含本报告引用之外的所有产物）+ 报告 + 复跑脚本 → 全部 0/0/0（`E/leak_scan_postcleanup.json`）。
- 备注：首版 `sk-` 正则误把 `risk-evidence…` / `risk-policy…` 当命中；已改为非字母数字边界，重扫为 0（`.py`/`autonomous_risk_orchestrator` 等处的 `risk-` 不是密钥）。
- 截图：`04/05` 中 key 为掩码圆点，`06` 只有「已配置 Key（留空保留）」占位符；所有截图前 DOM 守卫 safe（17/17），未保存任何显示明文的截图。
- Key 来源 User env；未写入报告的正文或代码；证据中仅 `keyMeta.length`/`sha256_8` 指纹（不可反推）。

## 7. 证据清单（`reports/fusion/clean_room_r862/userkey_r869/`）

全量 **74 个文件**（`evidence_manifest.json` 列 73 条 + 清单自身；合计约 3.21 MB，含 sha256）见 `evidence_manifest.json`。要点：

- **截图 15 张（1440×1000）**：`01_first_screen_blank_mock.png`、`02_events_empty_state.png`、`03_versions_initial.png`、`04_settings_key_filled.png`（掩码）、`05_settings_test_connection.png`（连接成功）、`06_settings_saved.png`（已保存/真实模型 API）、`07_sample_selected.png`、`08_analysis_result.png`、`08b_result_findings.png`、`09_trace_tab.png`、`10_report_tab.png`、`11_events_queue_after_analysis.png`、`11b_event_detail_before_review.png`、`12_event_reviewed.png`、`13_versions_after_review.png`
- **探针/机读**：`cdp_probe_result_r869.json`（24 步、24 检查、24 条 apiCalls、17 条 keyGuards、时间线、下载、账本、artifacts）、`analysis_report_redacted.json`、`probe_console.log`
- **启动/快照**：`preflight.json`、`status_initial.json`、`settings_initial.json`、`events_initial.json`、`versions_initial.json`、`versions_before.json`、`settings_after_save.json`、`status_after_save.json`、`event_after_review.json`、`feedback_after_review.json`、`review_queue_after_review.json`、`versions_after_review.json`、`final_*.json`（status/settings/events/review_queue/feedback/versions/latest/report/inventory/ai_overview）、`final_api_snapshots_index.json`
- **日志**：`server_stderr.log`（66 行；58×200、1×304、其余启动提示；Traceback=0、5xx=0）、`server_stdout.log`、`server_pid.txt`
- **导出**：`downloads/20261221_140426_812753_flammable_01_report.md|.json`
- **运行产物（redacted）**：`run_artifacts/sessions/20261221_140426_812753_flammable_01/*.json|.md`、`run_artifacts/review_ledger/{ledger.jsonl,bindings.json,store_audit.jsonl,human_review_*.jsonl}`、`run_artifacts/cases.json`、`lab_inventory.json`、`strategy_v0.14.json`、`tool_calls.jsonl`、`llm_config_redacted.json`、`run_artifacts_manifest.json`
- **完整性/清理/扫描**：`dist_before_sha256.txt`、`copy_initial_sha256.txt`、`postrun_precleanup.json`、`ledger_verify_r869.json`、`key_zeroed_state.json`、`cleanup_actions.json`、`leak_scan_precleanup.json`、`leak_scan_afterzero.json`、`leak_scan_postcleanup.json`、`evidence_manifest.json`
- **探针自调试（非应用问题）**：`probe_debug_attempts/`（见附录 A）

## 8. 复跑方法（不碰 8000 / dist）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$root='D:\XHHinfo\tmp\clean_run_r869'; New-Item -ItemType Directory -Force $root | Out-Null
Copy-Item -Recurse 'dist\lab-safety-agent-clean' "$root\app"
$py='.venv\Scripts\python.exe'; $so='reports\fusion\clean_room_r862\userkey_r869\server_stdout.log'; $se='reports\fusion\clean_room_r862\userkey_r869\server_stderr.log'
$p=Start-Process -FilePath (Resolve-Path $py) -ArgumentList 'src\main.py','serve','--host','127.0.0.1','--port','8171' -WorkingDirectory "$root\app" -RedirectStandardOutput (Join-Path (Get-Location) $so) -RedirectStandardError (Join-Path (Get-Location) $se) -WindowStyle Hidden -PassThru
$env:ZHIPU_API_KEY=[Environment]::GetEnvironmentVariable('ZHIPU_API_KEY','User')   # 只在进程环境里，不打印
$node='C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
& $node 'reports\fusion\clean_room_r862\work\userkey_cdp_probe_r869.mjs' 'http://127.0.0.1:8171/' (Resolve-Path 'reports\fusion\clean_room_r862\userkey_r869').Path "$root\app" flammable_01
# 收尾：停 8171 → 清零副本 api_key → 删 $root → 跑 scan_userkey_r869.py 两次
```
- 探针固定 CDP 端口 9493；`ZHIPU_API_KEY` 必须已在**进程环境**（上面从 User env 读入）；探针自清 Edge profile、自动关 Edge。
- 探针会在同目录覆盖上一次截图/结果（含 keyMeta 指纹）；每次真实运行会消耗 1 次测试连接 + 1 次 7-call 视觉分析。

## 附录 A：探针自调试（非应用问题）

- **attempt1**（`probe_debug_attempts/attempt1_cdp_portfail.*`）：用 `net.listen(0)` 取临时端口 60005；**0.1 s** 报 `Edge CDP endpoint not ready`。
- **attempt2**（`probe_debug_attempts/attempt2_cdp_waitfor_bug.*`）：改固定 9493；仍 **0.1 s** 失败。
- **根因**：探针自身的 `waitFor` 写成了 `await delay`（`delay` 是数字）而不是 `await sleep(delay)`，100 次等待瞬间走完；与 App 无关。改为 `await sleep(delay)` 后，第 3 次 90.5 s 跑通（手动用同一 Edge/9493 启动 CDP 亦正常）。两次失败都停在 CDP 连接前，未进入页面、未写 key、未动服务端状态。
- 另：preflight 的 `dist_before_sha256.txt` 由 PowerShell 5.1 `Set-Content -Encoding utf8` 写出带 BOM；比较时按 `utf-8-sig` 解码、路径统一 `/` 后，159/159 哈希一致（排序不同导致列表顺序不同，集合相等）。`postrun_precleanup.json` 已记录该结论。

## 9. 建议下一步（给 lead）

1. 可以把本轮当作「**用户自带 key 的干净客户端可跑通**」的证据交付；**不可**说识别准确/安全可信（n=1、全 uncertain/rejected、重复 finding）。
2. 若要修 P2-1/P2-2，建议上游另开小修并回归（本子 Agent 未改源码）；修后再跑一次本探针即可对照（约 2 分钟）。
3. 交付话术：需要用户自备 key（或在本机设置页粘贴；key 只落本机 `configs/llm_config.json`）；无 key 是 mock；无权重→只走 VLM，页面有提示；结果必须人工复核。

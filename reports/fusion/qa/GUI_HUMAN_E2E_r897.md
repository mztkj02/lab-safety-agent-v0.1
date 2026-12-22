# GUI_HUMAN_E2E_r897 — 空白 Edge + 人类 CDP Input + 真实 API Key 真调模型

**结论：通过。** 最终一轮 **39/39 断言通过**，12 张 1440×900 截图，`page_errors=0`、`console_errors=0`、`log_errors=0`。从**全新 mkdtemp 的 Edge profile**开始，用 **CDP Input 的鼠标/键盘**完成「模型设置 → 添加 CommandCode 档案 → 填真实 Key → 保存并测试 → 场景分析 → 鼠标点上传 → 鼠标点运行 → 真模型返回 → 结果渲染」整条链路。真实模型为 `deepseek/deepseek-v4.1-flash`，分析 3 次模型调用、**23,314 tokens**、点击到结果 DOM **101.0 秒**。没有伪造、没有 mock、没有 `.click()`；`Api Key` 未进报告/日志/截图明文。

- 执行时间：**2026-12-22 20:48:54 – 20:51:16 Asia/Shanghai**（`started_at 2026-12-22T12:48:54.189Z`，`duration_ms=142471`）。
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch **1221night**，运行快照 HEAD **33b4b03**（`r17 closure + full pytest: 4397 passed / 2 skipped`；`git log --oneline -2` 记于 JSON `source_snapshot`）。
- 本轮未改 `src/ app/ ui/ tests/`，只新增 `scripts/gui_human_e2e_r897.mjs`、`reports/fusion/qa/GUI_HUMAN_E2E_r897.*`、截图目录与第一轮存档；`ui/index.html` 489,173 B / sha256 `0f6fdede…`，`app/server.py` 437,549 B / sha256 `f609e917…`（完整哈希在 JSON）。
- 运行方式：内置 Node **v24.22.3**，`node scripts/gui_human_e2e_r897.mjs`（无 npm 依赖；原生 WebSocket CDP）。
- 全部交互：11 次 `Input.dispatchMouseEvent` 鼠标动作（move→press→release）+ 5 次 `Input.dispatchKeyEvent` / `Input.insertText` 键盘动作。`Runtime.evaluate` 在脚本里只读 DOM/取 rect/断言，**没有 `.click()`、`.value=`、`dispatchEvent`**（脚本中相关模式为 0 处命中）。
- 全程**未跑 pytest**（按 lead 要求）。

## 1. 环境与隔离

| 项 | 实际值 |
|---|---|
| Flask | 临时副本 `src/main.py serve --host 127.0.0.1 --port 53821`，真 HTTP `http://127.0.0.1:53821/` → 200，首页 489,173 B，含 `#runBtn/#tab-settings/#tab-result` |
| 隔离根 | `D:\XHHinfo\tmp\gui_human_e2e_r897_20261222124854` |
| 复制的目录 | `app, src, ui, configs, rules, prompts, knowledge, config, versions, memory, runs, scripts` |
| reports | 只建空目录 `reports/sessions, reports/uploads, reports/logs`（没有复制真仓库的报告） |
| `.env` | **0 字节**、空文件 |
| 副本 LLM key | `configs/llm_config.json` / `configs/llm_profiles.json` / `configs/model_registry.json` 清空所有 `api_key*` 字段（实际清到的非空字段均为 0 个），清后非空 key 字段 **0**；服务已启动时 Node 读 `/api/profiles` 只有 1 个「默认模型（迁移自模型设置）」，`has_key=false`，可用带 key 的 risk 档案 **0** |
| 服务端 env | 启动 Flask 的 env 里 `COMMANDCODE_API_KEY` 不存在；另把名称含 `API_KEY/TOKEN/SECRET/PASSWORD` 的 env 项从子进程剔除（本机进程本就没有这些项，列表为空） |
| 浏览器 | `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`，`--headless=new`，`--remote-debugging-port=0`，CDP `/json/version` → **Edg/159.0.4402.55** |
| 客户端 profile | `fs.mkdtempSync(os.tmpdir()/labscope-human-e2e-r897-*)` → `C:\Users\25486\AppData\Local\Temp\labscope-human-e2e-r897-ypkfmx`（启动前不存在） |
| 视口 | `Emulation.setDeviceMetricsOverride 1440×900 @1×` → `innerWidth=1440, innerHeight=900, scrollWidth=1425` |
| 上传样本 | `data/benchmark56/images/risk_104.jpg`（**10,818 B**，sha256 `e3c3ebd1…`）复制进临时副本 `samples/risk_104.jpg` |

**空白证明**（JSON `browser`）：

- 启动时是新 `mkdtemp` 的 profile，之前无 cookie/localStorage/缓存；
- 导航前 `Network.getAllCookies` → **cookies 0**；
- `about:blank` 时读 localStorage 得到 Access is denied（不透明源，符合预期）；
- 首次 `Page.navigate` 到首页后：`navType=navigate`，`localStorage` 的键数组为 **[]**，`sessionStorage.length=0`，`document.cookie=""`，标题「场景分析 · LabScope」。之后页面显示的「模拟模式」是**添加模型前**的初始状态（见 §5 观察）。

## 2. 人类输入链路（逐步）

1. 鼠标点 `#tab-settings`（`click tab-settings`）→ `#panel-settings` 可见；截图 `02`。
2. 鼠标点 `#profilesAddToggle`（`click profilesAddToggle`）→ `#profileFormWrap` 显示；截图 `03`。
3. 鼠标点 `#profilePreset` 原生 select → 键盘 `ArrowDown, ArrowDown, Enter` → value `zhipu → commandcode`；change 后自动带出：provider `commandcode`、base_url `https://api.commandcode.ai/provider/v1`、model `deepseek/deepseek-v4.1-flash`、protocol `openai`（`preset_applied_commandcode_fields` 通过）；截图 `04`。
4. 鼠标点 `#profileName` → Ctrl+A（`Input.dispatchKeyEvent`，modifiers=Ctrl）→ `Input.insertText` 输入 `R897 Human E2E CommandCode`；回读值一致。
5. 鼠标点 `#profileApiKey` → Ctrl+A → `Input.insertText` 输入真实 Key（只从 Windows **User 级**环境变量 `COMMANDCODE_API_KEY` 读入内存，长度 93）；回读 `type=password`、`value.length=93`，JSON 只记录长度；截图 `05`（密码框显示点，不是明文）；
6. 鼠标点 `#profileSaveTest` → 网络 `POST /api/profiles` → **201**，再 `POST /api/profiles/p_8434d8354216/test` → **200**；`#profilesMsg` 显示 **「连接成功 · 1937 ms · deepseek/deepseek-v4.1-flash / openai」**；截图 `06`。
7. 鼠标点 `#tab-result` → 面板可见；`Page.setInterceptFileChooserDialog(enabled=true)`；鼠标点 `#dropzone` → 收到 `Page.fileChooserOpened {mode:"selectSingle", backendNodeId}` → `DOM.setFileInputFiles({backendNodeId, files:[临时副本\samples\risk_104.jpg]})` → `state.file={name:"risk_104.jpg", size:10818, type:"image/jpeg"}`，`#runBtn.disabled=false`；截图 `08`。
8. 鼠标点 `#runBtn` → `POST /api/analyze` → **200**，等响应；每 1s 只读轮询 `state.report`/DOM（最长 660s）；约 100 秒后 `#resultSummary.hidden=false`；截图 `09` 进行中、`10` 结果。
9. 结果出现后鼠标点 `#resultLinks [data-go="trace"]`（「查看分析过程」）→ `#thinkingBox` 可见，中心文字含 `deepseek/deepseek-v4.1-flash` 与 `profile_p_8434d8354216`；截图 `11`；再鼠标点回 `#tab-result`，截图 `12`。

截图与鼠标/键盘动作时间戳记在 JSON 的 `screenshots`、`mouse_actions`、`keyboard_actions`、`steps` 中。

## 3. 真 API 调用证据（不是 mock）

**模型档案**：`p_8434d8354216`，name `R897 Human E2E CommandCode`，provider `commandcode`，base_url `https://api.commandcode.ai/provider/v1`，model `deepseek/deepseek-v4.1-flash`，protocol `openai`，tasks `recognition:true, risk:true, orchestrator:false`，enabled true，`has_key:true`，masked `***`。保存返回 `201/ok:true`、`warnings:[]`。

**保存并测试（真调一次模型）**：`POST /api/profiles/p_8434d8354216/test` → HTTP 200，body
`{"ok":true,"latency_ms":1937,"model":"deepseek/deepseek-v4.1-flash","protocol":"openai","profile_id":"p_8434d8354216"}`。
页面同时显示「连接成功 · 1937 ms · …」；从鼠标点击到消息渲染 2,593 ms。

**分析（真调 3 次模型）**：`POST /api/analyze` → HTTP 200，`ok=true`，`mode="api"`，`analysis_failed=false`，`analysis_errors=[]`，`report_id=20261222_204930_775955_risk_104`（隔离副本内 `reports/sessions/20261222_204930_775955_risk_104/risk_104_report.json` 已落盘）。

| 项 | 值 |
|---|---|
| 点击 `#runBtn` → 响应体到达 | 2026-12-22T12:49:30.956Z → 12:51:11.157Z（约 **100,201 ms**） |
| 点击 → 结果 DOM 可见 | **101,011 ms**（`timings.analyze_click_to_result_dom_ms`） |
| 响应 `duration_ms` | **100,247** |
| routing.model_used | **deepseek/deepseek-v4.1-flash**（configured_model=gpt-4o-mini 是旧单模型 settings 的展示值；实际候选/成功为 profile） |
| routing 候选 | `candidate_order=["profile_p_8434d8354216"]` |
| 调用 | calls **3**，attempts_total 3，failed_calls 0，fallback_used false，total_latency_s 99.0316 |
| 每次调用（config.dispatch.usage_log） | `lab_inventory` 1,321+6,359=**7,680**（35.45 s）；`perception_combined` 8,318+6,398=**14,716**（58.68 s）；`perception_obstruction` 385+533=**918**（4.90 s） |
| usage 合计 | prompt **10,024** + completion **13,290** = **23,314 tokens**；calls_with_usage 3，calls_without_usage 0 |
| 估算花费 | `est_cost_usd=0.0126368`（USD，est. 非账单）；cost_complete true、ledger_written true、unknown_price_calls 0；3 条 cost record 全为 deepseek/deepseek-v4.1-flash |
| 结果 | **findings 11**（by_severity: high 2 / medium 3 / uncertain 6；by_status: confirmed 5 / rejected 1 / uncertain 5）；`summary.high_risk=2`、`pending_review=8`、decision=`human_review_required` |
| 页面结论 | headline **「发现 2 项高风险，请优先处理」**；`resultFlags` 高风险 2 / 待复核 8 / 需人工复核；结果 banner 直接显示「模型 deepseek/deepseek-v4.1-flash · 策略 auto · 尝试 3 次 · 3 次调用」；`risks` 卡片渲染出「个人防护没穿齐（高风险）×2、试剂管理…」等；截图 10/11 |
| 分析过程面板 | 路由摘要「模型 deepseek/deepseek-v4.1-flash · 策略 auto · 尝试 3 次 · 3 次调用」；候选 `profile_p_8434d8354216`；3 行 call_log 耗时 35.45 / 58.68 / 4.90 s，均 ok、未降级 |

`analysis_failed=false` 且 `analysis_errors=[]`；`analysis_not_mock_real_model`、`model_used_is_deepseek_v41_flash`、`usage_tokens_positive`、`model_usage_log_has_tokens`、`cost_records_all_deepseek_v41_flash` 均通过。这证明这次不是「未配置 Key 的 mock」而是真实 API 返回。

## 4. 断言（最终轮 39/39）

JSON `checks[]` 中有每条的名称、ok、detail；按主题：

| 主题 | 断言 |
|---|---|
| 前置/隔离 | `user_env_key_length_93`、`isolated_copy_created`、`isolated_env_empty`、`isolated_llm_config_key_empty`、`isolated_llm_profiles_key_empty`、`flask_real_http_200`、`pre_profiles_have_no_usable_key` |
| 空白客户端 | `fresh_profile_cookies_empty_before_nav`、`blank_client_fresh_nav_no_prior_storage` |
| 模型设置与人类输入 | `preset_selected_commandcode_via_keyboard`、`preset_applied_commandcode_fields`、`profile_name_filled_by_input`、`api_key_entered_via_keyboard_into_password_field`、`profile_save_post_201_ok`、`profile_save_response_has_key_configured`、`profile_test_post_200_ok`、`profile_test_model_is_deepseek_v41_flash`、`profiles_msg_connection_success_rendered`、`profile_list_renders_saved_profile_with_key_badge`、`no_api_key_in_report_so_far` |
| 上传 | `page_file_chooser_opened_by_mouse_click`、`file_set_through_fileChooser_backendNodeId`、`run_button_enabled_after_upload` |
| 真实分析 | `analyze_response_captured`、`analyze_http_200_and_ok`、`analysis_not_mock_real_model`、`analysis_failed_false_and_no_errors`、`findings_rendered_or_clear_no_finding`、`model_used_is_deepseek_v41_flash`、`model_usage_log_has_tokens`、`usage_tokens_positive`、`cost_records_all_deepseek_v41_flash` |
| UI 渲染与持久化 | `result_summary_visible_in_dom`、`result_headline_rendered`、`trace_panel_renders_model_name`、`report_persisted_in_isolated_copy` |
| 错误计数 | `zero_page_errors_full_run`、`zero_console_errors_full_run`、`zero_log_errors_full_run`（均为 **0**） |

## 5. 失败/修正/观察（如实）

- **最终轮没有失败项（checks_failed=0），`error=null`**。
- **第一轮 36/37**：唯一失败是脚本断言 `model_usage_log_has_tokens` 去读了 `routing.usage_log`。r884 的 `compact_routing` 不包含该字段，所以长度 0；但真实 `usage` 在顶层 `usage`（calls 3、tokens 23648）、`cost.records`（3 条 deepseek 记录）和 `config.dispatch.usage_log`（3 条）里。**这是测试脚本断言位置错误，不是产品/模型失败**。已把抽取改为读 `config.dispatch.usage_log`（JSON 字段 `routing.dispatch_usage_log`），补 `usage_tokens_positive` / `cost_records_all_deepseek_v41_flash` 两条更直接的断言后重跑第二轮 → **39/39**。第一轮 JSON 保留在 `GUI_HUMAN_E2E_r897_run1_before_assertion_fix.json` 与 `_raw.txt`（未覆盖）。
- **小观察（未计为失败，不阻断）**：添加档案并分析成功后，页面顶栏 pill 仍显示「模拟模式」（截图 11；`/api/backend` 的旧单模型 settings 未配置 Key）。真实分析本身是 `mode=api`，round 证据为 routing.model_used、3 条 usage 与 cost record；`#thinkingBox` 的「1b. 各 Agent 的模型调用状态」还把 风险分析 Agent 标为 `演示：未调用真实模型；policy_disabled`。这更像旧单模型 header 状态/代理 trace 未随 profile 刷新，建议 lead 另开观察项；本轮主链断言不依赖这两个标签。
- 截图 11 中 `est. $0.0126` 与 cost 记录一致（$0.0126368）；界面还显示「累计 est. $0.0126」与预算剩余 $0.4874（上限 $0.50）。

## 6. 凭据与秘密扫描

- Key 仅从 `[Environment]::GetEnvironmentVariable('COMMANDCODE_API_KEY','User')` 读于内存，长度 93；没有 echo、没有写文件、没有进控制台日志；截图时密码框已是 `type=password`（圆点），截图 05 中只有圆点。
- 报告/raw 写盘后扫描：`secret_scan.report_contains_key=false`、`raw_contains_key=false`、`value_logged=false`。
- 报告保存的 profile view 只有 `api_key_masked="***"` 与 `has_key:true`；请求体（含 Key）从未写入报告；只保存响应白名单字段与抽取的 usage/routing。Flask 日志仅保留请求行/业务日志（server log 另存，也做过 key 替换扫描），其中无密钥。

## 7. 证据文件

| 文件 | 说明 |
|---|---|
| `scripts/gui_human_e2e_r897.mjs` | 可重跑脚本（唯一的页面交互路径是 CDP Input；含 Input 鼠标/键盘、file chooser、只读断言、报告/截图输出） |
| `reports/fusion/qa/GUI_HUMAN_E2E_r897.json` | 最终轮全量：39 checks、timings、mouse/keyboard、browser 空白证明、隔离、网页 DOM 文本、profile/analyze 证据、usage/cost、network 调用、pageerrors、Screenshots、secret_scan |
| `reports/fusion/qa/GUI_HUMAN_E2E_r897_raw.txt` | 逐行 raw 日志（START/PRE/…/PASS/SUMMARY） |
| `reports/fusion/qa/GUI_HUMAN_E2E_r897_server.log` | 临时 Flask 的 stdout/stderr |
| `reports/fusion/qa/GUI_HUMAN_E2E_r897_run1_before_assertion_fix.{json,raw.txt}` | 第一轮 36/37（仅断言位置错误）的存档 |
| `reports/fusion/qa/gui_human_e2e_r897_shots/01…12_*.png` | 12 张 1440×900 截图：首页→设置→表单→预设→masked Key→连接成功→结果 tab→已选文件→分析中→结果→模型思考→回结果 |
| 隔离根（保留） | `D:\XHHinfo\tmp\gui_human_e2e_r897_20261222124854`（临时 Flask / Edge profile 在 `C:\Users\25486\AppData\Local\Temp\labscope-human-e2e-r897-ypkfmx`；均未删） |

## 8. 局限

- 1440×900 桌面、单样本 `risk_104.jpg`、单条主链；未做手机视口/键盘全走查/可访问性，未测取消、失败重试、预算耗尽、模板选择等分支。
- 真模型只按当前版本的实际输出记一次运行（findings 数为 11）；**不是准确率/召回评估**，也不替代独立验收。`est_cost_usd` 是本地估算，不是账单。
- 没有跑 pytest；没有改 src/app/ui/tests；HEAD 在本轮期间由其他人推进到 33b4b03（以脚本运行时快照为准）。

## 9. 复跑

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' scripts\gui_human_e2e_r897.mjs
```

脚本退出码 0＝最终 checks 全过且无 fatal（本轮 39/39，exit 0）。它会新建隔离副本、空白 Edge profile、取端口、起/停 Flask，并覆盖 `GUI_HUMAN_E2E_r897.json`、`_raw.txt`、`_server.log` 与 12 张截图；不覆盖第一轮存档。


## 10. 补记（r898，2026-12-22 晚）：§5 两条 UI 观察已修

- **顶栏仍「模拟模式」**：`/api/status` 的 `describe_backend` 只读旧单模型 settings；现改为
  `_status_backend()`：legacy 无 key 时用与 `/api/analyze` 同一 `build_candidate_backends` 构造
  （risk 档案可用 → mode=api、model/base_url/source=llm_profile）。`loadProfiles()` 之后
  `await refreshEnvStatus()` 让顶栏即时刷新。
- **「demo/未调用真实模型」误导**：`traceLlmStatusText` 现在按 `llm_status_source === 'policy_disabled'`
  显示「策略已禁用该 Agent 的模型调用（use_llm=false），沿用规则默认等级」，不再称演示。
- 验证：隔离副本 Flask test client `/api/status` → `api` / `deepseek/deepseek-v4.1-flash` / `llm_profile`；
  `pytest -k "status or profile or ui or gui or mode or env"` → 1171 passed。

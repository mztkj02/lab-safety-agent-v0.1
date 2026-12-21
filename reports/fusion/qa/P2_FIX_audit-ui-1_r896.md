# P2_FIX_audit-ui-1_r896 — UI P2 56 条逐条清零

- 执行：`audit-ui-1`（唯一写者：`ui/index.html` + tests）
- 时间：2026-12-22 02:15 +08:00
- HEAD 输入：`fc97d3734909fc113f8498142dcbb5c2b88029d1`（起点）；当前未 commit
- 最终 `ui/index.html`（ui-final-integrations 后）：482377 bytes，SHA256 `D8E068D926473717E82468D9956D51E11A621E36B7F8539DF4CD94BA6E10E01E`
- 56 条来源：`reports/fusion/qa/P2_TRIAGE_r896.md` → `## audit-ui-1`
- 状态文件：`reports/fusion/qa/p2_status_audit-ui-1.json`（原 56 条 + W3-BR-12 + final-integrations 的 PT-04、PF-06、UI1-02 备注，共 60 条，见 §5）
- 原始输出：`reports/fusion/qa/p2_tests_audit-ui-1.txt`
- 新测试：`tests/test_p2_ui_r896.py`、`tests/test_p2_ui_pagination_r896.py`、`tests/test_ui_final_integrations_r896.py`
- **56 条结果**（ui-final-integrations 后）：fixed **54** / already_fixed **2**（UI1-08、UI1-15）/ handoff **0** / wontfix **0**。另接 audit-w3-bridge 的 **W3-BR-12** handoff 1 条（fixed，不计入 56）、final-integrations 的 PT-04/PF-06 fixed、UI1-02 retention 范围备注 handoff（均不计入 56）。UI3-16、UI4-07 已随 server 分页接完并转 fixed，见 §4；final-integrations 见 §5。
- 未改 `app/server.py` / `src/*` / 其它 owner 文件；未 commit、未重启、未删数据、未打印 key。
- 注：`p2_status` 里 id 与 P2_TRIAGE 的 56 条**逐条一一对应、无缺无重**；W3-BR-12 作为第 57 条显式追加（跨路 handoff，非原 56 条），PT-04/PF-06/UI1-02 为 final-integrations 追加备注（共 60 条；UI1-02 是 P1 retention，不是本批 clear key）。

## 1. 修复清单（按原 audit id）

### 已修 fixed（原 56 内 54）

**UI1（13 fixed）**
- `UI1-03` 上传素材去向：`#uploadRouteHint` + `uploadRouteHintText`；`renderEnv` 动态显示 `本次素材将发送给 host · model`，mock 明确“不会把素材发给云端”，离线“不会上传”。不再只在帮助里说。
- `UI1-04` 纠错矛盾：`fbCorrect==='normal'` → `#fbSeverity` 禁用并固定 `low`；提交 `correct_severity` 强制 low；切回风险类型恢复可选。
- `UI1-05` `#fbNote` `maxlength=500` + `#fbNoteCount`（input 实时 `n / 500`）。
- `UI1-06` 可见必填 `#fbReviewer`；`submitFeedback` 读取并校验它，不再末尾 `window.prompt()`。
- `UI1-07` `eventStatus` 与 `eventQueueOnly` 双向互斥；`dutyReviewBtn` 先清空 status/search 再设 queueOnly。`loadEvents` 也在 status 非空时忽略 queueOnly。
- `UI1-09` 11 个控件补齐 `label for=`（invName/invHazard/invState/invStorage/invAliases/invBy/invNote + fbOriginal/fbCorrect/fbSeverity/fbNote）。
- `UI1-10` 三处低对比度色 → `#5f7185` / `#55697a` / `#68788a`。
- `UI1-11` `.group-title`、`.nav-bottom` 加 `role="presentation"`（tablist 下不再直接放非 tab 语义节点）。
- `UI1-12` `#invMsg`、`#fbResult` 加 `role="status" aria-live="polite"`。
- `UI1-13` 监控流 URL：placeholder 去掉 `user:pass@`；新增 `splitStreamUrlCredentials` / `migrateStreamUrlCredentials`，blur 或 `streamPayload` 时把 URL 中凭据移到 `#streamUser` / `#streamPass`，URL 字段只留无凭据地址；请求时才重新拼。
- `UI1-14` “当前 .env/当前 GLM 0.0000”改“历史快照（2026-12-21）…不代表当前配置，当前模型见 /api/status”；不再写死“当前”。
- `UI1-16` `benchDataset` 静态 option 与 `loadBenchDatasets` 结果重命名 “旧 GT 439（已作废，仅回归）· 56张/439框” + caveat “不可与 GT v2 852 比较”；结果警告仍保留。真正换 GT v2 数据仍需 server 数据 owner。
- `UI1-17` body 顶部加可聚焦 `.skip-link` → `<main id="mainContent" tabindex="-1">`。

**UI2（10 fixed）**
- `UI2-02` `fusionToggle` / `fusionSaveWeight` / `fusionRollback` 成功后 `await loadGatewayStatus(false)`，网关摘要与来源表同步刷新。
- `UI2-03` `saveSettings` 检查 `data.fusion_user_model.action==='error'` → 追加 warning“设置已保存，但写入融合来源失败”。
- `UI2-04` `settingsDirty`：输入/变更置脏；脏时 `loadSettings` 跳过（含迟到 GET seq 保护）；`renderSettings` 重置；保存成功清空 Key 才回填。
- `UI2-05` `loadAiOverview` 加 `state.aiOverviewSeq`；失败时置 `state.aiOverview=null` + `aiError`，不再显示旧快照；`renderAiGuide` 显示读取失败。
- `UI2-06` `fusionToggle` / `fusionSaveWeight` / `fusionRollback` 检查 `data.audit_error` 并在消息中明确“配置已改但审计记录失败”。
- `UI2-07` `fusionWeightText`：0.30 仍显示 0.30、0.333→0.333；`renderFusionItem` 与成功消息沿用实际 `data.source.weight`；不再 2 位截断。
- `UI2-08` `changed=[]` no-op 显示 `data.note` / “已是 X，未做改动”，不宣称已写入/写前备份；只有 changed 非空才称“已写入”。
- `UI2-09` 有 Key 的档案卡新增“清除已保存 Key”（`clearProfileKey` → PATCH `/api/profiles/<id>` `{clear_key:true}`）。server 已支持，无需改 server；确认说明“会停用并清旧备份”。
- `UI2-10` `loadModelRef` 不再 `state.fusionDraft = {}`；刷新/重开弹窗保留未保存权重。
- `UI2-11` `settingsBusy` 互斥，save/test 同时禁用两按钮，finally 按 `state.live` 恢复。

**UI3（14 fixed；0 handoff）**
- `UI3-05` `runTwin` 加 `twinBusy` 防重 + `twinSeq` 代次 + reportKey；老响应不写新报告；`clearReport` 使旧 seq 失效。
- `UI3-06` 批准失败时 `renderBboxCorrection(errorText)` 在原卡前显示“批准失败…可重试”并重绑按钮，不再整卡消失。
- `UI3-07` 同报告切回 bbox tab 保留 `state.bboxCorrection`（`bboxLoadedKey`）；首次还 GET `/api/yolo/corrections?status=pending` 按 sample/report 匹配并恢复待确认卡；卡片显示 frame/sample。
- `UI3-08` `submitEventReview` 进入/离开设置 `state.reviewBusy`（与 quickReview 同一互斥），两条复核路径不能同时 POST。
- `UI3-09` `openEvent` 不再要求事件仍在当前筛选结果中；不在结果时保留详情并提示；失败改在 `#eventDetailBody` 显示 error + 重试。
- `UI3-10` `api()` 413 分支构造 Error 后设置 `err.status=413` / `err.code='bad_request'` 再抛，能命中 `uxErrorCode` 的 bad_request 人话错误。
- `UI3-11` `renderStartGuide`：`collapsed = configured && uxStartCollapsed()`；未接入/离线始终展开，不再被 hidden 的展开按钮卡死；已接入仍尊重折叠偏好。
- `UI3-12` 登记成功后清空 invAliases/invStorage/invBy，且 invHazard→flammable、invState→liquid。
- `UI3-13` 切换服务商预设前先看当前 base_url/model/imageformat 是否空/等于任一预设；只有空或预设才覆盖，否则保留字段并显示 warning。
- `UI3-14` `state.ptDirty`：编辑器输入置脏；切换模板、取消、X/Esc 都 `confirm` 丢改；关闭清场；保存成功 `closePromptEditor(true)` 不拦。
- `UI3-15` `/api/analyze` AbortController + 10 分钟超时 + 隐藏 `#runCancel`“取消等待”；`api()` 透传 AbortError；catch 显示“已取消等待/超时”，finally 清 timer/句柄并恢复按钮与输入。
- `UI3-18` `loadInventory` catch 先清空 `#invWarnings`；列表显示读取失败 + 重试按钮（自绑定）。
- `UI3-19` bbox 提交/批准捕获 token，await 后确认 `bboxLoadToken`/correction_id 未变；切帧清 `state.bboxCorrection`/`#bboxResult`；卡片展示 frame/sample；旧帧响应不写新帧。

**UI4（17 fixed；0 handoff）**
- `UI4-04` bench/video/stream 三个 poller 都有 in-flight `*PollBusy`；await 后校验当前 job 对象/ID 代次；finally 释放。慢响应不再覆盖已完成界面/新 job。
- `UI4-05` `saveProfile` 编辑时取 existing：`existing.enabled===false` → 显式 `enabled:false`，不再被 tasks 自动重新启用。
- `UI4-06` `inferProfileProtocol`（anthropic provider/claude 系、anthropic.com host、/messages path→anthropic，其余 openai）；protocol=auto 保存发推断值，不再死控件。
- `UI4-08` `videoJobFailed` 加 `$('waiting').hidden=true`，不再停留在“正在分析素材”。
- `UI4-09` `finishReport` 在 `!state.live` 禁用 `#dlPdf` 并 title 说明；`downloadCurrentPdf` 离线 guard 显示 `#downloadMsg`，不 window.open 不存在 API。
- `UI4-10` `selectTab` 不再仅 `state.live` 才调 settings/benchmark/stream/records loader；离线各 loader 显示自身提示；`initStreamPage` 离线还禁用 probe/snap/start 按钮（不再永远“正在读取”）。
- `UI4-11` `renderStreamJob` 状态映射加 `stopping` → “正在停止（等当前帧）…”。
- `UI4-12` `refreshVersions` 查 `res.ok`/`data.ok`，失败设置 `state.versionsError`；`renderVersions` 显示错误 banner + 重试，不把缺失 details 当“未过闸门/不可晋升”。
- `UI4-13` `download('md')` 记录 `mdFallbackReason`；服务端 md 失败/离线退回 buildMarkdown 时 `#downloadMsg` 显示“已退回前端简化版，不含 Agent 执行过程/工具证据”，不再静默。
- `UI4-14` `loadCostSummary` catch 设 `r892.costError`，药丸文本“花费 est. 读取失败”+ title 含原因与 15 秒重试；成功清 stale。
- `UI4-15` `loadBenchDatasets` catch 置 loaded/modelsLoaded=false、loadError；`syncBenchStart` 要求 loaded && modelsLoaded；plan catch 置 planError 且真实评测禁用（mock 可自检）。
- `UI4-16` `saveProfile(withTest)` 在 testProfileById 后把保存 warnings（旧 Key 清除/停用/端点变更）用 warnbox 追加，不再被测试结果覆盖。
- `UI4-20` `r892Usd(0)→'$0'`；|x|<0.01→'<$0.01'（负号同理）；其余 4 位小数，不再 6 位。
- `UI4-21` pollBenchJob done 分支将 `#benchProgress` 重写为“评测已完成：dataset · done/total · 用时 X 秒。成绩仅诊断、非验收”。
- `UI4-22` `applyProfilePreset` 名称为空时自动填 preset.label/model；名称错误用就近 `#profileNameError`，input/换预设清错；不再把红条丢到顶部 `#profilesMsg`。
- `UI4-23` `renderReport` 读取 `data.event_error` / `data.markdown_warning` → persistWarning banner 追加到三个分支（warn role=alert），不再把事件入库失败当成功。
- 另 **W3-BR-12**（跨路 handoff，已接）：`renderResultSummary` 的 high_risk 过滤改为排除 rejected/resolved/simulated/analysis_failed 且 risk_type != analysis_failed，与 `models.py summary().high_risk` 同口径。

### 已修 already_fixed（2）
- `UI1-08`：前序 UX-01 已加 `≤640px .topbar .page-name{display:none}`，390/320 不再折行；本轮未重复改，仅加回归断言。
- `UI1-15`：前序 UX-03 已统一页面、补 `#profilesCurrent`，不再自相矛盾；本轮 PF-06 server 让统筹调度AI 有真实消费端后，文案从旧的“只保存用途/暂无消费端”更新为“用于生成反馈校准的 prompt 草案（可选 profile_id；需 opt-in；applied=False，仍需人工确认）”，当前源码无旧提示。状态仍 already_fixed（原矛盾前序已解）。

### handoff（0，原 2 条已关闭）
- `UI3-16` **事件分页/总数**：已 fixed。server/events owner 的 `audit-server-4` 已给 `/api/events` 与 `/api/events/review-queue` 返回 total/queue_count/has_more/next_offset/next_cursor（limit/offset/cursor）；本文件 §4 接 UI 并转 fixed。
- `UI4-07` **分析记录分页**：已 fixed。server owner 已给 `/api/analysis_records` 返回截断前 total、offset、has_more/next_offset/next_cursor（默认 limit=50、上限 200）；本文件 §4 接 UI 并转 fixed。

### 其它残余（不改变上述状态）
- `UI1-04` UI 已阻止“normal+高风险”矛盾并强制 low；server `record_feedback` 对直接 API 的白名单校验未在本轮范围加（server owner）。
- `UI1-16` 真把默认基准切到 GT v2 852 数据还需 server/dataset owner；UI 已把旧 GT 439 标“已作废，仅回归”并警示不可比。
- 新测试为 Node 桩 + 字符串静态断言；未起真实 Flask/CDP 做解析/交互端到端（除已有旧测试外的 UI 回归仍是旧测试集合）。

## 2. 测试证据

### 红 → 绿
- 当前 `tests/test_p2_ui_r896.py`：**16 passed in 2.04s**（含 1 条 status JSON 覆盖 56 条完整性守卫；因此 16 而不是 15）。
- 红基线：以 `git show HEAD:ui/index.html` 快照（`D:\XHHinfo\tmp\ui_p2_head_snapshot.html`）经 `UI_P2_UNDER_TEST` 跑同一文件：**15 failed, 1 passed in 0.29s**（唯一 pass 是 status JSON 覆盖 meta 测试，不依赖 UI）。逐条 `p2_tests_audit-ui-1.txt` 有红基线完整列表。
- 注意：本轮 red 是“改完后把同一测试对旧 HEAD UI 快照运行”的等价复现，不是编辑前先跑的现场输出；如实记录。

### 回归
- 35 个 UI 相关文件（所有引用 `ui/index.html` 的测试 + `test_ux05_agents_llm_status.py` + `test_debounce_r895.py`；含本轮新文件）：**454 passed, 2 skipped, 2 failed in 49.41s**（exit 2）。原始输出在同 txt 文件末尾。
- 2 个失败与 UI JS 无关、发生在 server/test_client 层，应是并发其它 owner 改动遗留：
  1. `tests/test_events.py::test_event_api_does_not_rescan_reports_on_each_request`：`/api/events` count 1 != 0。
  2. `tests/test_gui_model_accuracy_r816.py::test_fusion_sources_reads_model_registry_user_models`：`/api/fusion_sources` `user_models` `[] != 2`。
  这两条在本轮 UI 改动前跑同集合时已失败，未由本轮 UI 修复；已在交付消息向 lead 报备，需对应 server/数据 owner 看。
- `node --check`（抽最后 `<script>`）exit 0；`git diff --check -- ui/index.html tests/test_p2_ui_r896.py` exit 0。
- 先前已过的关键集合（test_ux_p1_r896、test_ui_p1_round2_r896、test_ui_final_r896、test_ui_logic_fixes_r896 等）包含在上述 454 passed 内。

## 3. 文件/状态
- `reports/fusion/qa/p2_status_audit-ui-1.json`：60 条 = 原 56（54 fixed / 2 already_fixed / 0 handoff）+ W3-BR-12（fixed）+ PT-04（fixed）+ PF-06（fixed）+ UI1-02（handoff，retention 范围备注）。
- `reports/fusion/qa/P2_FIX_audit-ui-1_r896.md`：本文件。
- `reports/fusion/qa/p2_tests_audit-ui-1.txt`：green / red / 35-file regression 原样输出。
- 未 commit（工作区有大量其它 owner 的并发修改）。

## 4. 收尾：p2-handoff-pagination-ui（UI3-16 / UI4-07 → fixed）

server 侧 `audit-server-4` 已提供 total/has_more/next_offset/next_cursor 与 limit/offset/cursor（`/api/events`、`/api/events/review-queue`、`/api/analysis_records`）；本轮只改 `ui/index.html` + `tests/test_p2_ui_pagination_r896.py`：

- **UI3-16（events）**：`loadEvents` 发 `limit=200` 并保存 `eventsEndpoint/eventsQuery`；`updateEventSummary` 显示真实 total（“共 N 条事件，已显示 M 条，待复核队列…”，不再用数组长度冒充）；`renderEvents` 增加 `#eventsLoadMoreBtn`；`loadMoreEvents` 优先用 `next_cursor`，否则 `offset`，按 `event_id` 去重，失败显示错误 + “重试加载更多”，加载完显示“已全部加载”；旧响应无 total/has_more 时退回“显示 N 条事件”，不报错不显示加载更多。review-queue 的 `queueCount` 改用 `data.total ?? data.count`。
- **UI4-07（records）**：`loadAnalysisRecords` 记 `recordsTotal/recordsHasMore/recordsNextOffset/recordsNextCursor`；`updateRecordsMsg` 显示“共 N 条分析记录，已显示 M 条”；`renderRecords` 加 `#recordsLoadMoreBtn`；`loadMoreRecords` 用 cursor/offset 取下一页、按 id 去重、失败可重试、加载完“已全部加载”；旧响应无 total 时退回“显示 N 条分析记录”；`recordsSeq` 防迟到响应覆盖。
- **新测试**：`tests/test_p2_ui_pagination_r896.py` **4 passed in 0.67s**（Node 桩覆盖 events 两页+去重+失败重试+完成、records 两页+去重+失败重试+完成、旧响应兼容、页面 wiring）；同一文件对 HEAD UI 快照（`UI_P2_UNDER_TEST`）**4 failed**（red 基线）。
- **pagination 后重跑**：`tests/test_p2_ui_r896.py tests/test_p2_ui_pagination_r896.py` **20 passed**；36 个 UI 相关文件（原 35 + 新 pagination 文件）**459 passed, 2 skipped, 1 failed in 47.10s**。唯一失败仍是 server/test_client 层 `test_gui_model_accuracy_r816.py::test_fusion_sources_reads_model_registry_user_models`（`user_models` 0 != 2，非 UI，改前已失败）；先前并发的 `test_events.py::test_event_api_does_not_rescan_reports_on_each_request` 已由 server owner 的增量同步测试更新后通过。原始输出见 `p2_tests_audit-ui-1.txt` 追加段。
- **状态**：`p2_status_audit-ui-1.json` 中 UI3-16、UI4-07 已从 handoff 改为 fixed，reason/test 指向上述 Node 测试；原 56 条 = **54 fixed / 2 already_fixed / 0 wontfix / 0 handoff**，另有 W3-BR-12 fixed（共 57 条记录）。
- 未 commit、未重启、未改 server；新测试仅 Node 桩 + 静态 wiring，未起真实 Flask/CDP 端到端。

## 5. UI final-integrations（PT-04 / PF-06 / clear saved API key）

输入：`reports/fusion/qa/P2_SERVER_FINAL_INTEGRATIONS_r896.md` 与真实 server 字段（`/api/prompt_templates` 的 `task/builtin/id/name`、`/api/analyze` multipart `template_id`、`/api/feedback-tuning/draft` 的 `profile_id`/`provider`、`/api/settings/clear_api_key` 的 `has_saved_key`）。只改 `ui/index.html` + tests，未改 server。

### 已完成
- **PT-04 模板选择器**：场景分析新增 `#analysisTemplate`（默认“策略默认（不传 template_id）… configs/strategy_current.json”）；`renderAnalysisTemplateOptions` 只列 `task === 'risk'` 的模板（bbox 容器框模板被过滤，不能误选），内置/我的都可用；`loadPromptTemplates` 成功后刷新选项并保留仍存在的 selected，模板消失则回默认；`updateAnalysisTemplateHint` 明确“选中会替换本次 perception/baseline 提示词、可能改变识别/风险结果”。`runAnalysis` 仅选中时 `fd.append('template_id', templateId)`，不发送 `prompt_template_path`；后端 400 模板错误在 `#resultBanner` 显眼显示并提示切回默认。`settingsPromptEntry` / 模板弹窗旧“仅参考、不会改流水线”文案改为 `pipeline_wired=true` 口径。新增或更新 `boot()` 预读模板列表。
- **PF-06 文案与档案选择**：删除“统筹调度AI 只保存用途 / 暂无消费端 / 反馈→prompt 提案未接”旧文案；改为“用于生成反馈校准的 prompt 草案（POST /api/feedback-tuning/draft，可选 profile_id；仅显式开启 feedback_tuning_optin 并手动点击；只返回 pending_confirmation=true、applied=False，仍需人工确认，不自动改 prompt/策略）”。反馈卡片加 `#feedbackTuningProfile`：只列 `enabled && usable!==false && tasks.orchestrator` 的档案（另有“自动选择”空值），`renderProfiles` 每轮更新；`requestFeedbackTuningDraft` 选中时发 `{profile_id}`、未选发 `{}`；草案结果展示服务端 `provider.profile_id/profile_name/model/status`。
- **清除已保存 API Key（设置页）**：在旧单模型设置的保存按钮旁加 `#clearSavedApiKey`；`renderSettings` 按 `s.has_saved_key` 显示/隐藏并禁用不适用状态；save/test 互斥时一并禁用。点击后 `confirm` 明确“只清 configs/llm_config.json 的 Key（保留服务商/地址/模型），不删模型档案、不 unset 环境变量”，确认后 `POST /api/settings/clear_api_key {}`；成功后 `renderSettings(data.settings)` 重载 has_saved_key/placeholder/Key 来源，提示 cleared 或幂等无变化、环境变量是否仍生效；失败用 `humanErrorHtml` 展示。档案卡原有 `clearProfileKey`（模型档案 Key）保持不动。**UI1-02 原审计是 retention_days 自动清理历史数据，不是本批 clear key**：原手动清理边界转录未改；p2_status 新增 `UI1-02` 显示 `handoff` 范围备注（不在原 56），PT-04/PF-06 作为 final-integrations 新增记录（fixed），原 56 状态仍 54 fixed / 2 already / 0 handoff。
- **旧测试按新契约更新**：`tests/test_p2_ui_r896.py`（UI1-15 不再断言“暂无消费端”，断言新 PF-06 文案）、`tests/test_ux_p1_r896.py`（旧 `当前无消费端` → 新的 orchestrator 消费端文案）、`tests/test_prompt_presets_r868.py`（旧“模板仅参考/不会自动改流水线” → pipeline_wired 口径）、`tests/test_ui_final_r896.py`（draft 调用现在允许 profile_id）。未放宽 pending/applied=False/no-write 语义。

### 测试
- 新 `tests/test_ui_final_integrations_r896.py`：**7 passed in 2.19s**（Node 桩：模板列表只有 risk、默认/保留/回退、hint；orchestrator profile 过滤与 draft body profile_id/空；clear key confirm/成功重载/取消不发请求；页面 wiring；UI1-02 retention 注记）；同文件对 HEAD UI 快照（`UI_FINAL_UNDER_TEST`）**7 failed in 0.08s**（red 基线）。
- 受影响集：`test_p2_ui_r896.py` + `test_p2_ui_pagination_r896.py` + `test_ui_final_integrations_r896.py` + `test_ux_p1_r896.py` + `test_prompt_presets_r868.py` + `test_ui_final_r896.py` 合计 **94 passed in 3.94s**。
- 38 个 UI 相关文件最终跑：**467 passed, 2 skipped, 2 failed in 55.27s**。两条失败不在 UI 任何断言，且单独重跑 **2 passed in 3.72s**（疑似并发/时序偶发，非本轮 UI 改动）：`tests/test_profiles_wiring_r893.py::test_benchmark_nonmock_profile_uses_profile_endpoint_model_key`（fake handler 请求 0）、`tests/test_wiring_mainpath_r884.py::test_server_real_dispatch_unreachable_endpoint_fails_closed`（警告 0）。此前后一轮同集还出现过的 `test_gui_model_accuracy_r816::test_fusion_sources_reads_model_registry_user_models` 本轮已通过。原始输出见 p2_tests 追加段。
- `node --check` exit 0、`git diff --check` exit 0（只检查 ui + tests）。`tests/test_server_final_integrations_r896.py`（server owner）报告 4 passed，本轮只调用其已上线接口，未重复改。
- 最终 UI：482377 bytes，SHA256 `D8E068D926473717E82468D9956D51E11A621E36B7F8539DF4CD94BA6E10E01E`。未 commit、未重启。

# 代码审查 r896 · UI 第二段（ui/index.html 1526–3050）

- 审查员：audit-ui-2（独立代码审查，只读）
- 用户口径（21:57 改向）：**不查准确率分数**；逐行查 bug、反人性设计、该有但没有的功能。
- 审查对象：`ui/index.html` 第 1526–3050 行（1525 行），按 300/300/300/300/330 行分段通读（最后一段读到 3055，3051–3055 仅作上下文）。
- 快照：`ui/index.html` 400,312 bytes / 6098 行，SHA-256 `67B1D5D27F3E6A63B8DB3F829C3599B0AF0DA1E0D8DC06F73B1E690A3C485ED2`；`app/server.py` SHA-256 `69E99D79AF253B5BD18AA0BE3B3AF0BCF863C4AC748895475EC97D05DDAC2AAA`（仅用于接口/字段对照）。
- 未改任何代码、未 commit、未联网、未打印 .env/key、未删数据。只写了本报告与同名 JSON（另在 `D:\XHHinfo\tmp` 留了 JS 语法检查用临时脚本）。

## 结论

| 级别 | 条数 |
|---|---:|
| P0 | 0 |
| P1 | 1 |
| P2 | 10 |
| **合计** | **11** |

按类型：BUG 7、DESIGN 3、MISSING 1、SECURITY 0。

最重 3 条：
1. **UI2-01（P1）** 值班总览「需关注告警」用筛选后/前 200 条的事件数组计数，筛选可把它变成 0 并显示「当前没有需关注告警」。
2. **UI2-02（P2）** 融合来源开关/调权/回滚后只刷新 `state.fusionSources`，同一弹窗上方的网关「多路融合摘要」仍是旧快照，同屏两个启用数/权重合计互相矛盾。
3. **UI2-03（P2）** `/api/settings` 成功但 `fusion_user_model.action=error` 时，UI 仍只显示「设置已保存」，把「我的模型」持久化失败吞掉。

## 总表

| ID | 级别 | 类型 | 标题 | 位置 | 信心 | 旧审计 |
|---|---|---|---|---|---|---|
| UI2-01 | P1 | BUG | 值班总览「需关注告警」随筛选/分页静默变小，可为 0 而全库有告警 | ui/index.html:2344-2361 | 确认 | — |
| UI2-02 | P2 | BUG | 融合开关/调权/回滚后网关摘要不刷新，同弹窗两个「已启用 N 路」自相矛盾 | ui/index.html:2970-3043, 2785-2825 | 确认 | — |
| UI2-03 | P2 | BUG | 保存设置成功但 `fusion_user_model` 持久化失败被吞 | ui/index.html:2438-2450 | 确认 | — |
| UI2-04 | P2 | DESIGN | 设置表单无脏保护：切 tab/迟到的 GET 回填会清掉已输入的 Key 与模型 | ui/index.html:2368-2379, 2410-2411, 3193 | 确认 | — |
| UI2-05 | P2 | BUG | AI 透明快照读失败仍显示旧快照且不提示；无并发序号；指引卡一直「正在检测」 | ui/index.html:2543-2561, 2504, 2523-2540 | 确认 | — |
| UI2-06 | P2 | BUG | 融合写操作的 `audit_error` 被忽略，界面仍宣称每次改动都记审计 | ui/index.html:2983, 3013-3015, 3037 | 确认 | — |
| UI2-07 | P2 | BUG | 权重保存/展示按 2 位小数，服务端按 4 位存：0.333 实际存 0.3333 却显示 0.33 | ui/index.html:3014-3015, 2616 | 确认 | — |
| UI2-08 | P2 | BUG | 开关响应 `changed=[]`/`applied=false` 时仍说「已写入…写前已备份」 | ui/index.html:2983 | 确认 | — |
| UI2-09 | P2 | MISSING | 没有「清除已保存 API Key」的入口：留空=保留，登出凭据只能手改 config | ui/index.html:2410-2411 | 确认 | — |
| UI2-10 | P2 | DESIGN | `loadModelRef` 清空 `fusionDraft`：点刷新/重开弹窗会静默丢未保存的权重输入 | ui/index.html:2950-2952, 3831-3834 | 确认 | — |
| UI2-11 | P2 | DESIGN | 测试连接/保存设置只禁用被点的那个按钮，两请求可并发、提示互相覆盖 | ui/index.html:2429-2431, 3809-3810 | 确认 | — |

---

## 详情

### UI2-01 · P1 · BUG — 值班总览「需关注告警」用事件列表数组计数，筛选/分页/加载失败都会让它失真

- **file:line**：`ui/index.html:2344-2361`（核心 2347-2353）
- **证据原文**：
  ```js
  if (state.eventsLoaded) {
    alerts = state.events.filter(event => event.severity === 'high' || event.severity === 'uncertain' || event.status === 'uncertain' || event.finding?.needs_human_review).length;
  ```
  ```js
  $('dutyAlertNote').textContent = alerts == null ? '高风险与证据不足' : alerts ? '优先核对高风险与证据不足' : '当前没有需关注告警';
  ```
- **触发条件**：
  1. 在「事件复核」页用状态/搜索/仅待复核任意筛选后，`loadEvents()` 把筛选结果写入 `state.events`（ui/index.html:3281-3282）并调用 `renderDutyOverview()`（3297）；此后回到场景分析，值班总览就用这份**筛选后**数组算告警数。
  2. 不筛选时 `/api/events` 默认 `limit=200`（app/server.py:3850），只数最近 200 条。
  3. `loadEvents` 失败时 `state.eventsLoaded` 与 `state.events` 保留旧值（3298-3304），告警数照旧显示且没有「可能过期」提示（`state.eventsError` 只用于待复核那句说明，2356）。
- **影响**：全库仍有 high/uncertain 事件时，值班台首屏可显示「需关注告警 0 · 当前没有需关注告警」。这是面向值班人的安全计数，属明显误导；分页还会让计数随翻页/筛选变化而用户不知道。
- **修法**：由后端按全库聚合一个 `duty_alert_count`（SQL count，不受 limit/status/q/review_queue 影响）随 `/api/events` 或新只读端点返回；前端只用这个数。至少：`state.eventsLoaded` 仅在无筛选时成立，加载失败时标 `stale`；文案写「当前筛选内 N 条」。
- **测试建议**：造 1 条 high；切到 status=confirmed 的筛选（0 命中）后断言 `#dutyAlerts` 仍为 1、note 不是「当前没有需关注告警」；造 201 条并验证总数；mock `/api/events` 失败后断言有 stale/失败提示。
- **信心**：确认（静态读取 `loadEvents` 的写入与 `renderDutyOverview` 的读取，两处均为确认路径）。

### UI2-02 · P2 · BUG — 融合开关/调权/回滚后网关摘要不刷新，同屏出现两套启用数/权重合计

- **file:line**：`ui/index.html:2970-3043`（成功分支 2982/3011/3035）与 `2785-2825`（网关摘要读 `state.gatewayStatus`）
- **证据原文**：
  ```js
  if (data.fusion) state.fusionSources = data.fusion;
  ```
  （3011、3035 同形；全函数无 `loadGatewayStatus` 调用）
  ```js
  out.push(`<div class="gw-subhead"><h4>多路融合摘要</h4><span>已启用 ${enabled.length} 路 · 权重合计 ${esc(Number(fus.enabled_weight_sum || 0).toFixed(2))} · 配置 ${esc(fus.config_source || '—')}</span></div>`);
  ```
- **触发条件**：打开「模型网关 · 准确率与融合来源」弹窗（`openModelRef` 先 `loadGatewayStatus(false)`），在下方「本地多路融合 / 我的模型」点开关/保存权重/回滚并成功后。`state.fusionSources` 更新，`state.gatewayStatus` 是进入弹窗时的旧快照。
- **影响**：同一弹窗上方「多路融合摘要 / 路由预览」仍显示改编前的启用来源与权重合计，下方来源卡已是新值；用户无法判断哪个生效，可能重复点开关。要手动点「刷新探测」或重新打开弹窗才一致。
- **修法**：融合写操作成功后 `await loadGatewayStatus(false)` 再 `renderModelRef()`；或把 `data.fusion` 同步改写 `state.gatewayStatus.fusion`（enabled_sources/weight/summary）后重渲染。
- **测试建议**：stub `/api/fusion_sources/toggle` 返回新 fusion、`/api/gateway_status` 为旧值；点击后断言上方摘要中的「已启用 N 路 / 权重合计」随新值变化（并断言发出 gateway_status 请求或本地已重算）。
- **信心**：确认（三个成功分支均无网关刷新）。

### UI2-03 · P2 · BUG — 保存设置成功但「我的模型」持久化失败被吞

- **file:line**：`ui/index.html:2438-2450`（保存成功分支）；对照 `app/server.py:1696-1707`
- **证据原文**：
  ```js
  renderSettings(data.settings);
  $('settingsMsg').innerHTML = `<div class="banner info" role="status">${data.settings.override_env ? '设置已保存，当前分析将使用此页配置（已覆盖环境变量）。' : '设置已保存；环境变量仍优先。如需此页接管，请勾选“允许此页配置覆盖环境变量”后重新保存。'}</div>`;
  ```
  服务端注释与返回（server.py:1695-1707）：
  ```py
  # 持久化失败不影响设置本身的保存，但把错误显式带回给 GUI。
  "fusion_user_model": fusion_user_model,
  ```
  异常时 `fusion_user_model = {"action": "error", "error": f"{type(err).__name__}: {err}"}`（server.py:1701-1702）。
- **触发条件**：`/api/settings` 写入 `llm_config.json` 成功，但随后 `_sync_settings_user_model` 抛错（fusion_sources.json 只读/损坏、备份或审计写失败等）。
- **影响**：页面只显示「设置已保存」，用户以为新模型已进入「我的模型」/多路融合；实际未持久化，后续以旧融合源运行。服务端特意带回的错误信息在 UI 无任何读取处。
- **修法**：保存成功后检查 `data.fusion_user_model && data.fusion_user_model.action === 'error'`，用 `humanErrorHtml`/banner 显示「设置已保存，但写入融合来源失败：…」；`loadModelRef()` 后让该卡真实呈现。
- **测试建议**：mock `_sync_settings_user_model` 抛错后 POST `/api/settings`，走 UI 成功分支断言出现 warning 且包含错误文本；正常路径不得出现。
- **信心**：确认（字段由服务端明确返回，UI 全文无 `fusion_user_model` 读取）。

### UI2-04 · P2 · DESIGN — 设置表单无脏保护：切 tab 重新拉设置会清掉已输入的 API Key / 模型

- **file:line**：`ui/index.html:2368-2379`、`2406-2416`（`renderSettings`）、`3193`（`selectTab` 每次都 `loadSettings()`）
- **证据原文**：
  ```js
  $('setApiKey').value = '';
  $('setApiKey').placeholder = s.has_api_key ? '已配置 Key（留空保留）' : '请输入 API Key';
  ```
  ```js
  if (tab.dataset.panel === 'settings' && state.live) { loadSettings(); loadAiOverview(); loadProfiles(); loadPreferences(); loadCostSummary(); }
  ```
- **触发条件**：在「模型设置」改了服务商/模型、粘贴了新 Key 但还没保存，点别的 tab（或顶栏 `costPill` 等 `data-go` 按钮）再回来；`selectTab` 每次都调用 `loadSettings()`→`renderSettings()` 无条件清空 Key 框并覆盖字段。另：第一次进设置页后 GET 还在路上时开始输入，响应到达也会覆盖（无脏标记检查）。
- **影响**：未保存的 API Key 被整段清掉（密码框，用户找不回）；模型/接口地址修改静默丢失。这是典型反人性表单：没有任何 dirty 提示或「放弃修改？」确认。
- **修法**：维护 `settingsDirty`（input/change 时置位）；`renderSettings` 只在首次加载或用户明确点「刷新/放弃」时回填；切 tab 不重拉，或在 dirty 时确认。保存成功后才清 Key 输入。
- **测试建议**：在 `#setApiKey` 输入 → 点 `[data-go="result"]` → 再点 `#tab-settings`，断言输入仍在（或出现确认框）；GET 延迟回来的用例断言不覆盖用户输入。
- **信心**：确认（`selectTab` 在 tabs 的 click 监听器里每次调用，3764-3765）。

### UI2-05 · P2 · BUG — AI 透明快照失败时保留旧数据且不提示；无并发序号；指引卡停「正在检测」

- **file:line**：`ui/index.html:2551-2556`（catch 只设 aiError）、`2504`（guid 卡）、`2513-2540`（有 data 就不看 aiError）
- **证据原文**：
  ```js
  try {
    state.aiOverview = await api('/api/ai_overview');
    state.aiError = '';
  } catch (err) {
    state.aiError = err.message;
  }
  ```
  ```js
  box.innerHTML = `<div><b>${state.live ? '正在检测当前视觉模型配置…' : '离线演示：无法检测当前视觉模型配置'}</b>...
  ```
- **触发条件**：首次加载成功后，后续刷新失败（如 503/超时）；或 `saveSettings` 成功后触发的 `loadAiOverview()` 失败。`state.aiOverview` 不清空、不标 stale，`renderAiOverview`/`renderAiVisionStatus` 只要有 `v` 就照旧渲染旧「已检测到：… ✓」；`renderAiGuide` 在 live 且无 v 时永远显示「正在检测…」而不看 `state.aiError`。`loadAiOverview` 没有像 `loadSettings`/`loadGatewayStatus` 那样的 seq 守卫：boot（2260）、openAiGuide（2567）、openAiOverview（2577）、saveSettings（2447）可能并发，早发的慢响应可覆盖晚到的较新结果。
- **影响**：用户看到的是变更前的视觉模型配置/边界快照，并被当作当前状态；错误被藏在看不见的 `state.aiError`。
- **修法**：为 `loadAiOverview` 加 `aiOverviewSeq` 只采纳最新；catch 时保留旧值但渲染「刷新失败，以下为上次快照（快照时间…）」警示；`renderAiGuide` 在 `state.aiError` 时显示读取失败。
- **测试建议**：第一次 `GET /api/ai_overview` 成功、第二次 reject 后点「刷新快照」→ 断言出现失败/stale 文案且快照时间可辨；用两个可控 Promise 反序 resolve 断言不旧覆盖新。
- **信心**：确认（代码路径直读；未做浏览器实测）。

### UI2-06 · P2 · BUG — 融合写操作忽略 `audit_error`，界面仍宣称每次改动都记审计

- **file:line**：`ui/index.html:2983`、`3013-3015`、`3037`；对照 `app/server.py:1979-2004`、`2753-2769`、`2906-2917`
- **证据原文**（UI 成功文案只拼 `data.warning`，全文无 `audit_error`）：
  ```js
  fusionSetMsg('info', `${next ? '已启用' : '已停用'}「${name}」；已写入 configs/fusion_sources.json（写前已备份，可点「回滚上次改动」撤销）。${data.warning ? ' ' + data.warning : ''}`);
  ```
  （2918 静态说明：`每次改动都记入 <code>configs/fusion_sources_audit.jsonl</code> 审计。`）
  服务端（1988、2003-2004）：
  ```py
  """追加一行 JSONL 审计……写失败不阻断本地配置保存，返回错误文本）。"""
  except OSError as err:
      return f"{type(err).__name__}: {err}"
  ```
- **触发条件**：配置写入成功，但 `fusion_sources_audit.jsonl` 追加失败（磁盘满、文件被占用/ACL 只读）；`_result` 的响应带非空 `audit_error`。
- **影响**：配置已被修改但审计痕迹缺失，界面却给出「已写入…已备份」的纯成功提示。对一个要追责的配置变更入口，审计失败必须让操作者知道。
- **修法**：三个成功分支统一检查 `data.audit_error`，非空则在消息/Banner 里显示「配置已改，但审计写入失败：…」并保留 `data.note`（未写入时）等事实。
- **测试建议**：monkeypatch `_fusion_audit` 返回错误 → 走 toggle/weight/rollback → 断言 UI 出现审计失败提示且不再只说成功。
- **信心**：确认（服务端字段存在、UI 未读取）。

### UI2-07 · P2 · BUG — 权重显示/回显只有 2 位小数，实际按 4 位存储

- **file:line**：`ui/index.html:3014-3015`（消息）、`2616`（`weight` 显示）、输入 `min/max/step` 仅浏览器约束（2645、2998）；对照 `app/server.py:2716`
- **证据原文**：
  ```js
  ? `已把「${name}」权重设为 ${Number(w).toFixed(2)}；已写入 configs/fusion_sources.json（写前已备份，可回滚）。${data.warning ? ' ' + data.warning : ''}`
  : `「${name}」权重已是 ${Number(w).toFixed(2)}，未做改动。`);
  ```
  ```js
  const weight = Number(s.weight != null ? s.weight : 0).toFixed(2);
  ```
  服务端 `return round(parsed, 4)`（server.py:2716）。
- **触发条件**：输入框填 `0.333`（`step=0.05` 但 JS 只校验 `Number.isFinite` 与 0–10，2998 不检查 `validity.stepMismatch`）→ 保存。
- **影响**：实际存 `0.333`，成功消息与重渲染后权重标签写 `0.33`；用户的真实意图与回显不一致，0.334/0.335 这类值在界面无法区分，调参结果不可核对。
- **修法**：展示和成功文案用服务端返回的 `source.weight`（`toFixed(4)` 或去尾零）；若产品只要 2 位/0.05 步进，就在前端先 round 到步进再提交并提示。
- **测试建议**：输入 0.333 保存，断言 POST body 与返回 `fusion.sources[].weight=0.333`，且界面文本显示 0.333（而不是 0.33）；另测 stepMismatch 输入是否被拒/被归一。
- **信心**：确认（服务端 `round(parsed,4)`，UI 两处 `toFixed(2)`）。

### UI2-08 · P2 · BUG — 开关值未变（`changed=[]`）时仍提示「已写入…写前已备份」

- **file:line**：`ui/index.html:2983`；对照 `app/server.py:2836-2842, 2771-2773`
- **证据原文**：UI 成功文案见 UI2-06；服务端：
  ```py
  if not changed and not pre_applied:
      ...
      return _result(target, before, after, [], None, None, applied=False)
  ...
  if not applied:
      out["note"] = "值与当前一致，未写入、未产生新备份。"
  ```
- **触发条件**：`state.fusionSources` 过期（另一标签页/客户端已改，或先前的保存响应只更新了 fusion 之外的状态）时，用户点开关 → 服务端对比 `entry.enabled` 发现已等于提交的 `enabled` → 返回 `changed: []`、`applied=false`、`note`；UI 只根据 `next` 拼提示，仍说「已写入 configs/...（写前已备份）」。
- **影响**：向用户谎称发生了写入和备份，误导其认为可回滚/已完成变更。
- **修法**：判断 `data.changed` 是否含 `enabled`；为空时显示 `data.note || '值与当前一致，未写入、未产生新备份'`；回滚分支同理查看 changed/restored。
- **测试建议**：直接把服务端返回 `{changed: [], note: '值与当前一致…'}` mock 给 `fusionToggle`，断言不出现「已写入」「写前已备份」。
- **信心**：确认（服务端确有该返回；UI 未读 `changed`/`note`）。

### UI2-09 · P2 · MISSING — 没有「清除已保存 API Key」入口，留空等于保留

- **file:line**：`ui/index.html:2410-2411`；对照 `app/server.py:1635-1637`、`1659-1672`
- **证据原文**：
  ```js
  $('setApiKey').value = '';
  $('setApiKey').placeholder = s.has_api_key ? '已配置 Key（留空保留）' : '请输入 API Key';
  ```
  ```py
  def _placeholder_api_key(data: Dict[str, Any]) -> bool:
      """留空与回显掩码都表示“未重新输入 Key”，不是可提交的新凭据。"""
      return str(data.get("api_key") or "").strip() in ("", MASKED_LLM_API_KEY)
  ```
  保存时 `settings = validate_llm_settings(data, saved_key if placeholder else "")`（1659）。页面没有任何清空 Key 的按钮/字段。
- **触发条件**：用户想停用已保存的 API Key（换回环境变量、交还机器、怀疑泄露）→ 只能把输入框留空保存，服务端会沿用旧 Key。
- **影响**：凭据无法从产品界面撤销/删除，只能手工改 `configs/llm_config.json` 或用其他手段；「该有但没有」。
- **修法**：在模型设置 API Key 行加「清除已保存 Key」操作（明确二次确认）；`/api/settings` 接受显式 `clear_api_key: true` 并写回空 key（注意 env 优先级与 override_env 的语义，审计不得记录 key 值）。
- **测试建议**：保存 key → 点清除 → GET `/api/settings` 的 `has_api_key=false`，随后分析请求不带 Authorization；留空保存仍保留旧 key 的既有行为不被破坏。
- **信心**：确认（服务端占位逻辑 + 页面无清除入口）。

### UI2-10 · P2 · DESIGN — `loadModelRef` 清空 `fusionDraft`，刷新/重开弹窗静默丢掉未保存的权重输入

- **file:line**：`ui/index.html:2950-2952`、`3054`、`3819-3821`、`3831-3834`
- **证据原文**：
  ```js
  const seq = ++state.modelRefSeq;
  state.fusionMsg = null;
  state.fusionDraft = {};
  const [accRes, fusRes] = await Promise.allSettled([api('/api/model_accuracy'), api('/api/fusion_sources')]);
  ```
  ```js
  $('modelRefRefresh').addEventListener('click', async () => {
    $('modelRefRefresh').disabled = true;
    try { await Promise.all([loadModelRef(), loadGatewayStatus(true)]); } finally { $('modelRefRefresh').disabled = false; }
  });
  ```
- **触发条件**：在一个权重输入框里改了数字（还没点「保存权重」），点「刷新」或「刷新探测」（`openModelRef` 也会重新 `loadModelRef`）。input 监听把输入存进 `fusionDraft`（3833），但 `loadModelRef` 开头无条件清 `{}`，重渲染后输入回到旧值。另外每次整块 `box.innerHTML = out.join('')`（2937）都会重建 DOM、丢掉键盘焦点。
- **影响**：用户刚输入的调参值不提示就消失；想连续改多个权重时每次刷新都要重输。属「反人性」易踩坑。
- **修法**：不要在 `loadModelRef` 里清 `fusionDraft`；仅在成功保存（delete name）、回滚成功或用户明确「放弃修改」时清；重渲染时保留焦点或局部更新。
- **测试建议**：改输入框值（不保存）→ 点刷新 → 断言草稿值仍在输入框；断言 `state.fusionDraft` 在请求前后不变。
- **信心**：确认（`loadModelRef` 是 modelRefRefresh 的必经路径）。

### UI2-11 · P2 · DESIGN — 测试连接与保存设置只禁用被点按钮，两个请求可并发

- **file:line**：`ui/index.html:2429-2431`、`3809-3810`
- **证据原文**：
  ```js
  async function saveSettings(testOnly = false) {
    const button = $(testOnly ? 'testSettings' : 'saveSettings');
    button.disabled = true;
  ```
  ```js
  $('saveSettings').addEventListener('click', () => saveSettings(false));
  $('testSettings').addEventListener('click', () => saveSettings(true));
  ```
- **触发条件**：点「测试连接」后、15 秒超时内再点「保存设置」（另一个按钮未被禁用）。
- **影响**：两个 POST（`/api/settings/test` 与 `/api/settings`）并发；谁先返回谁先写 `settingsMsg`，可能出现「测试连接成功…下一步：点保存设置」或「测试连接失败」盖在已保存的结果上（反之亦然）。也增加重复保存/旧表单数据覆盖的机会。
- **修法**：引入 `settingsBusy` 统一禁用两个按钮（保存成功后重新启用）；在发送前快照表单，返回时若表单已变则提示重试。
- **测试建议**：mock 两个接口分别用不同延迟 resolve，连点两个按钮，断言第二个按钮期间 disabled、只允许一个在途请求且最终消息与最后一个完成的操作一致。
- **信心**：确认（两按钮分别只禁用自身）。

---

## 已核对、未发现问题（正向证据）

- **XSS/HTML 注入（本段）**：逐条检查 1610-3050 内所有 `innerHTML` / 模板字面量插值；动态文本均经过 `esc()`，`state.aiError` 走 `textContent`（2480）；`renderSettings`/`renderFusionItem`/`renderGateway*`/`renderAiOverview`/`renderAiGuide` 的字段全部打码转义；布尔量只用于 class/文案选择。未发现可利用的未转义注入点。`esc()` 定义 1989 覆盖 `& < > " '`。
- **Key 不回显**：`renderSettings` 只读 `has_api_key`/`key_source` 并清空输入框（2410-2415）；`public_llm_settings` 的 `api_key` 是 `********`（src/llm.py:117-134）；本报告的 UI 代码无 `api_key` 值渲染。
- **引用完整性**：该段所有 `$('id')`、`getElementById` 所引用的静态 id 都在 DOM 中存在（脚本比对 76 个 `$(` id，无缺失）；全文无重复 id（369 个 id）。示例图片 6 个文件均存在于 `ui/examples/`，`showSamples` 的 6 个名字与之对齐。
- **辅助函数**：该段调用的 `renderReport`、`showMedia`、`humanErrorHtml`、`loadModelRef` 等 28 个函数均有定义；单标签/对话框 `aria-labelledby` 目标均可解析。
- **语法**：把整段 `<script>` 抽出后用 bundled node `--check` 通过（exit 0）。
- **接口字段**：对照 server.py 核过 `/api/status`、`/api/settings`、`/api/settings/test`、`/api/ai_overview`、`/api/model_accuracy`、`/api/fusion_sources`（含 `sources`、`builtin_sources`、`user_models`）、`/api/gateway_status`、`/api/fusion_sources/{toggle,weight,rollback}`；`fusionToggle` 用的 `state.fusionSources.sources` 确实存在（server.py:2658），`renderFusionItem` 依赖字段均存在。
- **危险操作**：`fusionRollback` 有 `confirm()` 二次确认（3026）；`restoreImage` 遇到 stale 响应/已有新文件会放弃（2157）；`api()` 413 有明确 64MB 提示；`esc()` 用在错误信息。

## 旧审计对照（r883；只做全文件 grep，未重审他人范围）

- `AUDIT_CODE_r883` **P0-1**（GUI 从未读取 `analysis_errors`）：当前 `ui/index.html` 已出现 `analysis_errors` 展示（5392、5513，属 ui3 行段）——是否充分请由 ui3/lead 复核；本段不重复计。
- `AUDIT_CODE_r883` **P2-14**（`event_error` UI 不读）：`ui/index.html` 中仍 0 处 `event_error`（server.py:3836 仍写入响应）。**r883 仍存在**；已由 audit-server-1 报为 server 侧问题，本报告不重复列入 findings。
- 本报告读到的 1526–3050 段内未发现 r883 已列的 UI XSS/回显问题复现。
- `ux_reaudit_r894_findings.json` 的 UX-11（接入指引仍是「模型设置→API Key」旧单模型口径）在本段 AI 指引对话框 1559–1580 仍可见；属 UX 旧问题，未重复计。

## 覆盖范围

### 已逐行读完（本次负责）
- `ui/index.html` **1526–3050** 全部 1525 行（分块：1526–1825、1826–2125、2126–2425、2426–2725、2726–3055 截到 3050）。含高级设置/帮助/AI 指引/AI 透明/模型来源/提示词模板的 dialog 尾部 markup，以及 JS 开头：state、UX_COPY、esc/api、导航与输入锁、clearReport/beginAnalysis/finishReport/openReport/restoreImage/restoreLatest、boot/renderEnv/权重提示、值班总览、模型设置、AI 透明、识别准确率表、融合来源、网关/融合编辑等。

### 为确认接口/触发条件而额外读的上下文（不属于本次逐行范围，未在此报告新问题）
- `ui/index.html`：856–1005（shell/sidebar，验证 inert 范围）、1440–1525（设置/高级设置前半）、3051–3110（openModelRef 结尾与 preset）、3170–3289（selectTab/loadEvents 开头）、3530–3559、3806–3875（事件绑定）、4231–4310（setFile/showMedia）、4357–4401（humanErrorHtml/renderStartGuide）、4490–4540（runAnalysis）、5586–5678（renderReport）、5679–5689。
- `app/server.py`：292–531、1110–1214、1598–1807、1942–2036、2080–2199、2363–3002、3212–3585、3576–3840 局部、3844–3889、4490–4506。`src/events.py:235-314`、`src/llm.py:30-134`。
- 只做 grep/字段对照，未对上述范围给结论；它们分别由 ui1/ui3/ui4/server 其他 agent 负责。

### 未覆盖 / 限制
- 未逐行读 `ui/index.html` 1–1525、3051–6098 的其余部分（他人负责）；上文「额外读的上下文」只用于确认字段/触发，不是通读。
- 未启动服务、未做浏览器点击/截图复现、未联网、未跑 pytest；唯一执行的是 `node --check`（提取的内联脚本，通过）与 DOM id/定义存在性的静态脚本检查。结论均为静态阅读 + 接口字段核对，标「确认」指代码路径确定，不是运行时复现。
- 未审计准确率数字本身（按用户 21:57 口径）。
- 并发编辑：未在审计期间改写任何项目文件；快照哈希见文首。

## 可接活（给 lead）

1. 修完 UI2-01 后补一个 `/api/events` 全库聚合计数的回归测试与前端断言。
2. 若需要，可对 UI2-02/03/06/08 的「服务端响应字段在 UI 是否被消费」做一次小范围自动化测试（mock fetch）。

---

## 后记：fix-ui-logic-r896 之后的复核（22:53，非快照结论）

- 本报告的 findings 均以上文快照（6098 行，SHA-256 `67B1…5ED2`）为准；随后 audit-ui-4 的 `fix-ui-logic-r896` 修改了 `ui/index.html`。
- **UI2-01 已修（fix-ui-logic 后当时复核）**：当时 `ui/index.html` 6195 行 / SHA-256 `76DE64F00E5A601B41FC7B44BDFB517ABB7FBFACDB0779250A813558990DB9C2`；新增 `dutyAlertEvent`、`loadDutyAlertCount()`（当时 2346-2369）与重写的 `renderDutyOverview()`（当时 2371-2395），告警数改走独立 `/api/events?limit=100000` 并单独记 `dutyAlertsError`、失败保留旧值并标「可能过期」。**残余（P2 级）**：仍是前端拿 `limit=100000` 条近似全库计数，超过 10 万条会少算；audit-ui-4 已注明，建议后续按本报告 UI2-01 的修法加 server 端 SQL 聚合。
- **后续（02:15 后）**：`reports/fusion/qa/p2_status_audit-ui-1.json` 把 UI2-02…UI2-11 全部记为 `fixed`（各带修法与 `tests/test_p2_ui_r896.py` 用例）。我抽查当前 `ui/index.html`（6959 行，SHA-256 `E0CEBABDCD7B157D5E8E62E20B5972CF0D07FF6CA93AAA88A1D0670521EC558B`）可见 `settingsDirty`、`settingsBusy`、`aiOverviewSeq`、`fusionWeightText`、`fusion_user_model`、`audit_error` 及写成功后 `loadGatewayStatus(false)` 等修复落点。因此按 02:15 账本，本报告 11 条均已修（UI2-01 另见上）。
- 行号说明：以上快照行号已随后续修复整体偏移（例如原 2344 起的总览函数现在 2456 起），引用当前文件需重新定位；我未复跑新增 UI 回归（audit-ui-1 报 `test_p2_ui_r896.py` 16 passed）。
- 残余未清：UI2-01 的 `limit=100000` 前端近似计数仍在（当前 2465–2479 行），如需全库精确请接 server 端 SQL 聚合。

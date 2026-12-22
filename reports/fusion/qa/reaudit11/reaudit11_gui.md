# R11 第二遍全面复审 · GUI（`ui/index.html` 全文 + `/api` 路由契约）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `15be2abfe79ba8eef00811ea29d9a970ec8a3ef4`
- 复审对象：`ui/index.html` **全文**（read 工具 7458 行；SHA-256 `50004D43AE82332704AEDC0A04DE6F22198BA8DD7351203B899BEE8429B07F40`），逐段读完；对照 `app/server.py`（8057 行，SHA-256 `5F793921555EA34085F88D8E90BEB29567439DCE614E62D5CE52891A96D23CCD`）的路由、请求参数与响应字段
- 方式：逐段读源码 + 静态路由/字段对照 + 无头 Edge（CDP）在**临时项目副本**上跑真实 UI（未改仓库 `ui/ app/ src/ tests/`）+ 相关 pytest
- 结论：**新增 3 条（P0 0 / P1 0 / P2 2 / P3 1）**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R11-GUI-01** | **P2** | 状态/竞态 · 丢更新 | `ui/index.html:5222-5227, 5233-5235, 5410-5428`（+ `5181-5192`） | 同一档案的用途 checkbox 在顶部用途列和「全部模型档案」各有一份；快速连续取消两项时，第二次 PATCH 用尚未重绘的旧 checkbox 把第一项重新勾回去（服务端与 UI 都只保留了其中一项取消） |
| **R11-GUI-02** | **P2** | 在途 GET · 覆盖输入 | `ui/index.html:5445-5457, 5458-5459`（入口 `3472`） | `loadPreferences()` 只在发请求前检查 `prefsDirty`；GET 在途时用户输入的偏好会被迟到响应 `fillPreferences()` 静默覆盖，且 `prefsDirty` 被清成 false（保存会写回旧值） |
| **R11-GUI-03** | **P3** | 文案/状态矛盾 | `ui/index.html:6992, 6521`（对照正确分支 `6716`） | `human_review_enabled=false` 时 `analysis_failed` 是 `record_only`（同页横幅写「仅记录，不入队」），但失败风险卡和「模型思考」底部仍断言「该事件已进入人工复核队列」 |

---

## R11-GUI-01 · P2 · 用途 checkbox 两套 DOM 副本 + 无在途锁 → 连续取消两项只生效一项

**位置**

- 顶部用途列：`ui/index.html:5222-5227`（`profilesRecognition` / `profilesRisk` / `profilesOrchestrator`，每个勾选中的档案一个 `input[data-prof-task][data-prof-id]`，`checked` 恒为 true）
- 「全部模型档案」列表：`ui/index.html:5233-5235`（同一档案的 3 个 `input[data-prof-task]`，反映 `p.tasks`）
- 提交逻辑：`ui/index.html:5410-5428`（`toggleProfileTask`）；变更入口 `5439-5441`
- `loadProfiles()` 无序号/代次保护：`5181-5192`

**证据（源码）**

```js
// 5412-5417
const tasks = { recognition: !!(p.tasks || {}).recognition, risk: !!(p.tasks || {}).risk, orchestrator: !!(p.tasks || {}).orchestrator };
// R2-UI3-03：连续勾选时 p.tasks 还是旧的；以当前 DOM 勾选状态为准 …
document.querySelectorAll('input[data-prof-task]').forEach(cb => {
  if (cb.dataset.profId === id) tasks[cb.dataset.profTask] = !!cb.checked;
});
tasks[task] = !!checked;
```

`document.querySelectorAll('input[data-prof-task]')` 会同时命中**顶部用途列（DOM 在前）**和**「全部模型档案」（DOM 在后）**两份 checkbox。用户点顶部列取消一项后，`loadProfiles()` 返回并 `renderProfiles()` 重绘之前，第二份（`profilesList` 里的）checkbox 仍是旧状态 `checked=true`，for 循环里后遍历到的它会把顶部列刚取消的结果**覆盖回 true**；循环后只对当次点击的 `tasks[task] = checked` 做了纠正。于是用户点第二项时，body 里第一项又变成 true。同时两次 `toggleProfileTask` 并发发出、没有 per-profile in-flight 锁，`loadProfiles()` 又没有序号，后到的旧响应还可以再覆盖界面。

**触发（真实 UI，无头 Edge 1440×900；临时项目副本，仅 1 个已启用档案 `default`：recognition=true、risk=true、orchestrator=false）**

1. 打开「模型设置」→ 多模型 / API Key 管理，等列表出现（顶部「识别模型」「风险分析模型」各有 `default` 勾选，`全部模型档案` 也是三项勾选）。
2. 在**同一个 JS 任务**里先点「识别模型」列里 `default` 的 checkbox，再点「风险分析模型」列里 `default` 的 checkbox（等价于网络往返内快速点两下；两次点击之间没有任何 `loadProfiles` 重绘机会）。
3. 两次 PATCH 请求体实际被 CDP 捕获为：
   - `{"recognition":false,"risk":true,"orchestrator":false}`
   - `{"recognition":true,"risk":false,"orchestrator":false}` ← **第二次把刚取消的 recognition 又改回 true**
4. 两次 PATCH 都返回 200 后，读取 `r892.profiles[0].tasks` 与 `/api/profiles`：只剩一项被取消。

**实测输出**（`%TEMP%\r11gui\checkbox_result.json` / `checkbox_result_2.json`）

```text
before: default tasks {recognition:true, risk:true, orchestrator:false}
clicked: aChecked=false, bChecked=false        # 两个顶部 checkbox 都已经显示为未勾选
PATCH#1: {"recognition":false,"risk":true,"orchestrator":false}
PATCH#2: {"recognition":true,"risk":false,"orchestrator":false}
after (UI):  tasks {recognition:true,  risk:false}   # 第一次取消(recognition)被吞
msg: 用途已更新：识别
# 再重置为 true/true 复跑一次：
after (UI):  tasks {recognition:false, risk:true}    # 这次是第二次取消(risk)被吞
msg: 用途已更新：风险
# 两次 GET /api/profiles 的服务端状态与上面的 UI after 完全一致 → 不是显示层过期
```

**影响**：用户以为已取消的用途（例如不再让某档案参与「风险分析」或「识别」调度的计费/可用校验）被悄悄重新勾上；没有提示，操作成功 toast 还只显示剩下的那一项。档案用途同时决定模型评测的可选性（bbox56→recognition，risk71→risk）与 dispatcher 的候选。

**判定/去重**：这是 **R2-UI3-03**（「后一 PATCH 用旧的 `p.tasks` 覆盖前一 PATCH」）修复后的新反例——修复只把来源从 `p.tasks` 换成 DOM，但 DOM 里同一用途有**两套 checkbox**，且修复没有加 in-flight 锁/`loadProfiles` 序号；本次复现的触发（两份 checkbox 的旧值互相覆盖）与旧报告不同。不是原条重报。

**修法（建议）**
- 给 `profilesBox` 只保留一份 truthful checkbox（例如把顶部列改成非输入的状态展示，或 `onProfilesChange` 时立即把同 `profId+task` 的所有副本同步为 `cb.checked`），提交时以**单一数据源**为准；
- 每个 profile 一个 in-flight 标记/队列（`state.profileTaskBusy[id]`），在 PATCH 完成并 `loadProfiles()` 重绘之前拒绝/排队下一次变更；`loadProfiles()` 加请求序号（`profileSeq`），只接受最新响应；
- 取消修改时同时给出成功 toast 的 `selected_tasks`，并修掉「只更新了一部分」的假象。

**测试建议**：Node 纯函数或 CDP 复现上面 4 步；断言发送的第二个 PATCH body 里 `recognition` 不会被回改，且最终 `r892.profiles[0].tasks` 对两项取消都为 false；并发 2 个 PATCH 的乱序响应下界面不复旧。

---

## R11-GUI-02 · P2 · `loadPreferences()` 在途 GET 回来仍无条件 `fillPreferences()`，抹掉用户刚输入的值

**位置**：`ui/index.html:5445-5457`（`loadPreferences`）、`:5458-5459`（`fillPreferences` 里 `state.prefsDirty = false`）、入口 `:3472`（每次 `selectTab(settings)` 无条件调 `loadPreferences()`）

**证据（源码）**

```js
// 5445-5452
async function loadPreferences() {
  if (!state.live) return;
  // R2-UI3-02：未保存的偏好修改不能被切 tab / 清理后的服务端回填静默覆盖。
  if (state.prefsDirty) return;            // ← 只在发起请求前检查
  try {
    const data = await api('/api/preferences');
    r892.prefs = data.prefs || {};
    fillPreferences(r892.prefs);           // ← await 后不再检查 prefsDirty/序号
```

对照同一文件已修好的设置表单：`:2553` `if (seq !== settingsLoadSeq || state.settingsDirty) return false;`（await 之后有复查）。偏好这一段没有这层保护，也没有 `prefsSeq`。

**触发（真实 UI + 延迟的 /api/preferences；无头 Edge）**

1. 打开「模型设置」，偏好区 `alert_debounce_frames` 初始为 `2`。
2. 让 `/api/preferences` 的 GET 延迟 1500ms（脚本里用 `window.fetch` 包装该路径；等价于本地服务繁忙/慢网络）后调用 `loadPreferences()`（与点回 settings tab 的 `selectTab:3472` 同一条路径）。
3. 请求未回时把「告警防抖帧数」(`#prefDebounce`) 改成 `7` 并触发 `input`（`state.prefsDirty=true`）。
4. 1500ms 后响应到达：`#prefDebounce` 变回 `2`，`state.prefsDirty` 变回 `false`。

**实测输出**（`%TEMP%\r11gui\prefs_result.json`）

```text
before: {debounce:"2", dirty:false}
during: {debounce:"7", dirty:true}       # 用户刚输入
after : {debounce:"2", dirty:false, r892.prefs.alert_debounce_frames:2}   # 被覆盖且脏标记被清
```

**影响**：用户改到一半的偏好被服务端旧值静默替换，并且表单显示「未修改」（`prefsDirty=false`）。若用户随后点「保存偏好」，写入的是被覆盖后的旧值，而且没有任何提示；同样的在途窗口也能盖掉「告警防抖帧数 / workers / 预算 / retention_days / 各 opt-in」等安全相关开关。

**判定/去重**：R2-UI3-02 的「切 tab 时覆盖脏表单」修复（入口 `if (state.prefsDirty) return`）仍闭合；本条是**在途响应**这条新路径（发起时还不脏，await 之后才脏），与旧报告不同，属「修复不闭合」的新反例。

**修法（建议）**：`loadPreferences()` 开头 `const seq = ++prefsSeq;`，`await` 后加 `if (seq !== prefsSeq || state.prefsDirty) return;`（或至少 `if (state.prefsDirty) return;` 不调用 `fillPreferences`）。`savePreferences`/`resetPreferences` 成功后也递增 `prefsSeq` 使旧 GET 失效，和 `loadSettings` 对齐。

**测试建议**：用延迟的 `api('/api/preferences')`（或 CDP `Fetch` 暂停）在 await 期间对 `#prefDebounce` 派发 input，断言响应后值仍为 7、`prefsDirty` 仍为 true；另测慢 GET 在 save 之后返回不会把已保存值改回去。

---

## R11-GUI-03 · P3 · 关闭人工复核后，分析失败卡与思考过程仍写「已进入人工复核队列」（同页横幅写「仅记录，不入队」）

**位置**

- `ui/index.html:6992`（`renderRisk`，`analysis_failed` 卡无条件文案）
- `ui/index.html:6521`（`renderThinking`，`data.analysis_failed` 时无条件追加）
- 正确的条件分支在 `ui/index.html:6716`（`analysisErrorsHtml`，`reviewOff = data.mainpath && data.mainpath.human_review_enabled === false` → 「已记录…仅记录，不入队」）；gate 展示 `:6484` 已写「人工复核开关关闭…不会自动升级…」

**证据**

```js
// 6716：这是有条件的（会区分 human_review_enabled=false）
${reviewOff ? '已记录「分析失败」事件（人工复核已在偏好设置中关闭：仅记录，不入队）。' : '已生成「分析失败」事件进入人工复核队列。'}
// 6992：无条件
${isAnalysisFailed ? '…该事件已进入人工复核队列。' : ''}
// 6521：无条件
if (data.analysis_failed) h += '…已生成「分析失败」事件进人工复核队列。';
```

**触发条件与状态**：在偏好设置关闭「人工复核开关」（`human_review_enabled=false`）后，用真实（非 mock）模型跑一次会失败的分析（如 429/超时/内部错误）。`mainpath_wiring` 的 gate 会把 `analysis_failed` 伪 finding 的 `frame_decision` 改成 `record_only`、`needs_human_review=false`、`record_only=true`，`summary.pending_review=0`；`analysisErrorsHtml` 因此显示「仅记录，不入队」。同一屏上 `renderRisk` 的这张卡仍然写「该事件已进入人工复核队列」，`renderThinking` 的「模型思考 / 判定过程」底部又写「已生成…进人工复核队列」，而它上方刚刚显示「人工复核开关关闭：原判定…→…」。

**复现证据**（无头 Edge 里对本页真实的 `analysisErrorsHtml` / `renderRisk` / `renderThinking` 喂入上面的 gate 之后 payload，`%TEMP%\r11gui\wording_result.json`）

```text
bannerSaysOnlyRecord: true
cardSaysQueued:       true
thinkingSaysQueued:   true
thinkingGateShown:    true
```

**影响**：分析失败是安全相关路径；用户在同一屏看到两种相反结论。若相信风险卡/思考过程，会以为失败事件已进入值班复核队列，实际没有入队（`record_only`），可能出现无人跟进。不是die-cast错误，但会误导处置。

**修法（建议）**：把 `analysis_failed` 的两处文案按 `data.mainpath.human_review_enabled === false`（或 finding 的 `record_only`/`frame_decision === 'record_only'`）分支成「仅记录，未入队」；最好抽一个共用 helper，与 `analysisErrorsHtml` 同源，避免多处文案各自维护。

**测试建议**：mock 一个 `analysis_failed + human_review_enabled=false + record_only` 的返回，断言整页文本不再出现「进人工复核队列」，同时出现「仅记录」；再断言 `human_review_enabled=true` 时仍显示「已进入人工复核队列」。

---

## 已核正常 / 未发现新问题（避免重复劳动）

- 所有 `$('id')`、`on('id')`、`getElementById('id')` 引用的元素 id 均能在静态 HTML 或动态模板中找到；抽取唯一 `<script>` 块用 bundled `node --check` → **exit 0**（无语法错误/未定义函数引用）。
- 用无头 Edge 逐个点击 12 个 tab（result/trace/stream/report/records/events/inventory/benchmark/bbox/feedback/versions/settings），并打开「提示词模板」「AI 透明总览」对话框：`Runtime.exceptionThrown` 0 条（`%TEMP%\r11gui\walk_result.json`），页面正常渲染。
- 路由契约：UI 里出现的 `/api/...` 路径与服务端 `@app.*` 路由全部对得上；`/api/events/review-queue`、`/api/events`、`/api/events/duty-alert-count`、`/api/analysis_records`（`cursor` 是 offset 别名，前端优先 `next_cursor`）、`/api/report/<key>/pdf?record_id=`、`/api/retention/{status,preview,run}`（`preview_token`）、`/api/profiles*`、`/api/yolo/corrections`、`/api/benchmark/*`、`/api/stream/*`、`/api/video/*` 的主要字段（`ok`、`total/has_more/next_cursor`、`queue_count`、`preview_token`、`correction` 等）与 UI 读取一致。
- 分页/截断：事件与记录列表的 `total/has_more/next_offset/next_cursor`、`recordsLoadMore` 的 `seq` 保护；风险台账 >100 的提示（R2-UI4-05）已存在。未发现新的确定性截断问题（incident `limit=100` 的 `count` 语义见 R2-UI4-05，未重报）。
- XSS：本轮新看的 `renderThinking`/`renderProfiles`/`renderBenchResult`/`renderVideoResult`/`loadIncidentLedger` 等所有 `${...}` 均过 `esc()`；未发现新的可注入字段（`renderAccuracy` 的数值列、`r892TimelineHtml` 的 `count` 为服务端数字）。
- 三条大轮询（bench/video/stream）的 404/瞬时失败处理与 `stopped` 状态：stream 已含 `stopped`，video 的 `stopped` 只能通过 UI 没有暴露的 `POST /api/video/jobs/<id>/stop` 触发（与 `reaudit2_audit-ui-4` 记录的可达性判断一致），本轮不作为新缺陷。
- 偏好/设置/清单等已有 dirty 守卫的路径（`loadSettings` 的 seq+dirty 复查、`inventorySeq`、`loadEvents`/`loadAnalysisRecords` 的 seq）本轮读代码确认仍在。

## 未重报

按要求不重报已记录未修的：`R9-A-06`、`R9-B-02..06`、`R6-B-02`、`R2F-01`。

## 测试与探针

- `pytest -q tests/test_ui_logic_fixes_r896.py tests/test_ui_wave2_r892.py tests/test_p2_ui_r896.py tests/test_gui.py tests/test_p2_ui_pagination_r896.py` → **81 passed in 11.80s**（`%TEMP%\r11gui\pytest_gui.txt`；PowerShell 把 ffmpeg/opencv 的 stderr 噪声记成 exit 1，pytest 本身最后一行是 81 passed）。
- 探针脚本（全部在 `%TEMP%\r11gui\`，临时项目根 `%TEMP%\r11gui\proj\`，起 Flask 于 127.0.0.1:8857；**未改仓库文件**）：
  - `cdp_checkbox.mjs` → `checkbox_result.json`、`checkbox_result_2.json`（R11-GUI-01；真实 UI 的两次 checkbox 点击 + CDP 抓 `Network.requestWillBeSent` 的 PATCH body + `/api/profiles` 状态）
  - `cdp_prefs.mjs` → `prefs_result.json`（R11-GUI-02；延迟 `/api/preferences` 的 fetch 包装）
  - `cdp_wording.mjs` → `wording_result.json`（R11-GUI-03；真实 `analysisErrorsHtml`/`renderRisk`/`renderThinking` 文本断言）
  - `cdp_walk.mjs` → `walk_result.json`（12 tab + 两个 dialog 无异常）
  - `run_server.py`（临时副本的 create_app 启动脚本）
- 仓库 `ui/index.html` 与 `app/server.py` 在 `git status --short` 中无改动（复审只读；仅新增本报告）。

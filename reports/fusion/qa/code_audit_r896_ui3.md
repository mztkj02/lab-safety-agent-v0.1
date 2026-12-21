# code_audit_r896_ui3 — ui/index.html 3051–4575（弹窗/状态/渲染/请求）

- 审查员：audit-ui-3（独立只读审查）；时间：2026-12-21 22:10 +08
- 范围：`ui/index.html:3051–4575`（逐行通读，260–350 行/段）；对照 `app/server.py` 的接口/字段。
- 快照：`ui/index.html` 6098 行，400312 bytes，mtime 2026-12-21 20:42:24，SHA256 `67B1D5D27F3E6A63B8DB3F829C3599B0AF0DA1E0D8DC06F73B1E690A3C485ED2`（审查期间未变）。
- 未改任何代码、未跑应用、未联网、未打印 .env/key。只新增本文件与 `code_audit_r896_ui3.json`。
- r883 对账：`AUDIT_CODE_r883.md` / `AUDIT_SECURITY_r883.md` 未发现针对本段前端逻辑的既有条目 → 主表 17 条均标 **new**（无「r883 仍存在」）。另有 2 条与同轮 ui2 重复（UI3-02→UI2-04、UI3-17→UI2-01），已移到文末「跨组重叠」，**不计入**本报告计数。

## 结论

- **0 P0 / 3 P1 / 14 P2**（主表 17 条）：BUG 12、DESIGN 3、MISSING 2。另有 2 条与 ui2 重复（UI3-02、UI3-17）见文末，不计数。
- 最重 3 条：**UI3-01**（被拒文件后旧文件仍是 state.file，重跑分析错样本）、**UI3-04**（bbox 手改数值非法时提交仍发旧坐标，把错框写入硬覆盖）、**UI3-03**（首屏测试连接 260ms 抢跑 loadSettings，测的是空/旧配置）。另 **UI3-02** 与 ui2 的 UI2-04 重复：切 tab/重复点当前 tab 会清掉未保存的 API Key、手填 base_url/模型（P2，见文末）。
- 无 P0：本段未发现可被未授权方利用的 innerHTML 注入（逐处核对见文末）；数据丢失/误导集中在「未保存输入被自动重载冲掉」「旧状态在异步响应后被写回/继续展示」两类。

## 总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 | r883 |
|---|---|---|---|---|---|---|
| UI3-01 | P1 | BUG | 选了被拒的文件后旧文件仍保持选中；再点「运行分析」会分析旧文件 | `ui/index.html:4247-4268, 4458-4463, 4472-4475` | 确认 | new |
| UI3-03 | P1 | BUG | 首屏「看接入指引 / 测试连接」用固定 260ms setTimeout 抢跑 loadSettings，会把空/旧表单当新配置去测试 | `ui/index.html:4451-4456, 2368-2384, 2418-2435` | 确认 | new |
| UI3-04 | P1 | BUG | 手改 bbox 数值校验失败时只写提示、不改 state.bbox；提交仍把旧框当新框发走 | `ui/index.html:3639-3657, 3700-3715, 3606-3629, 3803` | 确认 | new |
| UI3-05 | P2 | BUG | runTwin 没有请求序号/报告绑定，也无防重：旧报告的推演结果可以写进新报告的 twinBox，连点会重复请求 | `ui/index.html:4193-4229（清空点 2097, 2133）` | 确认 | new |
| UI3-06 | P2 | BUG | 「确认并应用这条纠错」失败时，整张待确认卡被错误横幅替换，批准入口消失且无法原地重试 | `ui/index.html:3745-3760, 3727-3743` | 确认 | new |
| UI3-07 | P2 | BUG | 待确认的 YOLO 纠错只在内存 state.bboxCorrection；切走 bbox tab 再回就清空，后端有 pending 列表但 UI 从不读取，无法再批准 | `ui/index.html:3540-3544, 3195, 3709, 3752（后端 app/server.py:3990-3999）` | 确认 | new |
| UI3-08 | P2 | BUG | 列表「一键复核」与详情表单复核没有共享互斥，同一事件可同时在两条路径 POST，乱序响应把详情写回旧状态 | `ui/index.html:3375-3387, 3504-3524` | 确认 | new |
| UI3-09 | P2 | BUG | openEvent 的响应还要求事件仍在当前筛选结果中，否则静默丢弃；打开失败也只写到列表顶部的 eventSummary | `ui/index.html:3414-3434` | 确认 | new |
| UI3-10 | P2 | BUG | 413 的专用人话错误映射是死代码：api() 对 413 抛的 Error 不带 status，最终落到「系统内部出错」 | `ui/index.html:4328, 1998-2000（见 4341, 4357-4362）` | 确认 | new |
| UI3-11 | P2 | BUG | 「三步开始」的折叠状态在已接入→未接入(或离线)时卡住：折叠着、展开按钮又被 hidden，三步与操作按钮再也展开不了 | `ui/index.html:4377-4397, 356, 4368-4374` | 确认 | new |
| UI3-12 | P2 | DESIGN | 试剂登记成功后只清「名称/备注」，别名、存放位置、危害类别、形态、登记人全留着；登记下一条时会把上一条的别名/柜位一起提交 | `ui/index.html:3158-3160, 3144-3153, 3110-3117` | 确认（行为；是否故意『沿用上一条』未注明） | new |
| UI3-13 | P2 | DESIGN | 切换「服务商」下拉会无提示覆盖用户手填的 base_url / 模型名 / 图片格式 | `ui/index.html:3864-3876` | 确认 | new |
| UI3-14 | P2 | DESIGN | 提示词模板编辑器的未保存内容会被「新建我的模板/编辑/复制」直接覆盖，关闭弹窗(Esc)无未保存提示 | `ui/index.html:3995-4028, 4157-4163, 4138-4145, 4094, 4182-4185` | 确认（行为；UX 取舍） | new |
| UI3-15 | P2 | MISSING | /api/analyze 没有超时、AbortController 或取消按钮；请求挂住时 runBtn 永久 disabled 且整个输入区 inert，只能刷新 | `ui/index.html:4498-4534, 2043-2049（api 1991-2011 无 timeout）` | 确认 | new |
| UI3-16 | P2 | MISSING | 事件列表无分页/加载更多，只拿后端默认 limit=200；超过 200 条后旧事件不可达且计数被截断不提示 | `ui/index.html:3260-3271, 3287-3289（app/server.py:3849-3851, 3869-3873）` | 确认 | new |
| UI3-18 | P2 | BUG | loadInventory 失败时只换列表文案，不清 invWarnings，旧相容性提醒留在「登记表读取失败」下面 | `ui/index.html:3097-3104, 3131-3138` | 确认 | new |
| UI3-19 | P2 | BUG | YOLO 纠错提交/批准的响应没有帧/报告序号保护，切帧后旧帧的「待确认」卡仍会显示（且卡片不标帧名） | `ui/index.html:3697-3725, 3745-3760, 3727-3742, 3800, 3571-3592` | 确认 | new |

## 详情

### UI3-01 [P1 · BUG] 选了被拒的文件后旧文件仍保持选中；再点「运行分析」会分析旧文件

- **位置**：`ui/index.html:4247-4268, 4458-4463, 4472-4475`
- **证据原文**：
  - `4253-4256: if (!isImage && !isVideo) { showResultError('文件类型不支持：…'); return; }`
  - `4262-4264: if (file.size >= 64 * 1024 * 1024) { showResultError('文件须小于 64 MB，请先压缩或截取片段后再上传。'); return; }`
  - `3782: input.addEventListener('change', () => { setFile(input.files[0]); input.value = ''; });`
  - `4475: if (!state.file) { showResultError('请先选择一张图片或一段视频'); return; }`
- **触发条件**：已选有效图片 A（state.file=A）后，再从文件选择/拖放选一个后缀不被支持的文件（.txt/.exe…）、0 字节文件或 ≥64MB 文件。setFile 的每个拒绝分支都只 showResultError 后 return，不触碰 state.file/preview；input.value 已被 3782 清空。之后回到场景分析再点「运行分析」（runBtn 仍可用）。
- **影响**：界面显示红色「检查输入/失败」，实际 state.file 仍是 A；点运行会把 A 当成本次素材上传，报告、事件、成本都记到 A 上。用户以为新文件被拒，却拿到上一张图（可能是别的事故）的风险结论——安全结论对应错样本。
- **修法**：在 setFile 任一拒绝分支先清掉旧选择（resetFileSelection() 或至少 state.file=null、清 preview/fileBar、clearReport），再 showResultError；或保留旧选择但把「当前仍选中：A」显式显示并在 runAnalysis 前 confirm。最简：拒绝新文件即清空旧选择。
- **测试建议**：浏览器：先 setFile(a.png) 成功 → 再选 a.txt → 断言 state.file===null、preview/fileBar 已清空；点运行分析只提示「请先选择…」，不发 /api/analyze。对 0 字节与 ≥64MB 分支同样断言；再选回 a.png 应恢复正常。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-03 [P1 · BUG] 首屏「看接入指引 / 测试连接」用固定 260ms setTimeout 抢跑 loadSettings，会把空/旧表单当新配置去测试

- **位置**：`ui/index.html:4451-4456, 2368-2384, 2418-2435`
- **证据原文**：
  - `4451-4455: function runConnectionTestFromGuide() { closeAiGuide(); selectTab($('tab-settings')); // 等设置表单加载完再发测试请求，避免拿空表单去打。 setTimeout(() => { saveSettings(true); }, 260); }`
  - `2368-2374: async function loadSettings() { … const data = await api('/api/settings'); if (seq !== settingsLoadSeq) return; renderSettings(data.settings);`
  - `2429-2434: async function saveSettings(testOnly = false) { … api(testOnly ? '/api/settings/test' : '/api/settings', { … body: JSON.stringify(readSettings()) });`
- **触发条件**：页面刚打开、/api/settings 响应慢于 260ms（本地首次读盘/服务刚起），或 boot 的 loadSettings 还在途时点首屏「看接入指引 / 测试连接」；或之前设置读取失败。selectTab 启动的 loadSettings 是异步且未 await，定时器 260ms 后直接 readSettings()（2418-2426）。
- **影响**：POST /api/settings/test 可能拿到初始空表单或上一次的旧配置：弹出「请先填写 API Key」或测的是旧服务商/旧 Key；若旧值仍在，会显示「连接成功」但测的并不是用户刚想测的模型/网关。用户被误导以为配置可用。
- **修法**：让 selectTab/loadSettings 返回（或缓存）同一个 in-flight Promise，runConnectionTestFromGuide 里 await loadSettings()（并等 pendingAiPreset 应用完）后再 saveSettings(true)；删掉 260ms 魔法延时；等待期间禁用测试按钮。
- **测试建议**：CDP/Fetch 让 /api/settings 延迟 800ms，再点首屏测试连接：/api/settings/test 只能发一次且必须在 settings 返回之后，body 与最终表单一致；/api/settings 失败时应提示先修好设置而不是盲发 test。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-04 [P1 · BUG] 手改 bbox 数值校验失败时只写提示、不改 state.bbox；提交仍把旧框当新框发走

- **位置**：`ui/index.html:3639-3657, 3700-3715, 3606-3629, 3803`
- **证据原文**：
  - `3648-3651: if (box[2] <= box[0] || box[3] <= box[1]) { $('bboxHint').textContent = '框选需满足 X2 > X1 且 Y2 > Y1。'; return; }`
  - `3652-3655: if (box[0] < 0 || box[1] < 0 || box[2] > natural.width || box[3] > natural.height) { $('bboxHint').textContent = `框选不能超出原图范围（${natural.width}×${natural.height}）。`; return; }`
  - `3713: frame: state.bboxFrame, bbox: state.bbox, original_label: original,`
  - `3803: ['bboxX1', 'bboxY1', 'bboxX2', 'bboxY2'].forEach(id => $(id).addEventListener('change', updateBboxFromInputs));`
- **触发条件**：先拖出一个有效框（state.bbox 已有值）→ 在 X1/Y1/X2/Y2 中手改成非法区间（如 X2 ≤ X1）或超出原图范围并 blur（触发 change）→ 只出现一行 hint，四个输入框仍显示用户新值、state.bbox 仍是旧框 → 直接点「记录 YOLO 纠错（待确认）」。
- **影响**：提交的是旧坐标而不是输入框显示的新坐标：一笔错误 bbox 写进 memory/yolo_corrections（待确认后生效为 YOLO 硬覆盖），用户却以为改的是自己输的数；旧选区高亮仍在（setBbox 未被调用），屏幕同时存在两套矛盾数字。
- **修法**：非法分支同时使 state.bbox=null 并隐藏 #bboxSelection（保留 hint），或把输入框回滚为 state.bbox 的四个值；提交前以四输入框重算并校验，失败则阻止提交并 focus 到对应 input。最简：非法即 clearBbox() 后再写提示。
- **测试建议**：打开 bbox 页拖出有效框 → 把 X2 改小并 blur → 断言 state.bbox 为 null（或输入已回滚）；点提交应被阻止并提示。再填合法值 → 提交 POST body 的 bbox 应与四个 input 完全一致；超界分支同样。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-05 [P2 · BUG] runTwin 没有请求序号/报告绑定，也无防重：旧报告的推演结果可以写进新报告的 twinBox，连点会重复请求

- **位置**：`ui/index.html:4193-4229（清空点 2097, 2133）`
- **证据原文**：
  - `4193-4201: async function runTwin() { if (!state.report) { alert('请先运行一次分析'); return; } const box = $('twinBox'); box.innerHTML = '<p class="hint">推演中…（约 1~2 秒）</p>'; try { const res = await fetch('/api/twin', { method: 'POST', … body: JSON.stringify({ sample_id: state.report.sample_id, report_id: state.report.report_id || '' }) });`
  - `4213-4225: box.innerHTML = `… ${esc(data.meta)} … <img src="${data.contact_sheet}" …> … <a href="${data.gif}" …>…`;  // 之后没有任何 state.report / 序号校验`
  - `2133: $('twinBox').replaceChildren();  // finishReport 清空；2097 clearReport 也清空`
- **触发条件**：报告 A 点「生成推演」→ 1-2s 内切到别的报告（最近分析/历史记录）或开始新分析；A 的响应晚到，把 A 的 rows/contact_sheet/gif 写进 B 的 twinBox。或连点多次（4194 之后没有 disabled/flag），多个请求按返回顺序互相覆盖。
- **影响**：展示在 B 报告下的推演数值/动画来自 A（与当前报告无关的「证据」），严重误导；重复请求浪费后端 CPU 且/或并发写同一个 reports/twin/<key>/twin.gif 造成截断/损坏。
- **修法**：引入 twinRequestSeq（请求前 ++，await 后不匹配则 return）+ 捕获本次 report 引用并在响应时比较 state.report===reportAtCall；请求期间禁用 twinBtn；切换报告时除清空外，同样靠 token 丢弃晚到响应。
- **测试建议**：mock /api/twin 延迟 2s → 点推演后立刻 openReport(B)：A 的响应不应写 twinBox（应为空/新报告状态）；连点按钮只应产生 1 个 POST；快速对 A/B 交替点只显示最后一次的报告 B 结果。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-06 [P2 · BUG] 「确认并应用这条纠错」失败时，整张待确认卡被错误横幅替换，批准入口消失且无法原地重试

- **位置**：`ui/index.html:3745-3760, 3727-3743`
- **证据原文**：
  - `3731-3740: $('bboxResult').innerHTML = `…<h3>YOLO 纠错 …</h3> … <button class="secondary" id="approveBbox" …>确认并应用这条纠错</button>…`;`
  - `3757-3759: } catch (err) { $('bboxResult').innerHTML = `<div class="banner err" role="alert">${esc(err.message)}</div>`; } finally { if (button) button.disabled = false; }`
  - `3755-3756: state.bboxCorrection = data.correction; renderBboxCorrection();  // 只在成功分支重新渲染`
- **触发条件**：点「确认并应用」时后端 400/500/网络失败（如 reviewer 超过 50 字、记录已不存在、服务短暂不可用）。catch 直接覆盖 #bboxResult，把整张卡（含 approve 按钮）清掉。
- **影响**：state.bboxCorrection 仍是那条 pending 记录，但页面没有批准按钮/记录卡，也没有重新渲染；finally 只对已脱离 DOM 的 button 解锁。用户只能重填整张表单再提交（生成另一条 pending 纠错）或切/刷新（state 又被清空，见 UI3-07）。
- **修法**：错误渲染到卡片旁的独立 #bboxResult 内消息槽（不要替换卡片），或 catch 后调用 renderBboxCorrection() 并附错误提示、保留按钮；允许重试。
- **测试建议**：CDP 把 /approve 响应改成 500 → 断言 #approveBbox 仍在、错误文案可见；恢复正常后重点批准应成功且不会产生第二条 correction。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-07 [P2 · BUG] 待确认的 YOLO 纠错只在内存 state.bboxCorrection；切走 bbox tab 再回就清空，后端有 pending 列表但 UI 从不读取，无法再批准

- **位置**：`ui/index.html:3540-3544, 3195, 3709, 3752（后端 app/server.py:3990-3999）`
- **证据原文**：
  - `3540-3543: async function loadBboxSource() { const token = ++state.bboxLoadToken; state.bboxCorrection = null; $('bboxResult').innerHTML = ''; clearBbox();`
  - `3195: if (tab.dataset.panel === 'bbox' && state.live) loadBboxSource();`
  - `全文仅 3709 POST /api/yolo/corrections 与 3752 POST …/approve 两处调用；没有 GET /api/yolo/corrections（server.py:3990 @app.get("/api/yolo/corrections") 可按 status=pending 列出）。`
- **触发条件**：提交一条纠错、看到「待人工确认」卡（尚未点确认）→ 去别的 tab 查别的东西 → 回来（selectTab 再次调用 loadBboxSource→state.bboxCorrection=null、#bboxResult 清空）；或刷新页面。
- **影响**：pending 纠错永远无法从 GUI 批准（没有列表/入口），YOLO 硬覆盖不生效；用户重新提交只会产生重复 pending 记录。这是「该有但没有」的待确认列表 + 内存状态丢失。
- **修法**：进入 bbox 页时 GET /api/yolo/corrections?status=pending 渲染待处理列表（sample/frame/bbox/提交人/时间，可批准/驳回），不要因 loadBboxSource 清空；至少不要在切 tab 时丢 state.bboxCorrection，或在结果区保留未决记录入口。
- **测试建议**：提交一条纠错 → 切到设置再回 → 仍能看到并 approve；刷新页面后 GET pending 能显示并批准 → 下次 YOLO 识别读到硬覆盖；连续两条 pending 都能分别处理。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-08 [P2 · BUG] 列表「一键复核」与详情表单复核没有共享互斥，同一事件可同时在两条路径 POST，乱序响应把详情写回旧状态

- **位置**：`ui/index.html:3375-3387, 3504-3524`
- **证据原文**：
  - `3376: if (state.reviewBusy || !state.live) return;  / 3387: card?.querySelectorAll('button,select').forEach(control => { control.disabled = true; });`
  - `3504-3515: async function submitEventReview(e) { … const event = state.selectedEvent; … const button = $('submitEventReview'); button.disabled = true;  // 没有检查 state.reviewBusy，也不锁任务卡`
  - `3396-3398 与 3521-3524: 两处都会 `state.selectedEvent = data.event; renderEventDetail();``
- **触发条件**：打开某事件详情，选「处置」填现场记录并点「保存复核结果」，在响应回来前点列表同一张卡的「确认成立」/「驳回误报」/改类型。quickReview 只禁用被点那张卡的控件并设置 reviewBusy；详情表单只禁用 #submitEventReview。
- **影响**：两个 POST 并发：服务端可能都成功（同一事件两条复核/detail 被覆盖）或一个冲突报错，但两个请求都已发出；最后返回的 data.event 覆盖 state.selectedEvent，详情显示与最新状态不一致。reviewBusy 只在 quickReview 设置，submitEventReview 完全不参与。
- **修法**：统一复核互斥：两条路径入口都检查/设置同一个 state.reviewBusy（可按 eventId 锁），提交时同时禁用详情按钮与该事件列表卡控件；详情响应加请求序号或校验 event_id/最新 review_id 后再写回 state.selectedEvent。
- **测试建议**：CDP 让第一个复核响应延迟 1s，快速触发另一入口 → 同一事件只允许一个 POST 在途；服务端只出现一条新 review；最终详情内容与 GET /api/events/<id> 的 reviews 末尾一致。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-09 [P2 · BUG] openEvent 的响应还要求事件仍在当前筛选结果中，否则静默丢弃；打开失败也只写到列表顶部的 eventSummary

- **位置**：`ui/index.html:3414-3434`
- **证据原文**：
  - `3422: if (request !== eventDetailRequest || !state.events.some(event => event.event_id === eventId)) return;`
  - `3431-3433: } catch (err) { if (request === eventDetailRequest) $('eventSummary').textContent = '无法打开事件：' + err.message; }`
- **触发条件**：点「查看详情」后，在 GET 返回前改筛选/点刷新让 loadEvents 回来（该事件被筛掉）→ 详情被丢弃且无提示。或 GET 挂起/404 → 只把列表上方的 eventSummary 文案改掉，用户看不到（之后任何 loadEvents 还会覆盖它）。
- **影响**：点击没反应；用户反复点也无反馈；错误信息在列表顶部远处、且会被后续 loadEvents 覆盖。
- **修法**：成功条件只应取决于 request token 与 data.event 是否存在（不要依赖 state.events 过滤结果），详情照常打开并利用已有的 detailOutsideFilter 提示「不在当前筛选」；失败用 #eventDetail 区域显示错误 + 重试按钮并 focus，不要写到 eventSummary。
- **测试建议**：延迟 GET /api/events/<id> 500ms，期间切换 status 筛选 → 详情仍打开且摘要提示「当前事件已不在当前筛选结果中」；404 时错误出现在详情区可见并可重试。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-10 [P2 · BUG] 413 的专用人话错误映射是死代码：api() 对 413 抛的 Error 不带 status，最终落到「系统内部出错」

- **位置**：`ui/index.html:4328, 1998-2000（见 4341, 4357-4362）`
- **证据原文**：
  - `4328: if (err && err.status === 413) return 'bad_request';`
  - `1998-2000: if (res.status === 413) { throw new Error('上传内容超过 64 MB 上限，请先压缩文件或截取片段后重试。'); }  // 这个 Error 未设 status`
  - `4341: return 'internal';`
- **触发条件**：上传触发服务端 413（如文件略小于 64MB 但 multipart 超 MAX_CONTENT_LENGTH，或反代提前拒绝）。api() 走 status===413 的特殊分支，抛出无 status 的 Error，其文案不含「HTTP 413」也不匹配 /超时|JSON|额度|429/ 等规则。
- **影响**：用户看到「系统内部出错 / 分析流程里出现了未预期的异常 / 请把截图发给维护者」，而真正原因是文件过大；丢失了本来正确的中文原因与怎么办，错误分类/埋点也错。
- **修法**：api() 的 413 分支设 e.status=413（或 e.code='413'）后再 throw；uxErrorCode 对 413 命中文件过大专用文案（或 bad_request）；同时把 413 加进 UX_COPY.errors。
- **测试建议**：mock fetch 返回 status 413 → humanErrorHtml 应显示「请求内容不对/换小文件」而非 internal；单测断言 api() 抛出的 err.status===413。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-11 [P2 · BUG] 「三步开始」的折叠状态在已接入→未接入(或离线)时卡住：折叠着、展开按钮又被 hidden，三步与操作按钮再也展开不了

- **位置**：`ui/index.html:4377-4397, 356, 4368-4374`
- **证据原文**：
  - `4391-4396: if (collapse) { collapse.hidden = !configured; collapse.textContent = … } … if (configured && uxStartCollapsed()) box.classList.add('collapsed'); else if (!uxStartCollapsed()) box.classList.remove('collapsed');`
  - `356: #startGuide.collapsed .ux-steps,#startGuide.collapsed .ux-start-actions{display:none}`
  - `2287: renderStartGuide(live ? backend : null, !!live);  // renderEnv 每次状态刷新都会调用；saveSettings 末尾会再 fetch /api/status→renderEnv`
- **触发条件**：已配置模型且用户点过「收起三步」（localStorage labscope.uxStartCollapsed='1'）→ 在设置里清空 Key 保存（saveSettings→fetch('/api/status')→renderEnv→renderStartGuide(backend(d非api),true)）→ configured=false。或运行中后端状态变为非 api/离线。
- **影响**：box 保留 collapsed（configured✓时加的），.ux-steps 与含「去配置模型」「用推荐模型」「看接入指引」的 .ux-start-actions 都被 CSS 隐藏；#startCollapse 因 configured=false 被 hidden，无法展开，只剩标题与状态行。新用户想按引导重新配模型时导引是残的。
- **修法**：未 configured 时强制 box.classList.remove('collapsed')（如 `if (!configured || uxStartCollapsed()) box.classList.add('collapsed'); else box.classList.remove('collapsed')` 但要先 remove），并让 collapse.hidden 只在 configured 且有可折叠态时生效；或始终保留展开按钮。
- **测试建议**：设 localStorage.uxStartCollapsed=1 且已配置 → 保存一个 mock/无 Key 设置 → #startGuide 不应有 collapsed class 且 .ux-steps 可见；保存回 api 后再渲染 → 可折叠且按钮可展开。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-12 [P2 · DESIGN] 试剂登记成功后只清「名称/备注」，别名、存放位置、危害类别、形态、登记人全留着；登记下一条时会把上一条的别名/柜位一起提交

- **位置**：`ui/index.html:3158-3160, 3144-3153, 3110-3117`
- **证据原文**：
  - `3158-3160: $('invMsg').textContent = …; $('invName').value = ''; $('invNote').value = ''; renderInventory(data);`
  - `3144-3153: const payload = { name, hazard_class: $('invHazard').value, state: $('invState').value, storage: $('invStorage').value.trim(), aliases: $('invAliases').value.trim(), by: $('invBy').value.trim(), … };`
- **触发条件**：登记「丙酮」，别名填「丙酮, acetone」、存放「试剂柜A-1」、登记人张三 → 提交成功（只清 name/note）→ 直接填下一个「乙醇」提交，其余字段不变。
- **影响**：乙醇被写成别名「丙酮, acetone」、同柜 A-1、沿用上一条危害类别/形态；页面说明「按名称或别名匹配试剂。登记信息会用于提示词和相容性检查」→ 后续识别可能把乙醇匹配成丙酮，给出错误的相容性提醒。
- **修法**：成功后清空整张表单项（至少 name/aliases/storage/notes/by；hazard/state 重置默认或显式给出「沿用上一条」选项）；提交前可展示「将保存：…」摘要。
- **测试建议**：连续登记两条只改名称的试剂 → 断言第二条 aliases/storage/hazard 为默认/空而非上一条；GET /api/inventory 返回的 item 与表单一致。
- **信心**：确认（行为；是否故意『沿用上一条』未注明）
- **r883**：new（旧审计未针对此段前端条目）

### UI3-13 [P2 · DESIGN] 切换「服务商」下拉会无提示覆盖用户手填的 base_url / 模型名 / 图片格式

- **位置**：`ui/index.html:3864-3876`
- **证据原文**：
  - `3864-3875: $('setProvider').addEventListener('change', () => { const presets = { openai: […], zhipu: […], … }; const preset = presets[$('setProvider').value]; if (preset) { [$('setBaseUrl').value, $('setModel').value, $('setImageFormat').value] = preset; } });`
- **触发条件**：选了某服务商后手工改过 base_url（代理/网关）或模型名 → 再切到别的服务商（只是想看看预设）再切回原服务商 → 手填值被预设覆盖。
- **影响**：手填的自定义网关地址/模型被无提示清掉；保存后可能把 Key 发向另一地址（服务端 key_change_guard 可能拦下）或按错误模型名测试失败，用户需重填。
- **修法**：仅当字段为空/等于上一预设默认值时才预填（dirty 判断）；覆盖前 confirm 或至少提示「已重置为预设」；「自定义」选项不动用户输入。
- **测试建议**：选智谱→手改 base_url→切 openai→切回智谱：手填值应保留或出现确认；字段为空时切换应正常预填预设。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-14 [P2 · DESIGN] 提示词模板编辑器的未保存内容会被「新建我的模板/编辑/复制」直接覆盖，关闭弹窗(Esc)无未保存提示

- **位置**：`ui/index.html:3995-4028, 4157-4163, 4138-4145, 4094, 4182-4185`
- **证据原文**：
  - `3995-4007: function openPromptEditor(template, opts = {}) { … state.ptEditing = { id: …, name: …, … text: t.text || '' };`
  - `4015: box.innerHTML = `<h3>${esc(title)}</h3> …`;  // 无条件重写整个编辑器`
  - `4162: openPromptEditor({}, { isNew: true });  / 4094: if (tpl) openPromptEditor(tpl);`
  - `4182-4185: dlg.addEventListener('close', () => { state.ptDeleteId = ''; state.ptMsg = null; });  // 不清 editor、不警告`
- **触发条件**：在编辑我的模板 A 时打了大段内容 → 点另一张卡的「编辑」「复制为我的模板」或「新建我的模板」→ openPromptEditor 直接把 #ptEditor 重写掉；或按 Esc/× 关闭弹窗再打开后点新建（内容会被清）。
- **影响**：长篇提示词编辑成果被无确认丢失；用户以为还在。
- **修法**：引入 dirty 标记（初始快照 vs 当前 text/name… 或 input 事件置位），openPromptEditor 前若 dirty 则 confirm 放弃/保留；dialog close 时提示未保存并允许取消关闭；或保存草稿。
- **测试建议**：编辑器输入 → 点新建/编辑另一条 → 出现确认；取消则原文仍在；Esc 关闭再打开内容一致；确认放弃才清空。
- **信心**：确认（行为；UX 取舍）
- **r883**：new（旧审计未针对此段前端条目）

### UI3-15 [P2 · MISSING] /api/analyze 没有超时、AbortController 或取消按钮；请求挂住时 runBtn 永久 disabled 且整个输入区 inert，只能刷新

- **位置**：`ui/index.html:4498-4534, 2043-2049（api 1991-2011 无 timeout）`
- **证据原文**：
  - `4500-4501: btn.disabled = true; btn.setAttribute('aria-busy', 'true');  / 2120: lockInput(true);`
  - `4518: const data = await api('/api/analyze', { method: 'POST', body: fd });`
  - `4529-4534: } finally { btn.disabled = false; … lockInput(false); … }  // 只在 await 结束后恢复`
  - `2043-2048: function lockInput(locked) { … for (const id of ['scenario','fileInput','swapSamples','replaceFile','removeFile','advancedBtn','runBtn']) $(id).disabled=locked; … $('dropzone').inert=locked; }`
  - `全文件 grep：无 AbortController、无 signal:、除 4455 外无 setTimeout；fetch 无默认超时。`
- **触发条件**：模型上游卡住/本地服务线程挂起/网络半开（fetch 无默认超时）。界面停在「分析中…」，没有取消/超时重试按钮；切 tab 的「运行分析」也是 disabled，重新选素材也不行（fileInput disabled、dropzone inert）。
- **影响**：一次卡死只能刷新页面（可能丢未保存的设置输入）；慢模型/大图场景无法中止；用户可能多开页面重复请求、重复计费。
- **修法**：给 api() 增加可选 AbortSignal + 超时（如 600s，可配），runAnalysis 创建 AbortController 并提供「取消」按钮；超时/取消时解锁输入并提示「已取消，未产生结果」；视频路径同理。
- **测试建议**：mock /api/analyze 永不 resolve → 应出现「取消」按钮，且可配超时后自动解锁并提示；取消后 runBtn 可再次提交且状态文案正确；不发第二次 analyze 直到用户再点。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-16 [P2 · MISSING] 事件列表无分页/加载更多，只拿后端默认 limit=200；超过 200 条后旧事件不可达且计数被截断不提示

- **位置**：`ui/index.html:3260-3271, 3287-3289（app/server.py:3849-3851, 3869-3873）`
- **证据原文**：
  - `3260-3267: 只 set status / q / review_queue，从不传 limit/offset；3271: data = await api(endpoint + (params.toString() ? '?' + params.toString() : ''));`
  - `3287-3289: const countShown = data.count ?? state.events.length; const queueCount = state.queueCount ?? '—'; $('eventSummary').textContent = `显示 ${countShown} 条事件，待复核队列 ${queueCount} 条。` + …`
  - `server.py 3849-3851: limit = int(request.args.get('limit', '200'))；3869-3873: /api/events/review-queue → review_loop.list_pending(limit=limit)，默认 200，返回无 queue_count。`
- **触发条件**：事件库 >200 条（或待复核 >200 条）。默认队列视图只展示前 200；无「下一页/加载更多」，也无「仅显示前 200 条」字样。待复核队列走 /api/events/review-queue，data.count=返回条数≤200 → 显示「待复核队列 200 条」，但实际可能更多。
- **影响**：早期的高风险事件/待复核被隐藏在 UI 外；值班总览「待复核 X」被截到 200，用户以为清完了。
- **修法**：传 limit 并在 UI 显示「共 N / 已显示前 200，加载更多」；为 review-queue 返回 total/queue_count；或按时间分页（offset / before_id）；队列计数不要拿返回数组长度当总数。
- **测试建议**：seed 250 条事件/待复核，打开事件 tab：应有加载更多/截断提示，队列计数显示 250，且能翻到第 201 条；status/q 筛选下也一致。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-18 [P2 · BUG] loadInventory 失败时只换列表文案，不清 invWarnings，旧相容性提醒留在「登记表读取失败」下面

- **位置**：`ui/index.html:3097-3104, 3131-3138`
- **证据原文**：
  - `3102-3104: } catch (e) { $('invList').innerHTML = '<p class="empty">登记表读取失败（后端未连接？）。</p>'; }  // 没有 $('invWarnings').innerHTML=''`
  - `3131-3138: $('invWarnings').innerHTML = warnings.length ? `<div class="banner warn"><b>相容性提醒 ${warnings.length} 条</b>…` : '';`
- **触发条件**：先成功打开试剂 tab（有 1 条相容性提醒）→ 离开再回来时 /api/inventory 失败/超时 → 列表显示读取失败，但 #invWarnings 还保留「相容性提醒 1 条」红卡。
- **影响**：用户看到过期相容性提醒与失败提示同屏，可能当作当前数据；该提醒涉及安全相容性，误导性高。
- **修法**：catch 里清空 #invWarnings（或标 stale/隐藏），给重试按钮；成功 renderInventory 后再渲染 warnings。
- **测试建议**：第一次 mock 成功（1 warning），第二次让 fetch 失败 → #invWarnings 应为空；重试成功后恢复。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

### UI3-19 [P2 · BUG] YOLO 纠错提交/批准的响应没有帧/报告序号保护，切帧后旧帧的「待确认」卡仍会显示（且卡片不标帧名）

- **位置**：`ui/index.html:3697-3725, 3745-3760, 3727-3742, 3800, 3571-3592`
- **证据原文**：
  - `3709-3718: const data = await api('/api/yolo/corrections', { … body: JSON.stringify({ … frame: state.bboxFrame, bbox: state.bbox … }) }); state.bboxCorrection = data.correction; renderBboxCorrection();  // 之后没校验 state.bboxFrame / bboxLoadToken 是否已变`
  - `3800: $('bboxFrame').addEventListener('change', () => { state.bboxFrame = $('bboxFrame').value; loadBboxImage(); });  // loadBboxImage 不清 #bboxResult/state.bboxCorrection`
  - `3731-3737: 卡片只显示 correction_id / 标签 / bbox / 提交人，没有 frame。`
- **触发条件**：在帧 A 提交纠错，POST 未返回时立刻切到帧 B（#bboxFrame select 未禁用）；响应到达后 #bboxResult 写出 A 的待确认卡，显示在 B 的画面下。或提交成功后切帧，同一张卡仍停留（批准按钮仍在）。同理 approve 的晚到响应。
- **影响**：用户以为该纠错对应现在看到的帧 B，点「确认并应用」批准的却是 A 的记录；卡片没有帧名无法分辨。误批准会写入 A 的硬覆盖。
- **修法**：给 correction 绑定 token（state.bboxLoadToken 或帧名/报告），响应只在 token 仍等于当前时写 state.bboxCorrection 并渲染；切帧时清空 #bboxResult 与 state.bboxCorrection（或把卡片钉在独立「提交记录」区并显示 frame/sample）；卡片中显示 record.frame。
- **测试建议**：CDP 延迟 POST /api/yolo/corrections 1s，点提交后立即切帧 → 响应不应把卡显示在 B 帧；切帧应清旧卡；批准时 POST 的 correction_id 属于 A 且卡片显示 frame A。
- **信心**：确认
- **r883**：new（旧审计未针对此段前端条目）

## 已核查未报（阴性结论）

1. innerHTML/XSS 逐处核对：3051-4575 内所有拼接 HTML 的动态值都过 esc()（或 textContent）；statusBadge 的 class 走白名单；事件卡 data-review-for/type/event_id 用 esc；quickReview 提示里的 reviewer 用 esc；RISK_LABELS/STATUS_LABELS 等来自静态常量。未发现可利用的内联 HTML 注入。
2. 唯一未转义的属性插值是 runTwin 的 `data.contact_sheet` / `data.gif`（4215, 4225）。但 /api/twin 的 report_key 来自 safe_sample_id（server.py:1556,1582-1583），其正则是 re.fullmatch(r"[\w.-]+")（server.py:1294-1301），无法含引号/尖括号，当前不可利用。建议补 esc() 作纵深防御，不计 finding。
3. prompt 模板 id 在 `[data-pt-card="${saved.id}"]` / `data-pt-id` 中直接拼选择器，但服务端 id 正则为 `^(?:user_)?[A-Za-z0-9][A-Za-z0-9._-]{0,79}$`（r883 已核），当前不可注入；同文件其它 querySelector 模板只用于静态预设 provider。
4. check 了 openEventReport/openEventBbox 的 openReport 后 selectTab 顺序：openReport(2141-2147) 是同步函数，先 resetFileSelection→设 state.report→renderReport，再 selectTab 触发 loadBboxSource 不会抢跑，非 bug。
5. check 了 review_loop.submit/resolve 的 data.event 都来自 event_store.get_event（含 reviews 数组），quickReview/submitEventReview 后的 renderEventDetail 不会把复核历史显示丢。
6. check 了 /api/events/review-queue 返回无 queue_count：前端 Number(data.queue_count) 为 NaN 会落到 data.count，逻辑成立；旧服务 fallback 也把 count 赋给 queue_count。
7. check 了 prompt_templates POST/copy 的返回都有顶层 id 与 template（server.py:1848-1854, 1888-1894），submitPromptEditor 的 saved.id 用法成立；ptSeq 只在 ptLoading 守卫后的 loadPromptTemplates 里递增，当前不会出现 seq 不匹配导致 ptLoading 卡 true。
8. check 了 bbox 坐标映射：CSS #bboxImage{width:100%;display:block}、.bbox-editor{position:relative}，getBoundingClientRect 后线性缩放正确（无 object-fit）；pointer capture 与 pointercancel 清理成立。
9. check 了 eventReason 的 /Agent/g 替换、formatBbox 的 Number().toFixed(1) 等只是显示层，未发现越界/崩溃。

## 跨组重叠（同轮 r896，非 r883；不计入本报告计数）

- **UI3-02 = UI2-04** [P1 · BUG] 每次切标签（甚至重复点当前「模型设置」）都无条件重拉并覆盖设置表单，未保存的 API Key / 手填 base_url / 模型被静默清掉。与 audit-ui-2 的 UI2-04 相同（设置表单无脏保护：切 tab / 迟到 GET 回填会清掉已输入的 Key 与模型；它已引用 2368-2379、2410-2411、3193）。本条补充确认：点当前已激活的 tab 也会触发；一次触发并发 5 个 load*；saveSettings 未递增 settingsLoadSeq，在途旧 GET 晚回可覆盖刚保存的值。
- **UI3-17 = UI2-01** [P2 · BUG] loadEvents 失败后不清旧 state.events / eventsLoaded / queueCount：值班总览仍按旧事件算告警数、eventPill 仍显示旧待复核数。与 audit-ui-2 的 UI2-01 第 3 点相同（loadEvents 失败后 state.eventsLoaded / state.events 保留旧值，告警数照旧显示）。本条补充：eventPill 的 queueCount 也保留旧数；修法与测试同 UI2-01。
- 另：ui2 的「已核查未报」写『api() 413 有明确 64MB 提示』，本报告 UI3-10 指出 humanErrorHtml 仍把它归成 `internal`（api() 413 抛的 Error 没带 status，4328 的 413 分支走不到），请以 UI3-10 为准合并。

## 覆盖范围、未覆盖与限制

- **已读行号范围（完整）**：`ui/index.html` 3051–4575 全段逐行读完（分 5 次：3051–3310, 3311–3650, 3651–4000, 4001–4330, 4331–4575）。
- **未覆盖**：ui/index.html 1–3050 与 4576–6098 的其余 JS/CSS/markup（由 ui-1 / ui-2 / ui-4 负责）；未审 app/server.py、src/* 的实现（只抽读接口契约）；未做浏览器/运行时复现、未跑 pytest；未评估准确率指标（用户 21:57 明确不追）。
- **旁读材料（仅对照）**：ui/index.html 912–971（startGuide）、1265–1339（bbox 表单）、1608–1647（state 与标签表）、1980–2314（api / clearReport / beginAnalysis / openReport / boot / renderEnv）、2320–2609（renderDutyOverview / loadSettings / renderSettings / saveSettings / AI 引导）、2828–2967（gateway / loadModelRef）、455–472（折叠 CSS）；app/server.py 1294–1301、1540–1599、1798–1903、3844–3999、3999–4109、4360–4399；src/events.py 384–400（get_event）；src/human_review_loop.py 514–672（submit / resolve 返回的 event）。
- **r883 对账说明**：无。对 AUDIT_CODE_r883.md / AUDIT_SECURITY_r883.md 用 quickReview/openEvent/submitEventReview/bbox/runAnalysis/setFile/loadEvents/renderStartGuide/applyAiPreset/runConnectionTestFromGuide/prompt 等关键词检索，均无针对本段前端逻辑的既有条目；主表 17 条均标 new（另 2 条与同轮 ui2 重复，另列，不计数）。r883 的 P0-1（analysis_errors 未显示）与 P2-14（event_error 未显示）仍属 UI 但不在本段/未复核。
- **限制**：severity 是静态代码影响评估，触发概率未用真实使用统计；本段不含可被未授权方利用的 innerHTML 注入（见阴性结论第 1–3 条）。

## 建议的修复优先级（供 lead 汇总）

1. UI3-01、UI3-03、UI3-04（P1）：都是状态被静默丢/错用，改动小、回归测试好写；UI3-02（= UI2-04，P2）同属设置输入被清，建议和 UI2-04 合并去重后一起修。
2. UI3-06/07（待确认 YOLO 纠错丢失入口）、UI3-08（双入口复核竞态）、UI3-05/19（晚到响应写错报告/帧）——同一类「异步与状态机」问题，建议一起加 token/互斥。
3. UI3-15/16（缺取消/超时、缺分页）是功能补全，UI3-10/11 是小修。

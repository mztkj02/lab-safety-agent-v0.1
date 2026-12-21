# 逐行代码审查 · code_audit_r896_ui1

- 审计人：`audit-ui-1`（独立代码审查员；**只读，未改应用代码、配置或数据，未 commit**）
- 时间：2026-12-21 22:13 +08:00
- 范围：`ui/index.html` 第 **1–1525** 行（head、全部 CSS、前半 markup / 表单）；实际顺序读到 1530 行，1526–1530 仅作 dialog 边界确认，不从中另报问题
- 快照：`ui/index.html` SHA256 = `67B1D5D27F3E6A63B8DB3F829C3599B0AF0DA1E0D8DC06F73B1E690A3C485ED2`（400312 bytes，6098 行）
- 不改代码、不联网、不读 `.env`/密钥、不跑会写数据的接口。浏览器验证用 `file://` 静态打开 + Headless Edge CDP，仅用于测量布局与 DOM 可访问名称，没有连后端。
- 配套机器可读文件：`code_audit_r896_ui1.json`

## 0. 总表

**共 17 条：P0 = 0，P1 = 2，P2 = 15。** 分类：DESIGN 9 / BUG 4 / SECURITY 2 / MISSING 2。

| ID | 级别 | 类别 | 标题 | 位置 | 信心 | 状态 |
|---|---|---|---|---|---|---|
| UI1-01 | P1 | DESIGN | 「高危实验」默认不勾选就静默豁免 PPE 缺失，且结果页从不回显被豁免项 | 1047–1052、1055 | 确认 | new |
| UI1-02 | P1 | MISSING | 「保留天数」没有任何运行时消费者，记录页也没有删除/清空入口 | 1441、1448、1509–1512 | 确认 | new |
| UI1-03 | P2 | SECURITY | 上传入口未在素材旁说明素材会发给哪个云端服务商 | 988–1020 | 确认 | **r883 仍存在**（AUDIT_SECURITY_r883 P2-7） |
| UI1-04 | P2 | DESIGN | 纠错表单允许「实际正常（误报）」+「高风险」等自相矛盾组合并原样入库 | 1320–1338 | 确认 | new |
| UI1-05 | P2 | BUG | 纠错说明无 `maxlength=500`，服务端会拒绝但前端不提示长度 | 1340–1342 | 确认 | new |
| UI1-06 | P2 | DESIGN | 纠错人没有可见输入框，填完说明后才被 `window.prompt()` 拦一道 | 1312–1346 | 确认 | new |
| UI1-07 | P2 | BUG | 默认「只看待复核队列」与状态筛选互斥；「处理待复核」按钮不清旧筛选 | 1214–1234 | 确认 | new |
| UI1-08 | P2 | BUG | 顶栏面包屑在 390px 折成两行、320px 一字一行并溢出 55px 顶栏 | 116–121、640、661–712 | 确认 | new（Headless Edge 实测） |
| UI1-09 | P2 | DESIGN | 11 个表单控件没有程序化可访问名称（label 未 for、也未包裹） | 1158–1202、1314–1343 | 确认 | new（DOM 实测） |
| UI1-10 | P2 | DESIGN | 页脚/分组标题/placeholder 小字对比度 3.89 / 3.57 / 3.13，低于 4.5 | 100、220、228 | 确认 | new（实算） |
| UI1-11 | P2 | DESIGN | `role=tablist` 下直接放非 tab 的分组标题与 `.nav-bottom` 包裹层 | 875–891 | 确认 | new |
| UI1-12 | P2 | BUG | 试剂登记与纠错反馈的结果区没有 `aria-live`，读屏用户听不到成功/失败 | 1204、1345 | 确认 | new |
| UI1-13 | P2 | SECURITY | 监控流 URL 用 text 输入框且 placeholder 明示 `user:pass@`，明文密码停留在页面 | 1124、1128 | 确认 | new |
| UI1-14 | P2 | DESIGN | 首屏「当前 .env 模型 GLM-4V-Flash bbox 0.0000」等准确率是写死的，不会随配置更新 | 960–962 | 确认 | new |
| UI1-15 | P2 | DESIGN | 同一设置页对「统筹调度 AI」一次说可用、一次说没有消费端 | 1404、1434 | 确认 | new |
| UI1-16 | P2 | DESIGN | 「模型评测」默认基准仍是已宣告作废的旧 GT 439，与 852 框准确率表不可比 | 1359、1376 | 确认 | **r883 仍存在**（另有 AUDIT_CONSISTENCY_r883 C06） |
| UI1-17 | P2 | MISSING | 没有跳转到主内容的 skip link，键盘用户每次要穿过 12 个导航 tab | 865–911 | 确认 | new |

**最重 3 条**

1. **UI1-01**：默认设置下 PPE 缺失 finding 被从 `findings` 直接删除（不是降级标灰），UI 全文查不到 `ppe_exempt` 的回显，结果页会像从未检出 PPE 缺失一样。
2. **UI1-02**：设置页承诺「保留天数 … 下一轮分析/评测生效」，但全仓库只有手工脚本 `cleanup_by_prefs_r885.py --apply` 会消费它；没有自动清理，也没有删除单条记录/清空的 UI。上传的实验室原图会一直在本机。
3. **UI1-03**：素材上传入口本身没有外发目标提示；只有帮助弹窗里一句泛化的「使用云端模型时，素材会发送至配置的服务商」，用户上传原图前看不到会被发到哪个 host。

> 按 lead 21:57 的改向，本报告没有评估任何准确率分数；UI1-14 / UI1-16 说的是**文案硬编码与评测口径的代码问题**，不是分数高低。

---

## 1. 详情

### UI1-01 · P1 · DESIGN · 「高危实验」默认不勾选就静默豁免 PPE 缺失，且结果页从不回显被豁免项

- **位置**：`ui/index.html:1047-1052`、`1055`；配套 `ui/index.html:4515`、`app/server.py:3686-3691`、`src/ppe_exemption_policy.py:94-102`
- **证据原文**：
  - `1049` `<input type="checkbox" id="highRiskExperiment" aria-describedby="highRiskHint" />`（无 `checked`）
  - `1052` `默认关闭：<b>PPE缺失豁免、不计风险</b>（不算大问题）。只有你勾选“此时为高危实验”才要求PPE全套（手套+护目镜+实验服），未全套才计ppe_missing；是否高危由你填写，系统不会仅凭图像自动判高危。`
  - `4515` `fd.append('high_risk_experiment', $('highRiskExperiment').checked ? 'true' : 'false');`
  - `server.py:3686-3691` `ppe_result = apply_ppe_exemption_to_findings(payload.get("findings") or [], experiment_risk_level) … payload["ppe_exempted_findings"] = ppe_result["exempted_findings"]`
  - `ppe_exemption_policy.py:94-102` … `exempted.append(f); continue`（从 `findings` 里移走，**不是**只降级）
  - 全文 grep：`ui/index.html` 中 `ppe_exempt` 零命中（仅有 1052 的说明与 1978 的 `persistent_ppe_missing` 标签）
- **触发条件**：打开页面直接运行一张「未戴护目镜/手套/实验服」的图片或视频，不额外勾选「此时为高危实验」（默认）。或者用户不知道这只是二值开关。
- **影响**：模型检出的 PPE 缺失 finding 被从主结果/摘要/事件库中整体移除；结果页不显示「已按设置豁免 N 条」「去勾选查看」，用户只看到更少风险甚至「未发现风险」。`高危实验` 是安全结论的前提条件，却默认选「否」并把影响写成「不算大问题」，容易把低/中/未知风险现场一概当无风险。复选框也不记忆，每次刷新都回到豁免。
- **修法**：① 不要提供默认静默豁免：首次分析前要求显式选择「高危/非高危（或低/中/未知）」；至少默认不豁免，或未选择时结果只提示「需先选择实验风险等级」。② 只要 `ppe_exempted_count > 0`，在结果摘要与报告里展示醒目 warning「已豁免 N 条 PPE 缺失（当前为默认未知风险），勾选高危后可查看」并可跳转。③ 豁免项保留可展开明细，不进主计数但计数可见。④ 同步修改「不算大问题」文案。⑤ 复选框状态跟随样本/报告或至少本次会话内保留。
- **测试建议**：mock `/api/analyze` 返回 1 条 `ppe_missing`。默认勾选 false 时：模拟 server 豁免后断言结果页出现「已豁免 1 条」；勾选 true 时 finding 正常显示且无豁免 banner；刷新页面后用户显式选过高危仍显示。另测 `apply_ppe_exemption_to_findings` 移出的条目在 UI 可展开查看。
- **信心**：确认（静态：markup 无 checked、JS 发 false、server 移除、UI 无回显字段、grep 无 `ppe_exempt`）。

### UI1-02 · P1 · MISSING · 「保留天数」没有任何运行时消费者，记录页也没有删除/清空入口

- **位置**：`ui/index.html:1441`、`1448`、`1509-1512`；`ui/index.html:5351-5360`；`scripts/cleanup_by_prefs_r885.py:8-14`
- **证据原文**：
  - `1441` `保存后写入本机 <code>configs/ux_preferences.json</code>；下一轮分析 / 评测生效（正在跑的 run 不追溯）。花费为 est. 估算，不是账单。`
  - `1448` `<label for="prefRetention">保留天数（1–365）</label><input id="prefRetention" type="number" min="1" max="365" />`
  - `1510` `来自本地 <code>reports/sessions</code> 的历史分析（按时间倒序）。点「打开」回到结果页查看；「下载 PDF」用本机 Edge 生成一页纸报告…`
  - `5358-5359` 每条记录只有 `打开`、`下载 PDF` 两个按钮；`recordsList` 无删除/清空按钮（JS `onRecordsClick` 只处理 `data-rec-open` / `data-rec-pdf`）。
  - `scripts/cleanup_by_prefs_r885.py:9-10` `… # 预览（dry-run，不删任何东西）` / `… --apply # 真的删（按 prefs 的 retention_days）`；`14` `默认行为永远是「只看不删」`。
  - `app/server.py` 全文 grep `retention|cleanup` 均为 0 命中；全仓库 `cleanup_by_prefs` 除自身/测试外无调用点。
- **触发条件**：用户在「偏好设置」里把保留天数设成 1（默认值也是 1），以为分析记录/上传原图会在 1 天后自动消失；或想删掉一条敏感记录。
- **影响**：承诺的保留/删除没有生效——`reports/sessions`、`uploads`、过程帧仍留在本机（只有手动执行 `.venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py --apply` 才删）；用户无法在界面删除单条或全部记录。隐私预期落空、磁盘增长；REST 也没有删报告的端点（`app/server.py` 无 report delete 路由）。
- **修法**：① 启动时 + 每天一次按 `retention_days` 执行 `cleanup_by_prefs_r885`（或等价白名单清理），并在设置页显示「上次清理时间/下次预计清理」；② 在「分析记录」增加「删除此记录」「清空历史」（二次确认、同时删 reports/uploads/事件索引并写审计）；③ 若短期不做自动清理，UI 文案必须改成「仅清理脚本参数，需手动运行 — 默认 dry-run」，不得写「下一轮生效」。
- **测试建议**：把 prefs `retention_days=1`、造一条 mtime>1 天的 session＋upload；重启 app 或触发清理任务后断言文件被删、当天记录保留。HTTP 层：DELETE 单条后列表/最新报告/媒体均 404；清空后 `recordsList` 为空；清理只删白名单内文件。
- **信心**：确认（静态 + 全仓 grep；没有发现任何调度器/后台线程调用该脚本）。

### UI1-03 · P2 · SECURITY · 上传入口未在素材旁说明素材会发给哪个云端服务商（r883 仍存在）

- **位置**：`ui/index.html:988-1020`（上传 dropzone 与 64 MB 文案）；旁证 `1552`（帮助 dialog）
- **证据原文**：
  - `1018-1020` 只有 `拖拽图片或视频到此处` / `支持 JPG、PNG、MP4 等格式，须小于 64 MB` / `选择文件`；无「素材会发送至…」、无服务商名/base_url。
  - `1552`（要打开「使用帮助」才看得见）`使用云端模型时，素材会发送至配置的服务商。`——仅泛化一句，没有当前模型或 host。
  - 旧审计 `AUDIT_SECURITY_r883.md:70`：`上传入口仍无目标 host /「原图离开本机」提示；src/llm.py 仍把整图原字节 base64 外发`。
- **触发条件**：用户上传真实实验室照片，以为只是本机工具（页面本地地址 127.0.0.1、其他文案强调「只存本机」）。
- **影响**：图片原字节会发给已配置的第三方 VLM（含实验室人员、设备、内部标识等）；上传前没有明确告知接收方，属于外发透明度/知情同意缺口。
- **修法**：在 `#dropzone` 下紧贴上传主按钮显示一行来自 `/api/status` 的动态文案，例：「本次将发送给：智谱 open.bigmodel.cn · glm-4v-flash；不上传原图请使用本地 YOLO/示例」。模型/base_url 变更实时更新；首次上传给一次可勾选的确认；帮助弹窗里的说明继续保留。
- **测试建议**：mock `/api/status` 为 zhipu / open.bigmodel.cn，断言 dropzone 可见文本含 host；切到 mock（无 key）时文案变为「仅本机演示」；在 390px 下不折断按钮布局。
- **信心**：确认（静态；r883 仍存在）。

### UI1-04 · P2 · DESIGN · 纠错表单允许「实际正常（误报）」+「高风险」等自相矛盾组合并原样入库

- **位置**：`ui/index.html:1320-1338`；`ui/index.html:5821-5823`；`app/server.py:4139-4228`（无组合校验）；`src/self_evolution.py:166-185`（原样存）
- **证据原文**：
  - `1321-1328` `<select id="fbCorrect">` 第一项 `<option value="normal">实际正常（误报）</option>`，后面还有 `ppe_missing` 等风险类型。
  - `1332-1337` 独立的 `<select id="fbSeverity">`：`低风险 / 中风险 / 高风险 / 不确定`，两者互不联动。
  - `5821-5823` 提交直接带 `correct_risk_type: $('fbCorrect').value, correct_severity: $('fbSeverity').value`；server 只检查 `note`，`record_feedback` 直接写入 `"correct_risk_type": correct_risk_type, "correct_severity": correct_severity` 并作为自进化案例/策略草案依据。
- **触发条件**：选「实际正常（误报）」但「正确等级」留默认或被改成「高风险」（也可以给正常填「不确定」）；点「提交纠错并生成策略草案」——两次都成功。
- **影响**：把语义矛盾的反馈写入 `memory/cases.json` 与策略草案，污染自进化案例（「正常」本来就无风险级别，却带高风险）；后续 prompt 提案/统计可能按错误等级学习。
- **修法**：`fbCorrect === 'normal'` 时把 `fbSeverity` 禁用并固定显示「无风险 / low」，提交 `null` 或 `low`；服务端也加白名单校验（`normal` 只允许 low/空，risk 类型必需 severity ∈ low/medium/high/uncertain），非法组合 400；更彻底是每次反馈只提交 `correct_risk_type` + `correct_severity` 的合法组合枚举。
- **测试建议**：DOM：选 normal 后 severity 被禁用；切回 ppe_missing 恢复可选。server：POST /api/feedback `{correct_risk_type:'normal', correct_severity:'high'}` → 400；`ppe_missing+high` → 200 且 case 字段一致；确认不会生成矛盾草案。
- **信心**：确认（静态；前后端都无校验）。

### UI1-05 · P2 · BUG · 纠错说明无 `maxlength=500`，服务端会拒绝但前端不提示长度

- **位置**：`ui/index.html:1340-1342`；旁证 `1261`（同页 eventNote 有 `maxlength="500"`）；`app/server.py:4156-4157`
- **证据原文**：
  - `1342` `<textarea id="fbNote" placeholder="请描述画面证据、系统判断与正确结论的差异。" required></textarea>`（无 maxlength）
  - `1261` `<textarea id="eventNote" maxlength="500" ...></textarea>`（同类表单有）
  - `server.py:4156-4157` `if len(note) > 500 or any(ord(ch) < 32 for ch in note): return …, "纠错说明过长或包含非法控制字符", 400`
- **触发条件**：把一大段复盘/证据贴进纠错说明（>500 字），点提交。
- **影响**：前端不拦、不显示字数，等到请求才报「纠错说明过长或包含非法控制字符」；长说明只能靠移回删字，表单上没有计数器也没有上限提示。用户以为已提交却失败。
- **修法**：给 `#fbNote` 加 `maxlength="500"` 并显示 `0/500` 计数（服务端同样校验）；提示就近放在 textarea 下方，不要混在一起说「含非法控制字符」。同时 `required` 在没有 form 的 div 里不触发浏览器验证，JS 已有 trim 校验可保留。
- **测试建议**：输入 501 字被截到 500 或出现红计数，提交不再报长度错；粘贴 500 字成功；含换行的文本（`\n` 是 0x0A <32）是否允许要确认——服务端 `ord(ch)<32` 会把正常换行也判非法，应在服务端改为拒绝其它控制字符而允许 `\n\t`，并在 UI 同口径提示。
- **信心**：确认（静态）。注：服务端 `any(ord(ch) < 32)` 也会把多行纠错里的换行判非法，请同步放宽（属 server 侧，建议一起修）。

### UI1-06 · P2 · DESIGN · 纠错人没有可见输入框，填完说明后才被 `window.prompt()` 拦一道

- **位置**：`ui/index.html:1312-1346`（整个 `#panel-feedback` 无 reviewer 字段）；`ui/index.html:5809-5812`
- **证据原文**：
  - `1314-1344` 只有 `要纠正的风险类型`、`正确的风险类型`、`正确等级`、`纠错说明`、提交按钮；没有「纠错人/复核人」输入。
  - `5811-5812` `const reviewer = (prompt('请填写纠错/复核人姓名（会写进自进化依据）：', '') || '').trim(); if (!reviewer) { $('fbResult').textContent = '未填写纠错人，已取消。'; return; }`
- **触发条件**：填完表单点「提交纠错并生成策略草案」→ 浏览器弹 prompt；用户输入姓名后再提交。若浏览器禁止 prompt（部分 iframe/sandbox、企业策略）或用户误点取消，前一步填的说明无法提交，只剩「未填写纠错人，已取消」。
- **影响**：必填项不预先出现在表单，属于隐藏步骤；`prompt()` 阻塞渲染、可被拦截；每次都要重输姓名，体验差且容易停在「取消」。
- **修法**：在 `#panel-feedback` 增加 `<label for="fbReviewer">纠错人（必填）</label><input id="fbReviewer" maxlength="50" required autocomplete="name">`（与事件复核一样），可把最近一次姓名仅存 sessionStorage；提交时读字段。删除 `prompt()` 调用。
- **测试建议**：点提交不出现浏览器 prompt；未填 reviewer 时聚焦到该字段并报错，表单内容保留；填后提交请求体带 reviewer；在 iframe 中也能正常提交。
- **信心**：确认（静态；`prompt` 在该行）。

### UI1-07 · P2 · BUG · 默认「只看待复核队列」与状态筛选互斥；「处理待复核」按钮不清旧筛选

- **位置**：`ui/index.html:1214-1234`、`ui/index.html:3261-3266`、`3337`、`3790-3793`
- **证据原文**：
  - `1234` `<label class="switch" …><input type="checkbox" id="eventQueueOnly" checked /> 只看待复核队列</label>`；`1214-1224` `eventStatus` 默认 `<option value="">全部状态</option>` 及「已确认/已驳回/…」。
  - `3261-3266` `if ($('eventStatus').value) params.set('status', …); … if (queueOnly && !queueEndpoint) params.set('review_queue', 'true');`
  - `src/events.py:375-376` `if review_queue: clauses.append("reviewer = '' AND status NOT IN ('rejected', 'resolved')")`——两个条件在 SQL 里是 AND，不是「状态优先」。
  - `3337` `… $('eventQueueOnly').checked ? '待复核已清空。可以切换“全部状态”查看历史记录。' : …`
  - `3790-3793` `$('dutyReviewBtn').onclick … { $('eventQueueOnly').checked = true; selectTab($('tab-events')); }`（不改 `eventStatus`、`eventSearch`）。
- **触发条件**：① 事件复核页保持默认勾选「只看待复核队列」，把状态选成「已确认」→ 请求同时带 `status=confirmed&review_queue=true`，`list_events` 再 AND 上 `reviewer='' AND status NOT IN ('rejected','resolved')`：所有**已有 reviewer 的**已确认历史（实际复核产生的都已带 reviewer）被排除，只剩从未复核过的 confirmed（常规没有），列表为空；空文案却叫用户「切换全部状态」，切了还是空。② 此前在事件页做过状态/样本 ID 筛选，再点「值班总览 → 处理待复核」→ 旧筛选保留，队列被筛空。
- **影响**：复核人以为「已确认」记录不存在或待复核队列为空；主流程「处理待复核」入口不可靠。历史是否出现取决于 reviewer 是否为空，但「全部状态」下选已确认依然看不到已复核历史，是确定可复现的。
- **修法**：把两个筛选做成互斥/显式：选择非 `pending` 状态时自动取消 `eventQueueOnly`（或队列模式下禁用一个「状态」下拉并说明只看 pending）；空文案按实际条件给出「取消只看待复核 / 清除状态筛选」按钮。`dutyReviewBtn` 点击时先重置 `eventStatus=''`、`eventSearch=''`、`eventQueueOnly=true` 再切 tab，并可滚动到列表。
- **测试建议**：默认勾选队列 + 选已确认 → 应能看到带 reviewer 的已确认历史（不因队列条件被排除）；切到「全部状态」显示所有；设置搜索后点「处理待复核」→ 请求参数只有 `review_queue=true` 且结果非空；空状态文案与可操作项对应。另加一条 `list_events(status='confirmed', review_queue=True)` 的 SQL 语义回归，防再次把互斥筛选叠加。
- **信心**：确认（静态请求参数路径 + 事件端点语义）。

### UI1-08 · P2 · BUG · 顶栏面包屑在 390px 折成两行、320px 一字一行并溢出 55px 顶栏

- **位置**：`ui/index.html:116-121`（`.topbar`/`.page-name` 无 white-space 约束）、`640`（≤1000px `--header:55px`）、`661-712`（≤760/≤640 只隐藏 `.crumb`）
- **证据原文**：
  - `116` `.topbar{…font-size:13px;color:var(--muted)}`；`121` `.page-name{color:#344457;font-weight:500}`（无 `white-space:nowrap`、无 overflow 处理）
  - `640` `:root{--nav:228px;--header:55px;--pad:18px}`
  - `706` `.topbar .crumb,.crumb-chevron,#help span{display:none}`（保留了 page-name，并把它和 3 个右侧按钮放同一行）
- **实测（Headless Edge CDP，`file://` 静态打开，390/320×844 mobile emulation）**：
  - 390px：`#crumbName` 宽 33px、高 42px（「场景分 / 析」两行），`.topbar` 高 55px。
  - 320px：`#crumbName` 宽 13px、高 83px（「场/景/分/析」一字一行），超出 55px 顶栏并压到下方内容；`#modePill` 被压到 105px，文字溢出。
  - 截图：`D:\XHHinfo\tmp\audit_ui1_m390_cdp.png`、`D:\XHHinfo\tmp\audit_ui1_m320_cdp.png`。
- **触发条件**：手机宽度（≤390px）打开任意页；翻页后 `page-name` 仍为当前标题更易复现（「场景分析」「模型评测」等）。
- **影响**：顶栏文字换行/被截断、覆盖主标题；模式药丸和花费药丸被挤压。320px 是常见小屏宽度，纯视觉 bug 但直接影响导航可读性。
- **修法**：给 `.page-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}`；≤640px 下把 `costPill`/`modePill` 缩为图标或换到下一行，或将 `page-name` 与面包屑隐藏（h1 已有当前页名）。允许 `.topbar` 在小屏 `height:auto;min-height:55px` 或指定 flex-wrap。
- **测试建议**：320/360/390 宽度分别截图；断言 `#crumbName` `getBoundingClientRect().height <= 顶栏可用高度`、无元素越出视口/无重叠；切完 12 个 tab 页面名仍单行或按设计隐藏。
- **信心**：确认（Headless Edge mobile emulation 实测尺寸；非真实手机，但 CSS 视口等同）。

### UI1-09 · P2 · DESIGN · 11 个表单控件没有程序化可访问名称（label 未 for、也未包裹）

- **位置**：`ui/index.html:1158-1202`（试剂登记 7 个）、`1314-1343`（纠错反馈 4 个）
- **证据原文**：
  - `1158` `<label style="…">名称（必填）</label>` 后面 `1159` `<input id="invName" …>`——label 无 `for`，也未包住 input。
  - 同样：`1162→1163 invHazard`、`1176→1177 invState`、`1187→1188 invStorage`、`1191→1192 invAliases`、`1195→1196 invBy`、`1200→1201 invNote`。
  - `1315→1316 fbOriginal`、`1320→1321 fbCorrect`、`1331→1332 fbSeverity`、`1341→1342 fbNote` 同型。
  - **DOM 实测**（Headless Edge）：`input:not([type=hidden]),select,textarea` 里 `labels.length===0` 且无 `aria-label/aria-labelledby` 的恰是上述 11 个 id。
- **触发条件**：屏幕阅读器用户、语音控制（"点击 名称"）、浏览器自动填充；或点击标签文字期望聚焦输入框（点击 label 无反应）。
- **影响**：读屏只读「编辑框，空白」；无法区分 7 个试剂字段，纠错表单 4 个下拉/文本域同样没有名字。焦点顺序需要用户盲猜。
- **修法**：给每个 label 加对应 `for`，或把 input 放进 label 内；补齐 `name`/`autocomplete`（如 `invBy`→name，`invName`→off），必填项给 `required` 或 `aria-required`；错误用 `aria-describedby` 指向 `invMsg`/`fbResult`。
- **测试建议**：在 DOM 断言每个文本/下拉控件 `labels.length>0` 或 accessible name 非空（用 `page.accessibility.snapshot()` 或 `el.labels`）；点击 label 后 `document.activeElement === input`。
- **信心**：确认（DOM 实测 11 个）。

### UI1-10 · P2 · DESIGN · 页脚/分组标题/placeholder 小字对比度 3.89 / 3.57 / 3.13，低于 4.5

- **位置**：`ui/index.html:100`（`.group-title`）、`220`（`footer`）、`228`（`::placeholder`）
- **证据原文**：
  - `100` `.group-title{font-size:12px;color:#7a899b;…}`（白底）
  - `220` `footer{…color:#6b7e90;font-size:12px;…}`（`--bg:#f4f7f9`）
  - `228` `::placeholder{color:#8593a5}`（白底输入框）
- **实算 WCAG 对比度**（sRGB 相对亮度）：`#7a899b` on `#fff` = **3.57**；`#6b7e90` on `#f4f7f9` = **3.89**；`#8593a5` on `#fff` = **3.13**。三者均为小于 18.66px 的常规字重文本（需 ≥4.5:1），未达标。注：`#617286` 的 `--muted` 在白底/底色分别为 4.93 / 4.58，是及格的，不要误以为所有 muted 都坏。
- **触发条件**：视力低/对比敏感度下降、强光下用手机、低质量显示器。
- **影响**：导航分组（12px）、页脚免责声明（「未识别到风险不代表场景安全」）、表单 placeholder 在低对比下不易读；免责声明恰恰是最需要被读到的文本之一。
- **修法**：把 `.group-title` 调至如 `#5f7185`、`footer` 调至 `#55697a`、placeholder 调至 `#68788a`（均需用对比度工具验证 ≥4.5，且注意实际背景不是白色时重新算）；或把 footer 字号提高至 14px（大文本阈值 3:1 仍要按字重判断）。
- **测试建议**：加一个 CI 小脚本按上述三组选择器在桌面/移动两种媒体下取 `getComputedStyle` 的颜色并用公式校验；axe-core 的 color-contrast 检查加入页面冒烟。
- **信心**：确认（公式实算，规则静态）。

### UI1-11 · P2 · DESIGN · `role=tablist` 下直接放非 tab 的分组标题与 `.nav-bottom` 包裹层

- **位置**：`ui/index.html:875-891`
- **证据原文**：
  - `875` `<div class="tabs" role="tablist" aria-label="功能页面" aria-orientation="vertical">`
  - `876` `<div class="group-title">分析工作台</div>`（非 tab 的普通 div）；`882`、`885` 同。
  - `890` `<div class="nav-bottom"><button class="tab" … id="tab-settings" role="tab" …>模型设置</button></div>`——最后一个 tab 被包在 div 内，不是 tablist 的直接 owned element。
- **触发条件**：辅助技术按 ARIA tablist 的 owned elements 规则建立结构；分组标题被当成 tablist 子元素读出；`模型设置` tab 可能不被列进 tab 列表/计数。
- **影响**：读屏可能报「tablist 包含 11 项中的 × 项」，或因非 tab 子元素导致导航混乱；键盘处理脚本用 `querySelectorAll('.tab')` 单独计数（能 Arrow 到），于是视觉键盘与读屏语义不一致。
- **修法**：`role=tablist` 只包真正的 tab（把 `.group-title` 移到 tablist 外，或给它们 `role=presentation`）；`.nav-bottom` 去掉包裹或加 `role="presentation"`；或者放弃 tab 语义，改用 `<nav><button aria-current="page">`（12 个页签更像导航切换而非 tab 面板）。若保留 tab，确认每个 tab 有对应 `tabpanel`。
- **测试建议**：用 Accessibility Insights / axe 的 aria-required-children、aria-allowed-role 检查；读屏列出每个 tablist 的 owned tab 数量应等于 12；用屏幕阅读器验证「模型设置」可被读出。
- **信心**：确认（静态规范核对；未实跑读屏）。

### UI1-12 · P2 · BUG · 试剂登记与纠错反馈的结果区没有 `aria-live`，读屏用户听不到成功/失败

- **位置**：`ui/index.html:1204`（`<div id="invMsg"></div>`）、`1345`（`<div id="fbResult"></div>`）；对照 `1238` `#eventQuickMsg`、`1268` `#eventReviewMsg`、`1309` `#bboxResult` 均有 `aria-live="polite"`
- **证据原文**：
  - `1204` `<div id="invMsg"></div>`（JS `3143` 用 `textContent='先填名称'`、`3158` `textContent='已登记 …'`；`3162/3173` innerHTML 才带 `role=alert`，成功路径没有）。
  - `1345` `<div id="fbResult"></div>`（成功时 `5836` 起 innerHTML 的 `.risk` 卡片没有 `role/aria-live`；失败文字 `5809/5812` 也是 `textContent`）。
- **触发条件**：屏幕阅读器用户点「登记 / 更新」或「提交纠错并生成策略草案」。
- **影响**：虽然视觉上出现成功/错误文字，但焦点仍在按钮上，读屏不会播报；用户会反复点击。成功登记是 upsert，重复点通常无害；纠错重复提交可能重复生成草案。
- **修法**：给 `#invMsg`、`#fbResult` 加 `role="status" aria-live="polite"`（错误时已有 role=alert 可按现状保留）；或在 JS 里成功/失败都包 `role=status`/`role=alert` 并 `aria-atomic=true`。`dl-status` 同样处理。
- **测试建议**：用屏幕阅读器或 CDP Accessibility 树断言 `invMsg`/`fbResult` 的 live 属性；mock 成功后等 1s 确认播报队列（可用 aria-live 检查库）。
- **信心**：确认（静态；同页其它结果区有 live，这两个漏了）。

### UI1-13 · P2 · SECURITY · 监控流 URL 用 text 输入框且 placeholder 明示 `user:pass@`，明文密码停留在页面

- **位置**：`ui/index.html:1124`、`1128`；`ui/index.html:5250-5252`
- **证据原文**：
  - `1124` `…摄像头密码只用于本次连接，<b>不回显、不写日志、不保存</b>；页面与结果只显示打码后的地址。`
  - `1128` `<input id="streamUrl" type="text" autocomplete="off" placeholder="rtsp://user:pass@192.168.1.64:554/Streaming/Channels/101 或 http://…/live.m3u8" />`
  - `5250-5251` `const url = $('streamUrl').value.trim(); if (url) return { url };`（提交前后都不打码、不清空输入）
- **触发条件**：用户按 placeholder 示例把 `rtsp://user:pass@host/...` 直接粘进 `#streamUrl`（这是最快路径）；随后该明文密码一直留在 text 输入框里，可被肩窥、屏幕共享、浏览器扩展/自动填充记录读到，也被读屏作为文本朗读。若用户改用下面的 `streamPass` password 框，才不回显。
- **影响**：与同一面板「页面与结果只显示打码后的地址」「密码不回显」的承诺直接冲突；用户采用示例格式就会把密码明文暴露。`type=text` 还会被浏览器拼写/翻译扩展读取。
- **修法**：`input` 事件或提交前用 `new URL()` 解析：若带 username/password，把凭据填入 `streamUser`/`streamPass`（password 框），把 `streamUrl` 改写为无凭据的 `scheme://host/path`；无法解析就提示。URL 框 `type=text` 但显示脱敏后的 URL；或明确文档要求 use separate fields。同时在 `streamPayload` 里确保不回写明文。
- **测试建议**：粘贴带 `user:pass@` 的 URL 后断言 `#streamUrl.value` 不含密码、`#streamPass.value` 为密码且 type=password；提交后提示/Copy/结果全文不含明文；轮询结果 `masked_url` 仍打码；读屏读 URL 框不念凭据。
- **信心**：确认（静态；输入未在提交/失焦时清洗）。

### UI1-14 · P2 · DESIGN · 首屏「当前 .env 模型 GLM-4V-Flash bbox 0.0000」等准确率是写死的，不会随配置更新

- **位置**：`ui/index.html:960-962`；旁证 `app/server.py:216,263,611-614`（准确率/当前模型并非单一道）
- **证据原文**：
  - `962` `<p class="ai-guide-evidence">探索性 / 非验收：含 Kimi 融合 pilot15 容器 AP50 84.51%（TP 63/71，in-sample）；56 张 GT v2 852 框 0.3984（旧 GT 439 的 .4674 已作废）；统一 prompt 单模型 Kimi 0.4044、Qwen3.8-Omni 0.3049、DS latest 0.1628/.2360；当前 .env 模型 GLM-4V-Flash bbox 0.0000。接入后仍须人工复核。</p>`
  - 该段是静态文本：全文只有出现一次；`aiVisionStatus` 的文字由 JS 更新，`ai-guide-evidence` 无任何更新点。
  - `app/server.py` 已另有 `model_accuracy` 数据源与 `describe_backend()` 能给出当前模型（例如 216 行 `当前 .env 生效模型 · GLM-4V-Flash` 也是静态条目）。
- **触发条件**：用户把 `.env` 换成 Kimi/OpenAI/自定义模型，或者以后更新了权威准确率；首屏仍写「当前 .env 模型 GLM-4V-Flash bbox 0.0000」，且没有日期/快照标识。
- **影响**：误导用户以为正在使用 GLM-4V-Flash 且准确率为 0；同时把「探索性 in-sample 84.51%」与「.3984」混在 12px 小字里；没有显示上次更新时间，无法判断过期。对于安全工具，陈旧的「当前模型」和分数会直接影响是否信任结果。
- **修法**：把这句从静态 HTML 去掉，改成 JS 从 `/api/ai_overview` 或 `/api/model_accuracy` 读取当前模型/快照日期/各口径并渲染；保留「探索性/非验收」与「旧 GT 已作废」；若接口不可用显示「准确率快照不可用」而不是继续写死 GLM。至少加「数据截至 YYYY-MM-DD」并去掉「当前 .env」字样。
- **测试建议**：mock `/api/ai_overview` 返回 model=`kimi-k3.1`，断言页面不出现 `GLM-4V-Flash`、出现模型名与日期；接口 500 时显示未知/快照日期，不显示旧数字；grep 静态 HTML 不应再含「当前 .env 模型」。
- **信心**：确认（静态；JS 只改 `aiVisionStatus`）。

### UI1-15 · P2 · DESIGN · 同一设置页对「统筹调度 AI」一次说可用、一次说没有消费端

- **位置**：`ui/index.html:1404`、`1434`（同一 `#profilesBox` 内）
- **证据原文**：
  - `1404` `…「统筹调度AI」目前只保存用途，暂无消费端（反馈→prompt 提案未接）。「模型评测」可选当前模型或对应用途的档案。`
  - `1434` `<h4>统筹调度 AI（可选，可多选）</h4><p class="hint" …>用于反馈→prompt 提案、路由兜底等；不配也能跑，主调度仍是本地确定性代码。</p>`
- **触发条件**：用户读完说明后为「统筹调度 AI」专门配置/多选模型档案，期待它参与反馈→提案或路由兜底。
- **影响**：同屏两段互相矛盾；前者承认没有消费端，后者宣称有具体用途。用户会浪费配置时间和 token 预算，且会误以为该档案参与主链路。另 `1432` 说「识别模型…用于图片识别（bbox）」也容易让用户以为它影响主分析（1404 实际说用于模型评测 bbox56），同样会误导。
- **修法**：统一成一句真实状态：「统筹调度 AI（预留，当前无消费端；仅保存用途）」，并去掉「用于反馈→prompt 提案、路由兜底等」；识别模型改成「用于模型评测（bbox56）」，风险分析模型写明实际候选次序；如有计划就标注「计划中」。
- **测试建议**：前端快照断言 `profilesBox` 文本包含「无消费端」且不出现「路由兜底」；文档/帮助文案同一字符串来源，避免两处手写。
- **信心**：确认（同一区块直接矛盾）。

### UI1-16 · P2 · DESIGN · 「模型评测」默认基准仍是已宣告作废的旧 GT 439，与 852 框准确率表不可比（r883/AUDIT_CONSISTENCY C06 仍存在）

- **位置**：`ui/index.html:1359`、`1376`；旁证 `1354`、`962`；`app/server.py:5028-5032`
- **证据原文**：
  - `1359` `<select id="benchDataset"><option value="bbox56">容器识别基准 · 56张/439框（看 AP50）</option>…`
  - `1376` `bbox56：GT 为 AI 预标（旧 439 框）、非 gold；GT v2 852 框口径（.3984）见「识别准确率（参考）」…`
  - `962` `56 张 GT v2 852 框 0.3984（旧 GT 439 的 .4674 已作废）`
  - `server.py:5028-5032` `"id": "bbox56", "name": "容器识别基准 · 56张/439框" … "GT 为 AI 预标（旧 439 框）… GT v2 852 框口径见…"`——模型评测引擎仍用旧 439 GT。
  - 旧审计 `AUDIT_CONSISTENCY_r883.md:149-152`（C06 [P1]）：`新「模型评测」只认旧 GT 439，没有 GT v2 852`。
- **触发条件**：在「模型评测」保留默认 bbox56 点「开始评测」，会真实调用模型、消费 token，然后给出对比「旧 439 框」的 AP50。
- **影响**：与首屏/准确率表使用的 GT v2 852 框口径不可比，用户会把旧尺分数当成当前准确率；该选项名称本身没有「旧/已作废」标注，只在 1376 的长段落后才提「旧 439 框」。与同页面 962 的「已作废」直接冲突。这是已被一致性审计指出的老问题，本轮确认仍在。
- **修法**：优先给 `bbox56` 增补 GT v2 852 框并默认使用；如短期做不到，把 option 文案改成「容器识别基准（旧 GT 439，已作废，仅回归用，不可对比准确率）」，禁用或二次确认，并在结果中显式标 `gt_version=old439`；评测结果不要标「准确率」而标「旧基准 AP50（不可互比）」。
- **测试建议**：`/api/benchmark/datasets` 的 bbox56 带 `gt_version`；页面默认选中项文案含「旧 GT 439 / 已作废」，或默认搬到新 GT 后断言结果 AP50 对照 852；结果 JSON 带 GT 版本，UI 同屏引用首屏口径时数字一致。
- **信心**：确认（静态 + 服务端数据集说明 + 旧审计 C06）。

### UI1-17 · P2 · MISSING · 没有跳转到主内容的 skip link，键盘用户每次要穿过 12 个导航 tab

- **位置**：`ui/index.html:865-911`、`918`（`#panel-result` 有 tabindex=0）；全文无 skip link / `#main` 目标
- **证据原文**：
  - `865` `<aside id="sidebar" aria-label="功能导航">` 在 DOM 中位于 `.shell`/`<main>` 之前；`875-891` 含 12 个 `.tab`（场景分析、分析过程、监控流、分析报告、分析记录、事件复核、试剂登记、模型评测、框选纠错、纠错反馈、策略版本、模型设置），且 roving tabindex 让未激活 tab 为 -1——但初次进入时仍要先聚焦到当前 tab，再经过顶栏 `costPill`、`modePill`、`help` 等按钮才到 `#panel-result`（tabpanel 本身 tabindex=0）。
  - 全文没有 `<a class="skip…" href="#main">`/`#skip-link` 之类元素；`<main>` 也无 id。
- **触发条件**：只用键盘的用户打开页面，按 Tab 从地址栏进入文档，要经过导航/顶栏多个控件才能到达表单和结果；每次切页后重复。
- **影响**：违反 WCAG 2.4.1 Bypass Blocks 的基本预期；键盘/开关设备用户操作成本高，容易放弃。与上面 tablist 语义问题叠加后，读屏路径更不确定。
- **修法**：在 `<body>` 后加 `<a class="skip-link" href="#mainContent">跳到主要内容</a>` 并将其样式为获得焦点才可见；给 `<main id="mainContent" tabindex="-1">`。点击后把焦点移到 main 或当前 h1。
- **测试建议**：键盘 Tab 第一次聚焦应出现 skip link；按 Enter 后 `document.activeElement` 为 main（或 h1），下一次 Tab 直接到主内容内第一个控件；在移动端与桌面均测。
- **信心**：确认（静态 DOM 顺序）。

---

## 2. 旧审计对照（本轮确认仍在的）

| 旧编号 | 旧审计 | 本轮状态 | 本轮 ID |
|---|---|---|---|
| AUDIT_SECURITY_r883 P2-7（外发透明度） | 上传入口仍无目标 host /「原图离开本机」提示 | **仍存在**：dropzone 仍无任何外发/服务商信息；仅帮助弹窗 1552 泛化一句 | UI1-03 |
| AUDIT_CONSISTENCY_r883 C06（P1，非要求的两份老审计） | 模型评测只认旧 GT 439，没有 GT v2 852 | **仍存在**：`benchDataset` option + server bbox56 数据说明仍是 439 | UI1-16 |

未发现：本段 1–1525 的静态 HTML 新增内联事件/`<script>` 注入点；无 `style` 属性拼用户可控数据；无密钥/Key 值写死（仅 962 提到模型名，不是凭据）；全文件 369 个 id 无重复；43 个 `aria-labelledby/describedby/controls` 目标全部存在；253 个 `$('id')` 引用全部有对应 id（静态全文匹配）。

## 3. 已读行号范围 / 未覆盖

### 已按行号顺序通读（每段约 250–370 行）

| 段 | 行号 | 内容 |
|---|---|---|
| 1 | 1–260 | doctype/head/meta、CSS: root、nav、tabs、topbar、面板、结果摘要、表单、表格、风险卡 |
| 2 | 261–560 | CSS 续：bbox、魔态、对话框、ai guide、start guide、honesty、模型回收、代码/工具、acc、fusion、gateway、prompt 模板 |
| 3 | 561–860 | CSS 续 + 响应式媒体查询 + r892 style 尾、<head> 结束、SVG 图标 symbol 定义 |
| 4 | 861–1160 | 图标尾部、sidebar 12 个 tab、topbar、main 头、startGuide、honestyBar、mockBanner、aiVisionGuide、dutyCockpit、分析素材/上传/样例/场景/高危实验/运行按钮、结果区、分析过程、监控流、试剂登记开头 |
| 5 | 1161–1530 | 试剂登记余下字段、事件复核面板+表单、bbox 纠错面板+表单、纠错反馈面板、策略版本、模型评测面板、模型设置面板（profiles/preferences/旧 settings/env）、报告 panel、记录 panel、footer、高级设置 dialog 开头（1526–1530 仅作边界） |

### 为确认字段/行为而查阅、但不属于本题逐行范围（仅作证据引用）

- `ui/index.html` JS 抽样：2030–2229（showSamples/lockInput/setNav/clearReport/beginAnalysis/finishReport/restore/ bindWorkspace）、3130–3222（submitInventory/selectTab）、3255–3354（loadEvents/renderEvents）、3490–3559（submitEventReview/loadBboxSource）、3578–3667（bbox 数值校验）、3688–3742（submitBboxCorrection）、3740–3809（绑定）、4295–4364（applyUxMode/uxError）、4458–4572（runAnalysis）、5235–5309（监控流）、5322–5401（analysis records/thinking）、5795–5864（submitFeedback）。
- `app/server.py:3595-3758`（analyze 的 high_risk/observed_at/PPE 后处理）、`4139-4238`（feedback 接口）、`4360-4399`（inventory 接口）、`5028-5032`（bbox56 数据集元数据）。
- `src/ppe_exemption_policy.py:1-114`（PPE 豁免规则）；`src/self_evolution.py:138-232`（record_feedback 原样存）；`scripts/cleanup_by_prefs_r885.py:1-30`。
- 旧审计：`AUDIT_CODE_r883.md` 全文、`AUDIT_SECURITY_r883.md` 相关命中、`AUDIT_CONSISTENCY_r883.md` C06、以及本轮兄弟 ui2/ui3/ui4 报告的相关命中（用于去重；未引用其未复查结论）。
- Headless Edge CDP 验证：390×844、320×844、360×844 mobile emulation，`file://` 静态打开；没有启动 Flask，没有网络请求，没有写应用数据。

### 未覆盖 / 局限

- 未逐行审 `ui/index.html:1531–6098`（其余 agent 的 ui2/ui3/ui4 范围）；仅按上述抽样做字段/行为确认，不在本报告给这些范围另报结论。
- 未逐行审 `app/server.py` 与 `src/*` 全量；对 server 字段仅做接口级核对（用于确认 UI finding 的真实性）。
- 未在真实后端、真实手机、真实屏幕阅读器、真实 RTSP 摄像头或真实付费模型上运行；a11y 结论来自静态 DOM/ARIA 规范与 Headless Edge mobile emulation 的少量测量（无 axe 运行）。
- 未做 HTTP 动态复现：UI1-02 的「无 cleanup 消费者」靠全仓 grep 与源码调用链，未启动服务观察 1 天后清理是否发生（代码上无任何入口）；UI1-08 在 390/320 用 CDP 实测了尺寸，非物理设备。
- 按要求未评估任何准确率分数，也未验证 `model_benchmark` 的实际数字。
- 行号以 22:13 快照为准；若期间其他人再编辑 `ui/index.html`，请以 hash 核对。

## 4. 可接活清单

1. **UI1-01 + UI1-03**：给「PPE 豁免回显」「上传目标 host」补 DOM/接口回归（mock `/api/analyze` 的 `ppe_exempted_count`/`ppe_exempted_findings` 与 `/api/status` 的模型/base_url）。
2. **UI1-02**：设计并实现 `retention_days` 的自动清理入口 + 记录删除/清空（含白名单/二次确认/审计）；先给 `scripts/cleanup_by_prefs_r885.py` 加集成测试并在 app 启动时调用。
3. **UI1-07/UI1-04/UI1-05**：事件筛选互斥、反馈组合校验与 maxlength/计数器，均可纯 DOM + Flask 测试复现。
4. **UI1-08/UI1-09/UI1-10/UI1-11/UI1-12/UI1-17**：一批低成本可访问性修复（顶栏 nowrap、label for、对比度、tablist 结构、aria-live、skip link），可合一个 PR，用 axe/键盘冒烟验收。

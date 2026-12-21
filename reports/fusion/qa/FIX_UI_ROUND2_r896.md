# FIX_UI_ROUND2_r896 — UI1-01 / UI1-02 / UI4-18·UX-05 第二轮 UI P1

- 执行：`audit-ui-1`（本轮独占 `ui/index.html`）
- 时间：2026-12-22 00:20 +08:00（Asia/Shanghai）
- 最终 `ui/index.html`：422744 bytes，SHA256 `CA6A073FF6C08F0CDC97ED67F3E7902A8ABE3E2FB5FD8E3D26C9BFD0B54D1F0E`
- 改动：`ui/index.html`；新增 `tests/test_ui_p1_round2_r896.py`。未改 `app/server.py`、`src/*`、其他文件；未 commit、未重启、未删数据、未打印 key。
- 原始输出：`reports/fusion/qa/fix_ui_p1_round2_r896_pytest.txt`（32 文件，426 passed, 2 skipped, 66.75s，exit 0）
- 先红后绿：新测试改前 **7 failed in 0.45s** → 改后 **7 passed in 1.96s**。
- JS 语法：抽取最后 `<script>` 后 `node --check` exit 0。

## 1. UI1-01：不再默认静默豁免 PPE 缺失

### 改法
1. `#highRiskExperiment` 保持同一个 checkbox / 同一个请求字段（不改 server 协议），但 HTML 明确 **`checked`**：默认按高危管理，PPE 缺失会计入 findings。要豁免必须由用户**主动取消勾选**。
2. `#highRiskHint` 重写，删除「不算大问题」「默认关闭」：
   `默认按高危管理：才要求PPE全套（手套+护目镜+实验服），未全套会计入 ppe_missing。只有你主动取消勾选，才会触发 PPE缺失豁免（把 PPE 缺失从结果 findings 中移出）；被豁免的条数会在结果摘要与报告里显眼提示并保留明细，不再静默。…`
   （保留旧测试依赖的 `PPE缺失豁免`、`才要求PPE全套` 文案和旧的 `fd.append('high_risk_experiment', $('highRiskExperiment').checked ? 'true' : 'false')` 写法，避免改请求字段。）
3. 新增 `ppeExemptInfo(data)` / `ppeExemptionHtml(data)` / `ppeExemptionMarkdown(data)`：
   - 结果区 `#resultSummary` 下新增 `<div id="ppeExemptionNotice">`；`renderResultSummary(data)` 在 `summary.ppe_exempted_count > 0`（或 rows 非空）时显示：
     **`已豁免 N 条 PPE 缺失（当前未标记高危）`** 的 `banner warn`，说明“未计入 findings、发现风险数和复核队列。若本次其实是高危实验，请勾选后重跑”；
     下方带 `<details>`「查看被豁免的 N 条 PPE 缺失明细」，逐条列出 severity/status/evidence/location/recommendation，全部 `esc()`。
   - `clearReport()` 与 `renderVideoResult()` 会清掉/隐藏旧的豁免提示。
   - `buildMarkdown(data)` 只有 count>0 时才在报告头插入 Warning 引用块 + `## PPE 豁免明细` Markdown 表（证据/位置/建议，竖线/换行转义）。`reportText` 由此立即显示。
   - 服务端生成的 md 下载：`download('md')` 不再直接 `res.blob()`，读 text 后若没有「已豁免 N 条 PPE 缺失」就**在前面注入** `ppeExemptionMarkdown(state.report)`，再以 `text/markdown` 下载。旧报告只有 count 无 rows 时，显示“明细未随报告保存（旧报告只留了计数）”。
   - 离线 demo 没有这些字段 → 不显示；不会误报。
4. `#mRisk` 等仍用 server 的 post-exemption `summary.total`；「发现风险」数字仍是 0（服务端已把 PPE 移出）。这正是要配上前置 warning 的原因：数字保持既有口径，旁边显眼说明被豁免 N 条，不偷改计数。

### 测试（`test_ui_p1_round2_r896.py` 3 条）
- 静态：checkbox 默认 `checked`；无「不算大问题」；hint 已改；`ppeExemptionHtml` 在 `renderResultSummary`、`ppeExemptionMarkdown` 在 `buildMarkdown`；请求字段未变。
- Node：2 条 rows → 精确出现「已豁免 2 条 PPE 缺失（当前未标记高危）」+ `<details>` + 明细；evidence 注入 `<img src=x onerror=...>` 被转义不出现在 HTML；count=0 → 空串；旧报告只有 count → 仍有 warning + “明细未随报告保存”。
- Node：markdown 包含 warning 标题、PPE 豁免明细章节、evidence、建议；count=0 → 空串。

## 2. UI1-02：保留天数如实说明 + 可用（复制命令）手动清理入口

**没有改 app/server.py，也没有假造“网页删除”API。** 按 lead 兜底选项做“如实文案 + 手动入口”：

1. 偏好设置：
   - 顶部 hint 改为：`保存后写入本机 configs/ux_preferences.json；除「保留天数」外，下一轮分析 / 评测生效（正在跑的 run 不追溯）。…`
   - `prefRetention` 字段下新增 hint：`仅作为清理脚本的参数；系统不会自动删除，需在项目根目录手动运行清理脚本（默认只演练）。`
   - 新增 `<details id="cleanupBox">…清理旧分析记录 / 上传原图（手动，默认只演练）…</details>`：
     - 明文写出 3 步：保存保留天数 → 运行预览（dry-run 只列清单）→ 确认后再执行；
     - 展示两个命令块：`#cleanupPreviewCmd` 与 `#cleanupApplyCmd`（`.venv/Scripts/python.exe scripts/cleanup_by_prefs_r885.py` / `... --apply`）；
     - 两个按钮 `#copyCleanupPreview`、`#copyCleanupApply`；点击只复制命令到剪贴板，不执行删除；
     - 明确 `这不是在本页执行删除：脚本先按白名单检查，再按 --apply 真删；不运行就什么都不会删。`
     - 成功/失败消息在 `#cleanupCopyMsg`（aria-live）；剪贴板不可用则显示可手动复制的完整命令。
2. 分析记录页：
   - 顶部 hint 加粗：`保留天数不会自动执行：请在项目根目录手动运行 scripts/cleanup_by_prefs_r885.py（默认只演练，--apply 才真删）。`
   - 新增 `#recordsCleanupCopy`（复制预览命令）+ `#recordsCleanupMsg`（aria-live）。
3. 新增 `cleanupCommand(dryRun)`、`copyCleanupCommand(dryRun, msgId)`，在 `bindR892()` 绑定三个按钮。
4. CSS `pre.cleanup-cmd` 控制命令块不撑破布局。

**残余**：仍是“复制后到项目根目录终端手动运行”，不是网页一键/自动定时清理；要实现真正的自动 retention/记录删除必须加 server API/调度（本轮明确不碰 server，已留给 lead 决策）。脚本默认 dry-run、`--apply` 真删，安全提示保留。UI 不会自动替你调用 `--apply`。

## 3. UI4-18 / UX-05：mock/未启用不再显示“模型调用失败”，思考块与时间线同源

1. 新增 `traceLlmStatusText(t)`：读 agents.py 新增字段
   - `skipped_not_enabled` → `演示：未调用真实模型，按规则默认等级。`
   - `failed_exception` → `模型调用失败（真实调用异常）。`
   - `invalid_json` → `模型返回无法解析（已尝试调用）。`
   - `ok` → `已调用成功。`；`llm_attempted` true/false 兜底。
2. 新增 `traceUiConflicts(t, data)`：
   - 当 `t.llm_status === 'skipped_not_enabled'` 或 `t.llm_attempted === false`：把旧 conflict 里的「模型调用失败」归一成「演示：未调用真实模型，按规则默认等级。」（处置建议通道 → 「演示：未调用真实模型，保留确定性规则建议。」）。
   - **旧报告**没有新字段且 `data.mode === 'mock'` 时也做同样归一（不用再被旧文案误导）。
   - 真实失败（`llm_attempted: true` / `llm_status: failed_exception` / api 模式且无跳过证据）→ 原样保留“模型调用失败”；`invalid_json` 保留其真实描述，不当作 mock。
3. 时间线（`renderReport` 的 `$('traces')`）
   - 每条 trace 的 agent 名前显示 `traceLlmStatusText(t)` badge；`conflicts` 改用 `traceUiConflicts(t, data)` 渲染。
4. 思考块（`renderThinking`）
   - 新增 `1b. 各 Agent 的模型调用状态（与「分析过程 → 时间线」同源）` 表：Agent / 模型调用状态 / 真实调用(是/否/未记录) / 来源 `llm_status_source`。
   - 第 4 节在原 `analysis_errors` 之外，列出 `traceConflicts`（带 Agent 名）；并修改旧空态文案为「本次没有 analysis_errors（模型调度层未记录错误；若有 Agent 降级/失败，以上方时间线与冲突为准）」——不再一边说“没有错误”一边下方出现“模型调用失败”。
   - `traceUiConflicts` 与时间线共用同一函数，两个区块口径一致。
5. mock 口径：
   - `renderResultSummary` 的「技术详情 → 模型调用」在 `data.mode === 'mock'` 显示 `模拟调用 N 次（未真实调用）`；
   - `buildMarkdown` 头部在 mock 时写 `- 模拟调用 N 次（未真实调用）｜工具调用：…`。真实分析仍显示原「模型调用：N 次」。
6. 未改 server/report_pdf/agents.py；`analysis_failed` 等真实失败文案不动（仅验证过并不在 mock 分支改）。`renderReport` 其它 `analysis_errors` 路径保持原样。

### 测试（`test_ui_p1_round2_r896.py` 2 条）
- Node：新字段 skipped → demo；旧报告 mock 无字段 → demo；真实 failed_exception + attempted true → 保留“模型调用失败”；规则建议通道替换正确；`traceLlmStatusText` ok/failed/skip；api 模式无字段不擅自重写。
- 静态：`renderReport` 与 `renderThinking` 都含 `traceUiConflicts(t, data)` 和 `traceLlmStatusText(t)`；旧 unconditional “本次没有 analysis_errors（未记录到模型调用失败…” 已移除；mock 调用有“模拟调用/未真实调用”标识。

## 4. 回归与边界

- 新 `tests/test_ui_p1_round2_r896.py`：**7 failed → 7 passed**。
- 相关关键集合（新测试 + test_ux_p1_r896 + test_ui_logic_fixes_r896 + test_gui_high_risk_ppe_r773 + test_gui_ai_transparency_r810 + test_ui_wave2_r892 + test_ux05_agents_llm_status + test_ux_frontdoor_r877 + test_gui_a11y）：**79 passed in 20.09s**。
- 所有引用 `ui/index.html` 的测试文件 + `test_ux05_agents_llm_status.py`：**32 files, 426 passed, 2 skipped in 66.75s**（exit 0；`--basetemp=D:\XHHinfo\tmp\pytest_ux_round2`；原始输出见 `fix_ui_p1_round2_r896_pytest.txt`）。
- `node --check`（抽最后 script）：exit 0。未跑全仓（其它线并发改 src/tests）。

### 已知残留 / 需要 lead 决策
1. **未做自动 retention/删除 API**：本轮遵守“不先改 server”，只做了“如实文案 + 复制手动清理命令”。若要一键/自动清理或记录删除，需 lead 派 server 侧接口/调度，再由 UI 接。
2. **高危默认改为 checked**：默认按高危管理（不再默认豁免）；非高危现场必须由用户主动取消勾选才会豁免。服务端字段只有 bool，不能表达“unknown/未选择”；如要做必选三态要 server 协议一起改。
3. **PDF / 服务端旧报告**：本轮把豁免横幅放进结果摘要、`#reportText` 的 buildMarkdown、以及 UI 的 Markdown 下载前置注入；服务端 PDF 生成器/其它外链报告未改，PDF 仍没有这条 warning（若其渲染源仅 findings/summary 就看不到）。服务端 MD 若以后自带该 warning，UI 下载正则 `/已豁免\s*\d+\s*条 PPE 缺失/` 会避免重复注入。
4. 结果摘要的「发现风险」数字仍按 server 的 post-exemption `summary.total` 显示（这是原口径）；豁免条目只在新的 warning + 明细显示，未改后端计数。`summary.ppe_exempted_count` 与服务端 `ppe_exempted_findings` 是唯一数据源，前端不自己重算豁免。
5. mock/llm 文案归一依赖新 `llm_status/llm_attempted` 字段；旧报告 api 模式且无字段时保持原样（不误改真正的失败）。旧 `analysis_errors` 为空的真实失败仍只有 conflict 文本（本轮在思考块列出时间线冲突补上）。
6. `buildMarkdown` 中 markdown 表格没有做完整 Markdown 转义（仅 `|` 与换行）；证据文本按纯文本放，不执行 HTML。HTML 摘要/明细全部 `esc()`。

---

## 5. UI4-18 回填 final（2026-12-22 07:xx，audit-agents 补）

PDF / 旧报告尾巴已补：见 `FIX_UI418_BACKFILL_FINAL_r896.md`。新增纯显示 helper `src/llm_trace_display_r896.py`、PDF 的模型调用状态块（与 UI 同口径）、`scripts/backfill_ui418_llm_status_r896.py`；实测 8 个旧报告：6 个 mock 回填 `skipped_not_enabled / llm_attempted=false / llm_status_source=backfill_legacy_mock`，2 个 api 无证据留 unknown 不改；原 findings/verdict/冲突文本不变；旧 mock PDF 不再含「模型调用失败」。10 条新测试；干净回归 67 passed in 2.67s。

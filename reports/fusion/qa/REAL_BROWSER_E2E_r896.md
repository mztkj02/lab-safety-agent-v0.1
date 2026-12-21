# REAL_BROWSER_E2E_r896 — 真 Flask HTTP + 真 Edge headless CDP 关键用户流

- 执行：`ux-reaudit-r894`（lead GO 后跑）；时间：**2026-12-22 07:38:40–07:38:47 Asia/Shanghai**（`started_at 2026-12-21T23:38:40.692Z`，总 `duration_ms=7034`）。未 commit、未改 app/server.py 或 ui/index.html。
- **不是 Node stub、不是 file://**：起的是临时项目副本的真实 Flask 进程（`src/main.py serve`，127.0.0.1:8836），浏览器为 **本机 Microsoft Edge headless 159.0.4402.55**（CDP，`--headless=new`，`HeadlessChrome/159.0.0.0`），通过 CDP 真实导航、真实 `DOM.setFileInputFiles` 上传、真实 DOM click、真实 multipart POST，等页面渲染。
- 结论：**最终成功一轮 14/14 checks passed，pageErrors=0，consoleErrors=0，Log.entry(s level=error)=0，4 张 1440×900 截图，全程 7.03 秒**。核心流“首页 → 选文件上传 → 运行分析 → 结果面板出现”通过；新功能“retention 预览（不删除）”也通过（POST 200 并显示真实预览文本）。**0 个阻断/产品 bug 结论**（见 §4 两次环境/脚本修正，均非 UI 缺陷）。
- 用 MockLLM/确定性 mock：临时副本 `.env` 为空（没有复制真实 .env），所以本次未花钱、未调真 VLM、不是模型准确率验收；但 Flask HTTP、浏览器、点击、文件上传、渲染均为真。真实 VLM 由 `real-vlm-e2e-r896` 另条直接 pipeline 验证（本报告未复跑）。

## 0. 运行前后快照（按 lead 要求）

| 项 | 运行前（07:34 左右） | 运行后 | 结论 |
|---|---|---|---|
| `git rev-parse --short HEAD` | `6e3055f` | 未变更（未 commit） | 同 |
| `git diff --stat` 尾行 | `22 files changed, 482 insertions(+), 84 deletions(-)` | `22 files changed, 482 insertions(+), 84 deletions(-)` | 同；本轮未改任何已跟踪源码 |
| `ui/index.html` | 486,812 B，sha256 `86DE28F32F96D5F593FF935655C3354952D16A09C6F98411123E41A2C067EEB3` | 同左 | 未变 |
| `app/server.py` | 429,736 B，sha256 `68EF5F63D929500BA7EF8AC9DAB7ABF9411C6DFB767F8E5DE50413A30BBF0636` | 同左 | 未变 |
| 本轮新增（未跟踪/新文件） | — | `scripts/real_browser_e2e_r896.mjs`、`reports/fusion/qa/REAL_BROWSER_E2E_r896.{md,json,_raw.txt}`、`real_browser_e2e_r896_shots/*.png` | 只写新脚本/报告/截图 |

**隔离根**：`D:\XHHinfo\tmp\real_browser_e2e_r896_a\`（从当前工作树复制 `app,src,ui,configs,rules,prompts,knowledge,config,versions,memory,runs,scripts`，约 19 MB；`.env` 为空文件；`reports/{sessions,uploads,logs}` 空目录；未复制 `models/`、`data/`、真实报告/真实配置）。
**没有污染真仓库 reports**：`/api/analyze` 的会话写进临时根；运行后真仓库只新增上面这些 QA 产物与新脚本。临时根、Edge profile、日志都保留未删；服务已停止（job kill）。

## 1. 环境与真/假边界

| 组件 | 本次用的 | 是否真 |
|---|---|---|
| 服务 | `D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -X utf8 src\main.py serve --host 127.0.0.1 --port 8836`，cwd = 临时根 | ✅ 真 Flask HTTP（127.0.0.1:8836） |
| UI | 临时根 `ui/index.html`（与真仓库同 sha）经 HTTP 提供，GET `/` 200，HTML 486,812 bytes，含 `#runBtn`/`#retentionPreviewBtn` | ✅ 真页面 |
| 浏览器 | `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`，`--headless=new`，`--remote-debugging-port=0`，CDP `Browser.getVersion` → `Edg/159.0.4402.55` | ✅ 真浏览器（无 Playwright/Puppeteer 封装） |
| 视口 | `Emulation.setDeviceMetricsOverride 1440×900, deviceScaleFactor=1, mobile=false`；`innerWidth=1440`，`documentElement.scrollWidth=1425`（无横向溢出） | ✅ |
| 上传 | `DOM.setFileInputFiles` 对 `#fileInput` 选 `...\ui\examples\flammable_01.png`（1,564,083 B，sha256 `de53a3b4…`）；页面 `state.file` name/size/type 正确 | ✅ 真实文件输入，非写入 state 假造 |
| 分析 | 页面 `#runBtn.click()` → `fetch POST /api/analyze` multipart | ✅ 真网络；LLM/mock 为 MockLLM（非真模型） |
| 新功能 | 点 `#tab-settings` → 展开 retention `<details>` → 点 `#retentionPreviewBtn` → `POST /api/retention/preview` | ✅ 真页面 + 真 HTTP；**预览从不删东西**（dry-run），未点“确认清理” |

## 2. 逐步结果（最终成功的一轮）

1. **预检**：Node `fetch GET http://127.0.0.1:8836/` → **200** `text/html; charset=utf-8`，486,812 bytes，含 UI 两个关键按钮；`GET /api/retention/status` → **200**，`{"ok":true,"retention_auto":false,"retention_days":1,"scheduler_started":false,...}`。
2. **打开首页 → 无 console/pageerror**：Edge CDP 导航 `http://127.0.0.1:8836/` → `document.readyState==='complete'`，标题 “场景分析 · LabScope”，`innerWidth=1440`、`scrollWidth=1425`；`pageErrors=0`、`console.errors=0`。`document.body.innerText` 开头为“场景分析…上传图片或视频…”等真实页面文案。截图 `01_home_initial_1440.png`（231,088 B）。
3. **真上传**：CDP 找 `#fileInput`（隐藏 input）→ `DOM.setFileInputFiles([...\flammable_01.png])` → 页面 change handler 执行 `setFile(...)`，`state.file = {name:"flammable_01.png", size:1564083, type:"image/png"}`，`#runBtn.disabled=false`，页面正文出现文件名。截图 `02_file_selected_1440.png`（231,293 B）。这里没有用 `useSample()`，是真文件输入。
4. **点运行 → 真 HTTP → 结果出现**：`Runtime.evaluate("document.getElementById('runBtn').click()")`；从 click 起 **821 ms** 后 `#resultSummary` 可见（`!hidden`，innerText 77 字）。网络事件：`POST http://127.0.0.1:8836/api/analyze` → **200 application/json**（有 `Network.requestWillBeSent` + `Network.responseReceived`；响应体 `analysis_errors: []`、`analysis_failed:false`、`analysis_mode:"multi_agent"`）。页面实测结果：
   - 状态 `模拟结果`；`resultHeadline` = “演示：发现 1 项线索，1 项需要复核”；摘要显示 `高风险 0`、`待复核 1`、`需人工复核`，文案“立即停止所有可能引发火灾的操作，并疏散现场人员。”；正文出现“模拟结果/模拟模式”；`resultSummary` HTML 正常。
   - 截图 `03_result_rendered_1440.png`（292,643 B）证实结果面板已真实渲染（含样例缩略图、风险卡、复核计数、模拟警告）。
5. **新功能 retention 预览**：点 `#tab-settings` → `#panel-settings` 可见；`#retentionPreviewBtn` 的 `details` 初始 `open=false`（脚本按真实用户行为先设 `details.open=true`），点按钮 → 网络 `POST /api/retention/preview` → **200 application/json**，**611 ms** 后文本变化：
   - `#retentionSummary` = `预览（未删除）：将清理 0 个旧报告目录、0 个上传目录（0 个文件，0 字节）；受保护 0，跳过 2。`
   - `#retentionMsg` = `预览完成，未删除任何东西。`；`#retentionApplyBtn.disabled=true`（因为无可清理/未确认，合理）。
   - 截图 `04_retention_preview_1440.png`（121,028 B）。未点“确认清理”，所以没有执行 apply 删除。
6. **汇总**：`REAL_BROWSER_E2E_r896.json` 的 summary = `checks_total 14, checks_passed 14, checks_failed 0, page_errors 0, console_errors 0, log_errors 0, screenshots 4, fatal null`；`duration_ms=7034`。14 条 checks 名称：`real_flask_home_200`、`real_flask_retention_status_200`、`pre_retention_auto_false`、`home_has_no_pageerror_after_load`、`home_has_no_console_error_after_load`、`real_file_input_uploaded`、`result_panel_rendered_after_real_http_analyze`、`analyze_http_200`、`analyze_via_real_http_saw_response`、`retention_preview_http_200`、`retention_preview_rendered_text`、`zero_page_errors_full_run`、`zero_console_errors_full_run`、`zero_log_errors_full_run`。

## 3. 证据文件

| 文件 | 说明 |
|---|---|
| `reports/fusion/qa/REAL_BROWSER_E2E_r896.json` | 机器可读全量：pre、home、upload_after、analyze_result、analyze_http（含响应 body 前 800 字）、retention_ui_before/after、retention_http、14 checks、requests（method/url/status/mime/requestId/时间）、page_errors、console_errors、log_errors、timings、screenshots、hash |
| `reports/fusion/qa/REAL_BROWSER_E2E_r896_raw.txt` | 本次运行的逐行 raw log（START/PRECOND/BROWSER/REQ/RESP/SHOT/RESULT/RETENTION/PASS/SUMMARY） |
| `reports/fusion/qa/real_browser_e2e_r896_shots/01_home_initial_1440.png` | 初始首页（1440×900） |
| `.../02_file_selected_1440.png` | 上传后（文件名、预览、运行按钮） |
| `.../03_result_rendered_1440.png` | 分析结果面板（模拟结果，风险/复核/提示） |
| `.../04_retention_preview_1440.png` | retention 预览文本与仍禁用的确认按钮 |
| `scripts/real_browser_e2e_r896.mjs` | 可重跑脚本（Node 原生 WebSocket CDP；无外部 npm 依赖）。自动写上面 json/raw/png |

## 4. 过程中两次失败 → 修正（如实，非产品 bug）

1. **第一次（07:37:00 左右）waitFor 超时在“文件已选且 run 可用”**：`ui/index.html` 的 change handler 是 `setFile(input.files[0]); input.value = ''`，所以 DOM.setFileInputFiles 成功后 `input.files[0]` 已被 UI 清空；我的脚本却一直等 `input.files[0]` 非空。改为等 `state.file.name/size` 后即通过（`UPLOADED {name:"flammable_01.png", size:1564083,...}`）。**这是测试脚本的等待条件 bug，不是 UI 缺陷**（也是为什么 02 screenshot 生成在文件已在 state 时）。
2. **第二次（07:37:57）retention preview 返回 500**：`FileNotFoundError: ...\tmp\real_browser_e2e_r896_a\scripts\retention_cleanup_r896.py`——我的临时根最初只复制 app/src/ui/configs/rules/prompts/knowledge/config/versions/memory/runs，漏了 `scripts/`。补 `scripts/` 后第三次即 **200**（见 §2 第5步、最终 JSON）。**提示给 lead/部署**：`app/server.py` 的 `_retention_module()` 从 project_root `scripts/retention_cleanup_r896.py` 加载；**部署/打包若不带 scripts/ 目录，retention preview 会 500**；完整仓库无此问题。这属于部署依赖提醒，不在本轮 UI bug 清单。

注：前两次的 500 日志/中间 JSON 被第三次成功运行覆盖（raw/json 是最终成功轮），过程见本节与服务器后台日志（已随 job stop 结束）。

## 5. 局限（不要过度 claim）

- **单一视口 1440×900 桌面**；未重拍 390/360 手机，未做 a11y/键盘走查。`scrollWidth=1425 < innerWidth=1440` 仅证明此页桌面无横向溢出；未覆盖全部 12 tab。
- **单条主链、单次成功运行**：`flammable_01.png` mock 分析（页面很早就返回，analysis 821 ms 是 mock 速度，不代表真 VLM 延迟）。未跑真 VLM；未验证真实模型账本/费用；不能拿本次性能当 VLM SLA。
- **真实点击是 DOM `.click()`**（真实事件处理），**文件选择是 CDP `DOM.setFileInputFiles`**（不是操作原生文件对话框）；不是物理鼠标坐标点击。对于“浏览器 + HTTP + 上传 + 渲染”验收足够，但不等价于手工键盘鼠标全交互。
- 新功能只验 **retention 预览**，没有点击“确认清理”（避免删数据），未验自动 retention daemon、未验分页“加载更多”、模板选择器、PDF 生成、视频/流。
- 临时根没有 `data/`、`models/`，页面因此显示“本地权重缺失/仅 VLM”警告而且部分界面简化；真仓库带模型权重的 home 外观可能不同（功能路径相同）。
- 本报告不替代 r896 全量 pytest（commit `6e3055f` 时另有其他线）；本轮只跑 1 个成功 CDP 流，未跑 pytest。未提交，用户/lead 需自己 commit。

## 6. 复跑（可重跑）

```powershell
# 1)（如需干净）重建隔离根：复制 app/src/ui/configs/rules/prompts/knowledge/config/versions/memory/runs/scripts；空 .env；建 reports/sessions,reports/uploads,reports/logs
cd D:\XHHinfo\tmp\real_browser_e2e_r896_a
$env:PYTHONIOENCODING='utf-8'
& 'D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe' -X utf8 src\main.py serve --host 127.0.0.1 --port 8836
# 2) 另一窗口（bundled node，无 npm 依赖）：
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' `
  D:\XHHinfo\projects\lab-safety-agent-v0.1\scripts\real_browser_e2e_r896.mjs
```

脚本头部记录 `ROOT`/`BASE`/临时根/上传文件；输出覆盖 `REAL_BROWSER_E2E_r896.json`、`_raw.txt`、4 张 png。退出码 0 表示 checks 全过且无 fatal。若要同时检查 `git` 快照，可自行 `git diff --stat` 与 §0 对比。

（完）

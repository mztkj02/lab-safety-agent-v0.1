# FIX_UI_FINAL_r896 — FB-09 前端校准卡片 / PIPE-01 camera_id 控件

- 执行：`audit-ui-1`（本轮独占 `ui/index.html` + tests；未改 `app/server.py` / `src/*`；未 commit、未重启、未删数据、未打印 key）
- 时间：2026-12-22 00:31 +08:00
- 最终 `ui/index.html`：437164 bytes，SHA256 `592E6A62707FDD7DF1A9F32BF934265A9FBEDD95C312B67518FD25286B92C4E1`
- 改动文件：`ui/index.html`；新增 `tests/test_ui_final_r896.py`。
- 产物：本报告 + `reports/fusion/qa/fix_ui_final_r896_pytest.txt`
- 先红后绿：新测试改前 **8 failed in 0.26s** → 改后 **8 passed in 0.65s**。
- 回归：34 个文件（所有引用 `ui/index.html` 的测试 + `test_ux05_agents_llm_status.py` + `test_debounce_r895.py`）**440 passed, 2 skipped in 49.60s**（exit 0）。
- `node --check`（抽取最后一个 `<script>`）exit 0。

## A. FB-09：本地反馈校准（非验收）卡片

### 契约对照（来自 `FIX_FB09_BACKEND_r896.md`）
- 独立偏好 `feedback_tuning_optin`，默认 false；`accuracy_optin` 不可替代（后端已校验）。
- GET `/api/feedback-tuning/preview`：opt-in false 时 200 `enabled:false,status:not_enabled`；不读取/不调模型/不写。opt-in true 返回 stats/exemplars/threshold_suggestions/warnings；`preview_only:true`。
- POST `/api/feedback-tuning/draft`：body `{}`（或 min_n/max_n）；opt-in false → 403；无 provider → 400；成功返回 `applied:false, pending_confirmation:true`，`ai.skipped` 时带 reason/rationale/validation_errors；无自动写回、无持久化。

### 做了
1. **偏好开关**（偏好设置 `#prefsBox`，在 accuracy 开关下）：
   `<label class="switch" for="prefFeedbackTuning"><input id="prefFeedbackTuning" type="checkbox" /> 本地反馈调优同意（feedback_tuning_optin）</label>` + hint 明确“与上面的本机准确率估算独立”“默认关闭”“不自动写回 prompt / threshold / 策略”。
   - `fillPreferences(p)` 读 `p.feedback_tuning_optin === true` 并 `syncFeedbackTuningState(optin, state.live)`；
   - `r892ReadPrefs()` 加 `feedback_tuning_optin: $('prefFeedbackTuning').checked`，因此随现有「保存偏好」POST `/api/preferences`；恢复默认/重置后的 fill 也会同步禁用；
   - 重置确认文案补上「feedback_tuning_optin 也会关闭」。
2. **新卡片** `#feedbackTuningCard`（在偏好卡之后、legacySettings 之前）：
   - 标题 **`本地反馈校准（非验收）`**，badge `只读预览 · 不自动应用`；
   - 状态/说明 `#feedbackTuningNotice`；
   - 按钮 `#feedbackTuningPreview`「读取只读预览」、`#feedbackTuningDraft`「生成待确认草案」——**初始均 `disabled`**；
   - `#feedbackTuningMsg` aria-live，`#feedbackTuningResult` aria-live；
   - 末尾 hint 明确旁注「不是独立验收，也不代表准确率」「待确认草案 applied=false、pending_confirmation=true，没有自动应用按钮」。
3. **JS 状态机** `syncFeedbackTuningState(optin, live)`：
   - 仅当 `optin===true && live===true` 才启用两个按钮；否则 disabled，notice 为“未开启…”/“离线演示…”；未开启时清空上一次结果，避免旧结果误读；
   - 文案：已开启 → “可读取只读预览；草案仍需手动点击生成，结果只待确认、不自动应用”。
4. **只读预览** `loadFeedbackTuningPreview(explicit)`（bind 在按钮 click）：
   - GET `api('/api/feedback-tuning/preview')`（默认 min_n/max_n，无额外 query）；
   - `renderFeedbackTuningPreview(data)` 渲染：
     - `enabled:false / status:not_enabled` → 醒目「未启用本地反馈调优：没有读取本地反馈」（不展示旧数据）；
     - 顶部 banner「只读预览 · 不自动应用」+ status/n_feedback/preview_only；
     - `warnings` 列表；`stats` 汇总 + `per_type` 表（n/confirmed/rejected/changed/纠正率）；
     - `exemplars.positive/negative` 每条 sample_id / predicted→corrected / action / at / origin，并显式显示 `feedbackTuningProvenance`：`human_reviewed===true` → “人工复核”，否则 → **“自动回路（非人审）”**（不会把 auto_case 写成人工复核）；
     - `threshold_suggestions`（risk_type/n/direction/advice/recommendation/note），并写“只读、不写入”；
     - `<details>` 完整 JSON（`esc(JSON.stringify(...))` 转义，无 HTML 注入）供核对。
   - 请求期间两个按钮临时禁用，finally 根据 optin/live 恢复；错误用 banner err + `esc(err.message)`。
5. **待确认草案** `requestFeedbackTuningDraft()`（bind 在按钮 click）：
   - `r892Json('/api/feedback-tuning/draft', 'POST', {})`；
   - 只调用 `renderFeedbackTuningDraft(data)`；不调用 `/api/rollback`、promote、写配置、prompt、threshold；
   - `renderFeedbackTuningDraft`：
     - 正常：banner「待确认草案（未应用，不自动生效）· pending_confirmation=true · applied=false · 这里没有自动应用按钮」；
     - `proposals` 每条以转义后的 JSON 展示，标题「待人审的建议（N 条；不是已应用）」；
     - `data.rationale`、`warnings` 有则显示；
     - `ai.skipped===true` → 醒目「模型没有生成草案」+ `ai.reason` + `ai.rationale` + `validation_errors`（全部 esc）；仍显示 applied=false/pending_confirmation=true，**不显示已应用**；
     - 若服务端意外返回 `applied===true` → 直接显示“异常…只应返回待确认草案；本页不会应用”，不把它当成功；
     - 结果底部再次声明「applied=false：没有写回 prompt / threshold / 策略，也没有保存为版本」。
   - `loadFeedbackTuningPreview` 返回的 stats 等只用于预览；draft 请求不自动携带或应用任何阈值/提示词。
6. `bindR892()` 绑定 `feedbackTuningPreview` / `feedbackTuningDraft` 两个按钮。
7. **未加**：min_n/max_n 输入（使用后端默认 10/6）；预览不自动请求（需点击一次只读预览按钮，符合“GET preview 后显示”）；无任何应用/写回入口（后端本轮也没有 write 入口）；没有“把草案存成文件”。

### 测试（`tests/test_ui_final_r896.py` 5 条 FB-09）
- 静态标记/元素/独立字段：`prefFeedbackTuning`、卡片标题、两个按钮 disabled、字段读写三处、绑定、两个 API 路径、与 accuracy_optin 独立文案。
- Node：`syncFeedbackTuningState` false/离线 → disabled + notice；true/live → enabled + “已开启…待确认/不自动应用”。
- Node：预览渲染包含只读预览/不自动应用/警告/阈值 advice/ppe_missing/两个示例/“自动回路（非人审）”/“人工复核”/完整 JSON。
- Node：`enabled:false` 预览只显示未启用、不显示已应用；正常 draft 显示 pending_confirmation=true/applied=false/待确认/提案/理由；skipped draft 显示 reason/rationale/validation_errors，仍不显示“已应用成功”。
- 静态：load/draft 只命中对应两个 endpoint；不出现 `/api/rollback`、promote、autoApply 等自动应用路径；`renderFeedbackTuningDraft` 含 pending_confirmation/applied。

### 残余
- 只做了 Node 渲染/静态/状态桩，没有起 Flask 做真实 preview/draft 往返（后端已有 7 条 API 测试；UI 用 mock 数据验证）。
- 若用户勾选开关但不点「保存偏好」，按钮仍保持禁用（必须保存到 `/api/preferences` 后才生效，避免“看着已勾选、后端未 opt-in”）。
- 403/400 错误只以 `err.message` 显示，不做专用 UI 引导（后端 error_code 可能混在消息里）；要更细可后续加。
- draft 调用会真实调模型（后端已声明）；UI 只显示服务端返回的 skipped/reason，不重试、不自动花费。

## B. PIPE-01：可选监测会话 camera_id

### 做了
1. 在 `#panel-result` 的源素材卡中、`#runBtn` 之后加一个**默认折叠**的 `<details id="cameraSessionBox">`（放在按钮之后，不改 UX-02 首屏「选择文件」按钮位置）：
   - summary：`<span id="cameraIdSummary">默认：每次上传独立（不共享防抖）</span>`；
   - `<label for="cameraId">监测会话 / camera_id（可选）</label>` + `<input id="cameraId" type="text" maxlength="120" autocomplete="off" placeholder="如 lab-cam-01（留空 = 每次上传独立）">`，**无默认 value**；
   - 按钮 `#genCameraId`「一键生成」、`#clearCameraId`「清除」；
   - hint 写明：**仅同一监测会话的连续独立帧 ≥阈值才可能产生告警；换会话（修改/清除 camera_id）会重置防抖。留空（默认）每次上传都是独立 scope，不同上传不会累计 streak。值存本机 localStorage，可复用。**
2. 新增 JS（放在 `normalizeObservedAt` 后）：
   - `const CAMERA_ID_KEY = 'labscope.cameraId'`；
   - `normalizeCameraId`：去控制字符、trim、截 120（与服务端 `camera_id` 校验相同长度/控制字符边界，且不抛错）；
   - `readCameraId()`：从 `#cameraId` 取归一化值；
   - `saveCameraId(value)`：写/清 localStorage、更新输入框与 summary 文案（当前会话 id / 默认独立）；
   - `initCameraId()`：boot 时（`bindR892()` 之后、`lockInput(true)` 前）从 localStorage 恢复；即使本地存储禁用也不影响本次输入；
   - `generateCameraId()`：`monitor-<base36 time>-<random>`，写入 localStorage 并返回；
   - `appendCameraId(fd)`：**仅 `if (id)` 才 `fd.append('camera_id', id)`**。默认空值不提交字段 → server 继续走 r895 `upload_debounce_camera(report_id)` 的每次上传独立 scope。
3. `runAnalysis()` 在 `fd.append('high_risk_experiment', …)` 后调用 `appendCameraId(fd)`；`runVideoAnalysis()` 也调用 `appendCameraId(fd)`（server 视频端点会忽略该字段；不会伤害；视频多帧本身已有自己的内部计数）。
4. `bindEvents()` 绑定：`#genCameraId` click → `generateCameraId()` + focus；`#clearCameraId` click → `saveCameraId('')` + focus；`#cameraId` input → 实时 `saveCameraId(value)`（输入即持久化，刷新可复用）；`boot()` 调 `initCameraId()`。
5. 未改任何 server 代码、未改 r895 的默认 scope 逻辑；默认 HTML 输入无 value；没有在未生成/未输入时给后端传 `camera_id`。

### 测试（`tests/test_ui_final_r896.py` 3 条 camera）
- 静态：`cameraId/genCameraId/clearCameraId/cameraIdSummary` 存在；说明文案；`appendCameraId(fd)` 在 `runAnalysis` 与 `runVideoAnalysis` 中；`appendCameraId` 有 `if (id)` 守卫；默认 input 无 value；`initCameraId()` 在 boot；事件绑定存在。
- Node：`normalizeCameraId` trim/去控制字符/120 截断；空值 → `appendCameraId(new FormData())` 的 `has('camera_id') === false`（**默认不改变 r895 行为**）；有值 → FormData `camera_id` 为 trim 后值；`saveCameraId` 存 localStorage、`initCameraId` 恢复；`generateCameraId` 以 `monitor-` 开头并写 localStorage；`saveCameraId('')` 删键 + summary 回到“每次上传独立”，后续 append 不带字段。
- 回归包括既有 `tests/test_debounce_r895.py`（默认无 camera_id 两次上传各 streak=1）：**已随 34 文件回归通过**，server 代码未改。

### 残余 / 限制
- 视频路径也发 `camera_id`，但 `/api/video/analyze` 当前不消费该字段；无影响（未知 form 字段被忽略）。真正需要“同会话跨上传累计”的是单图 `/api/analyze`，UI 已覆盖。
- `camera_id` 只存 localStorage（浏览器 profile 生效）；清浏览器数据/换浏览器会重新为空（默认独立 scope），符合安全默认。
- 生成 ID 用时间+Math.random（非加密随机）；只是前端标签，不是安全 token。不同浏览器/用户可能撞 ID 的概率极低但非零；若要求全局唯一应改 server 生成/UUID，本轮未动 server。
- 没有修改说明/帮助文档；只在控件 hint 内解释。
- 输入框在默认折叠的 details 里（避免压回 UX-02 首屏）；当前会话 id 会显示在 summary；互操作上，折叠时仍可见 summary。

## 回归汇总

- 新 `tests/test_ui_final_r896.py`：改前 **8 failed**（0.26s）→ 改后 **8 passed**（0.65s）。
- 全部引用 `ui/index.html` 的测试（自动收集 `ui/index.html|index.html` 内容匹配）+ `tests/test_ux05_agents_llm_status.py` + `tests/test_debounce_r895.py`：**34 files, 440 passed, 2 skipped in 49.60s**，exit 0。原始输出：`reports/fusion/qa/fix_ui_final_r896_pytest.txt`。
- 前一轮（UX-01/02/03）和我上一轮（UI1-01/02/UX-05）测试仍全绿（含在 34 文件集合）。
- `node --check` exit 0。未跑全仓；其它线并发改 src/tests。

## 可接活 / 留待
1. 给 FB-09 UI 补真实 Flask 的浏览器/集成冒烟（preview 403/enabled、draft skipped/ok、optin 切换后按钮状态）。
2. 把 camera_id 的 `cameraSessionBox` 文案/帮助文档同步；若视频端点未来支持，可复用同一 input。
3. 若需要网页内“执行清理/删除记录”，仍需 server 路由与白名单，本轮未碰。

### B-补验（p1-pipe01-verify，2026-12-22）：Flask 主链 camera_id 集成已验

- 原残余「没有真摄像头会话/跨上传链路验收」已部分关闭：`tests/test_p1_pipe01_camera_integration_r896.py` 3 条用 `create_app` + `test_client` 真 `POST /api/analyze` multipart（fake pipeline payload 返回 `REAGENT_AUTO`，server 真实读 `request.form['camera_id']` → 真实 `wire_analysis` → `AlertDebouncer`）：
  - 同 `camera_id` 第 1 张 streak1 不触发，第 2 张不同字节 PNG → `streak=2`、`alert_triggered=True`、`/api/alerts count=1`、`alerts.jsonl` 1 条 shadow 候选；
  - 不带 camera_id 仍 `upload:` 独立 scope、各 streak1、count0（r895 语义保持）；
  - 不同 camera 分开累计（A 第2帧触发时 B 仍 streak1）。
- 3 passed in 0.71s；14 文件 428 passed in 16.83s（原文 `p1_pipe01_verify_pytest.txt`；报告 `FIX_PIPE01_VERIFY_r896.md`；`FIX_PIPELINE_R896.md` §8 亦追加）。本轮未改 src/server；无 source 缺陷需修。
- 仍未验：真实浏览器操作 + 真 VLM/RTSP；视频端点仍不消费 camera_id；camera_id 是客户端标签非安全 token。详见报告 §6。

# GUI 只读回归审查（swarm-gui-regression，1218noon）

- 时间：2026-12-18 14:46（Asia/Shanghai）
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`，HEAD `b46981631d9bc5ffb18841301a03fbfcc24855f7`
- 范围：`git log 6e26ab2..HEAD -- ui/index.html tests/test_gui.py` 的 UI 提交
  - `ca9fc18` Improve upload validation and accessible inline error feedback
  - `dd9776d` Reset invalid file selection so stale upload cannot be analyzed
  - `06db569` Improve GUI error messages for offline service and 413
  - `653ccaf` Announce analysis busy state and prevent silent waiting
  - `03ff4cb` Apply Kimi GUI review fixes to upload whitelist and busy progress
  - `ee70392` Align GUI upload help and validation with server-supported formats
  - `68725f6` Tighten GUI upload MIME whitelist to server-supported types
  - 合计 `ui/index.html` +59/-8 行、`tests/test_gui.py` +15 行（`git diff --stat 6e26ab2..HEAD`：66 insertions, 8 deletions）
- 被测文件：`ui/index.html` length 94133，SHA256 `954BC8B9CB928518C732108A49239544603B14F4F77FB9805F7FD93E0894185B`；`tests/test_gui.py` 186 行
- 纪律：未改任何源码/测试；未跑全量 pytest；未调用任何模型 API。

## 这次 UI 改了什么

文件选择现在做客户端类型/64MB 校验，非法选择会调用 `resetFileSelection()` 清空 `state.file`、预览和提示后，在结果页显示 `role="alert"` 错误；`input` 的 `change` 里清空 `input.value` 以便重选同一文件；`api()` 给 fetch 失败和 HTTP 413 更友好的中文提示；分析期间切到结果页并写 `aria-live="polite"` 的进度提示，按钮加 `aria-busy`；格式提示扩到服务器实际支持的 11 种格式，并给 dropzone 加 `aria-describedby`、隐藏的 file input 加 `aria-label`。

## 结论（先看）

**没有发现阻断发布的功能性 bug，也没有移动端/横向溢出回归。** 对照 `swarm-mobile-cdp` 的 390x844 CDP 复跑一致（见文末）。

发现 3 个真实但非阻塞的问题 + 1 个测试缺口（合计 4 条，按优先级）：

| # | 级别 | 问题 | 是否阻塞 |
| --- | --- | --- | --- |
| 1 | 中（无障碍） | `#resultBanner` 的 `aria-live="polite"` 与子节点 `role="alert"/"status"` 嵌套，读屏可能重复播报/优先级冲突（Kimi 评审已提，未修） | 否，但建议修 |
| 2 | 低 | 前端 MIME 白名单是 OR 扩展名；`.jfif` 等被前端接受后仍被后端按后缀 400 拒绝 | 否 |
| 3 | 低（无障碍） | `aria-describedby=dzHint` 让格式提示和文件名共用；选文件后描述只剩文件名，格式提示丢失且选择成功无 live 通知 | 否 |
| 4 | 低（测试缺口） | 新增的 GUI 断言都是子串匹配，不执行新逻辑；删掉非法选择的 `resetFileSelection()` 调用测试仍全绿 | 否 |

**Verdict：无功能阻塞；建议修 #1（一行即可）后再当作无障碍验收通过。#2/#3 可随后续迭代。**

## 核实通过的部分（避免误报）

用无头 Edge 加载 `file:///.../ui/index.html`，只做 `Runtime.evaluate`（改的是页面内存态，未改仓库文件），结果：

- `change` 事件选有效文件（`lab.png`, image/png, 2048B）：`input.files.length` 变为 0，但 `state.file` 仍是该 File（size 2048），`new FormData().append('file', state.file)` 得到的 `file.name=lab.png`、`size=2048`，预览 `display=block`、有 1 个 `<img>`，`dzHint` 显示文件名。**`input.value=''` 没有丢文件，重选同一文件可行。**
- 超限（`size=64*1024*1024+1`）：`state.file=null`、预览清空、提示还原、tab 切到 `tab-result`、Banner 显示“文件超过 64 MB 上限…”。无效类型（`notes.txt`）同样 reset 并显示“文件类型不支持…”。**stale upload 确实不能被再提交。**
- 模拟 `state.live=true` 并挂起 `/api/analyze`：`runBtn.disabled=true`、`aria-busy="true"`、按钮文字“分析中…”、结果页 `role="status"` 提示可见；拒绝 fetch 后 `disabled=false`、`aria-busy` 被移除、文字恢复“运行分析”、Banner 为“分析失败：无法连接本地服务，请确认服务已启动后重试。”。
- 之前的 Kimi 评审第 1 条（结果页未激活时错误不可见）已被 `03ff4cb` 的 `selectTab($('tab-result'))` 修复；第 3 条（声明格式范围不一致）已被 `ee70392` 修复。
- `api()` 的 catch 只包 `fetch` 本身；全文件没有使用 `AbortController`/超时 signal，因此不会把中止误报成“服务未启动”。413 分支在 `res.json()` 之前，Flask 的 413 JSON 不会抢走文案。
- 边界小瑕疵（未列为发现）：客户端判 `file.size > 64MiB`，服务端 `MAX_CONTENT_LENGTH` 限制的是含 multipart 头的整个请求体（`app/server.py:94`），所以恰好 64MiB 边界的文件会先通过前端再被 413（文案仍然友好正确）。另外 `accept="image/*,video/*"` 仍让文件选择器列出前端会拒绝的类型（如 heic），会得到“文件类型不支持”文案，不算 bug。

## 发现

### 1.（中，无障碍）`#resultBanner` 嵌套 live region：外层 `aria-live="polite"` + 内层 `role="alert"/"status"`

- 位置：`ui/index.html:280`（`<div id="resultBanner" aria-live="polite">`），内层 `ui/index.html:1342,1360,1373,1404`（`role="alert"`）和 `:1383`（`role="status"`）
- 来由：`ca9fc18` 给容器加了 `aria-live="polite"`，但内层仍保留 `role="alert"`（隐式 `aria-live="assertive"`、`aria-atomic="true"`）和 `role="status"`。`reports/fusion/kimi_gui_review.md` 第 2 条已提，后续提交没修。
- 实测证据（无头 Edge `Accessibility.getFullAXTree`）：
  - 出错后：一个 `generic` 节点属性 `live=polite, atomic=false, relevant="additions text"`，其子节点是 `alert`，属性 `live=assertive, atomic=true, relevant="additions text"`。
  - 分析中：外层 `generic live=polite` 下有 `status` 节点 `live=polite, atomic=true`。
  - 即同一个文本处在两层 live region 中，部分读屏（如 NVDA/JAWS）可能播报两次，且 polite/assertive 优先级冲突。
- 修复（二选一，改动很小）：
  - A：保留容器的 `aria-live="polite"`，把 `resultBanner` 里内层插入的 `role="alert"` 改成普通 `div`（`renderReport` 的普通 info 失败摘要仍能被 polite 通知）；或
  - B：去掉 `#resultBanner` 的 `aria-live="polite"`，只在真正要通知的节点上保留 `role="alert"`/`role="status"`，并给 `renderReport()` 的成功摘要（`:1427` 的 `banner info`）补 `role="status"`。
  - 注：`settingsMsg` 在 `:502` 也有 `aria-live="polite"` 且子节点 `:663,695,698,703` 用 `role=alert/status`，是同一模式的**既有**问题（不在本次 diff 内），可一起清。
- 若跳过：读屏用户在出错/分析中时可能听到两遍或被打断；不影响视觉用户与功能。

### 2.（低，前后端校验不一致）MIME 命中但后缀不在服务器白名单的文件，前端接受、后端按后缀 400

- 位置：`ui/index.html:1311-1316` 的 `isImage = imageMimes.has(mime) || /\.(…)$/i.test(name)`（视频同理）；后端 `app/server.py:291-296` 只看 `Path(upload.filename).suffix.lower()`，白名单来自 `src/pipeline.py:36-37`。
- 具体复现：
  - 无头 Edge 实测 `setFile(new File(['x'], 'scan.jfif', {type:'image/jpeg'}))`：`state.file=scan.jfif`、`dzHint` 显示 `scan.jfif (0 KB)`，前端接受（因为 `image/jpeg` 在 `imageMimes` 里，而 `.jfif` 不在后缀正则里）。Chrome 会把 `.jfif` 映射为 `image/jpeg`，这是常见真实文件。
  - 用 Flask `create_app(tmp).test_client()` 实测（临时目录，未进模型/未跑 API）POST `/api/analyze` 文件名 `scan.jfif` → `400 {"ok": false, "error": "不支持的文件类型 .jfif，请上传图片或视频"}`；无扩展名 `noext` 同样 400。
  - 反向：后缀合法但 MIME 不在白名单（如 `photo.png` + `application/octet-stream`，拖拽/共享文件常见）仍被前后端都接受——说明这个 MIME 白名单并没有真正“收紧”服务端的接受面。
- 影响：小。用户先看到预览/文件名以为可用，点了分析、可能上传最大 64MB 后才得到“不支持的文件类型”。不是崩溃或数据错误。
- 修复：与服务器保持同一判据——只校验 `name` 的后缀（小写、在 11 个后缀集合内），去掉 MIME OR 分支；若想保留 MIME 提示，则改成 `后缀合法 && (mime 为空 || mime 在白名单)`。同时可把 `accept` 从 `image/*,video/*` 改成精确扩展名列表。

### 3.（低，无障碍）`aria-describedby="dzHint"` 让格式提示和文件名共用一个节点：选择有效文件后格式说明消失，选择成功也没有 live 通知

- 位置：`ui/index.html:207-209`（dropzone 加 `aria-describedby="dzHint"`，`dzHint` 初始是“支持 jpg / … / webm”）；`ui/index.html:1328` 在 `setFile` 成功后把 `dzHint.textContent` 覆盖为 `name (×× KB)`；`ui/index.html:1306` reset 又换回格式提示。
- 实测证据（无头 Edge AX 树）：
  - 选择前：dropzone（role=button）`name="选择图片或视频"`，`description="支持 jpg / png / webp / bmp / gif / tiff / mp4 / mov / avi / mkv / webm"`，`describedby="dzHint"`。
  - 选中 `lab-photo.png (2048B)` 后：`description="lab-photo.png (2 KB)"`——支持的格式清单从可访问描述里消失。
  - 该值变化没有 `aria-live`；页面里没有别处播报“已选择文件”，所以键盘/读屏用户无法确认文件是否被接受、选中的是哪个文件（读屏要重新聚焦 dropzone 才能听到描述）。
- 修复：把“支持的格式”做成独立的静态说明节点（继续被 `aria-describedby` 引用），文件名/大小放到另一个 `aria-live="polite"` 的独立状态节点（或把 `dzHint` 的“已选”提示加 `role="status"` 并避免覆盖格式说明）。
- 若跳过：视觉用户不受影响；只用读屏的用户会失去格式提示与选择确认。

### 4.（低，测试缺口，不是运行时缺陷）新增的 GUI 测试全部是 HTML 子串断言，没有执行新逻辑

- 位置：`tests/test_gui.py:71-85`，新增的 15 行都是 `assert "…" in html`；加上旧的 `test_gui_script_has_balanced_braces`（`:181-186`）也只是数括号。没有任何用例在 JS 环境执行 `setFile` / `resetFileSelection` / `api()` / 413 / 失败回退。
- 具体会漏的回归：把 `ui/index.html:1318`、`:1323` 的 `resetFileSelection();` 调用删掉（函数定义仍在，子串断言 `"function resetFileSelection" in html` 依然通过）→ 前端不再清 `state.file` 和预览，非法文件仍被保留，但现有测试全绿。同样，把 `if (res.status === 413)` 的判断改错、或 `input.value=''` 的位置挪走，测试也测不出。
- 影响：这些新分支以后很容易被改坏而 CI 不报警。
- 建议：补一个小的无头浏览器/JS 行为测试（仓库已有 `scripts/gui_mobile_smoke.mjs` 的 CDP 先例）：加载 `file://.../ui/index.html` 后调用 `setFile({name:'x.txt', type:'text/plain', size:1})` 断言 `state.file === null` 与 banner 文本，再断言超限、合法文件的 FormData 仍有该文件；至少不要只靠子串。可标 `skipif` 无 Edge 的机器。

## 我实际运行的命令与结果

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1

# 1) GUI 专属测试（允许项）
.\.venv\Scripts\python.exe -m pytest tests/test_gui.py -q
# => 8 passed in 0.29s

# 2) 抽取 <script> 后做语法检查（允许项）
node --check %TEMP%\gui_script_check_swarm.js
# => exit 0（抽出的脚本文本 63186 bytes）

# 3) 交叉检查时同进程跑（非全量）
.\.venv\Scripts\python.exe -m pytest tests/test_risk_forecast_integration.py tests/test_gui.py -q
# => 13 passed in 0.59s
```

- 无头 Edge 探针（临时脚本在 `%TEMP%\swarm_gui_probe.mjs`、`%TEMP%\swarm_gui_ax_probe.mjs`，未放入仓库）：`--headless=new --remote-debugging-port=9341/9342 --user-data-dir=<tmp>`，加载 `file:///D:/XHHinfo/projects/lab-safety-agent-v0.1/ui/index.html`，用 `Runtime.evaluate` 调 `setFile` / 派发 `change` / 挂起 `fetch` 模拟 pending；用 `Accessibility.getFullAXTree` 取上面的 live region/description 证据。全程未改 UI 文件、未启动 Flask 服务、未调模型 API。
- Flask `test_client` 探针：临时目录只拷 `ui/index.html` 和 `configs/strategy_current.json`，`POST /api/analyze` 文件名 `scan.jfif` / `noext` 均在进入模型前返回 400（用来证实发现 #2 的后端行为）。

## 未检查 / 边界

- 没有跑全量 pytest，没有调用任何模型或网络 API。
- 没有用真实读屏软件（NVDA/JAWS/VoiceOver）实测；发现 #1 的“可能重复播报”来自 AX 树的 `live=polite` 包 `live=assertive` / `live=polite` 结构，是读屏实现相关的风险，不是本机实测的播报记录；但嵌套本身是确定的事实。
- 发现 #2 的后端拒绝用 `create_app` + `test_client` 实测；没有真的上传大文件跑完整 `/api/analyze` 主流程（避免模型调用）。
- 390px 结论不是我测的，来自 `swarm-mobile-cdp`；我只读了其报告并在下文引用。其探针只覆盖 reload 后默认状态，未覆盖 banner 显示时的布局。

## 与 swarm-mobile-cdp 的对照（已互发回执）

- 对方方式：只读运行 `scripts/gui_mobile_smoke.mjs`，无头 Edge，`--remote-debugging-port=9333`，`Emulation.setDeviceMetricsOverride 390x844, deviceScaleFactor=1, mobile=true`，`Page.reload({ignoreCache:true})` 后 `Runtime.evaluate`，exit 0；脚本与 UI 均未改；未跑 API/全量 pytest。
- 对方原始输出：`{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":[]}` → `innerWidth=390, innerHeight=844, documentElement.scrollWidth=390, body.scrollWidth=390, over=[], inner=[]`，默认初始状态无横向溢出。
- 对方被测文件与我一致：`ui/index.html` SHA256 `954BC8B9CB928518C732108A49239544603B14F4F77FB9805F7FD93E0894185B`，length 94133，mtime 2026-12-18 13:50:56；对方复跑发生在 HEAD `b469816` 生成前，但当时工作区 ui/index.html 就是这个文件，复查 `git diff HEAD -- ui/index.html` 为 0 行；`b469816` 只新增 `reports/fusion/swarm_mobile_rerun.md`。其报告：`reports/fusion/swarm_mobile_rerun.md`。
- 对照结论：**我的审查没有 UI 相关阻塞，也没有移动端/横向溢出问题，与对方数字不一致的情况不存在。** 对方的 `over=[]/inner=[]` 只说明默认状态没有溢出；它没有做 AX 树或文件选择态验证，因此不能反证本报告 #1/#3（无障碍）与 #2（校验逻辑）；我也没有把对方结果外推到 banner 可见的所有状态。**双方互发正式回执确认：no UI blocker，发现互不冲突。**
- 对方已在 `reports/fusion/swarm_mobile_rerun.md` 加入协作回执；对方同意在我写完本文件后于末尾追加“mobile-cdp 回执”小节（只改本文件）。

## mobile-cdp 回执（swarm-mobile-cdp，2026-12-18 14:47）

- 已读本报告。确认文末“与 swarm-mobile-cdp 的对照”准确引用我的 390x844 CDP 复跑：只读运行 `scripts/gui_mobile_smoke.mjs`，无头 Edge CDP 端口 9333，`Emulation.setDeviceMetricsOverride` 390x844（deviceScaleFactor=1, mobile=true），`Page.reload({ignoreCache:true})` 后 `Runtime.evaluate`，exit 0；原始输出 `{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":[]}`，即 `innerWidth=390`、`innerHeight=844`、`documentElement.scrollWidth=390`、`body.scrollWidth=390`、`over=[]`、`inner=[]`。`ui/index.html` SHA256 `954BC8B9CB928518C732108A49239544603B14F4F77FB9805F7FD93E0894185B`，length 94133，mtime 2026-12-18 13:50:56；当时工作区文件与 HEAD `b469816` 的 `ui/index.html` 一致（`git diff HEAD -- ui/index.html` 为空），`b469816` 只新增了我的报告。脚本与 UI 均未改，未跑 API/全量 pytest。
- 同意本报告的总体结论：**没有 UI 相关阻塞，也没有移动端/横向溢出回归**（no UI blocker）。双方正式回执一致，发现互不冲突。
- 范围确认：我的 `over=[]/inner=[]` 仅覆盖 390x844 reload 后的默认初始状态，不能外推到 `#resultBanner` 等动态可见的所有状态；我未独立复测本报告的 AX 树、MIME/后缀、`aria-describedby` 或测试缺口发现，因此不对其作反驳或背书，仅确认它们与我的默认状态数字不冲突。本报告 #1（中，无障碍 live region 嵌套）按报告建议修，不属于功能/移动端阻塞。
- 我方记录：`reports/fusion/swarm_mobile_rerun.md` 的“与 swarm-gui-regression 的协作回执”一节已写入同样的双向确认。本次仅在本文件末尾追加本小节，未改正文或源码。

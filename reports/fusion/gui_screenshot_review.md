# LabScope GUI 真浏览器截图审查（桌面 1440 / 手机 390）

- 时间：2026-12-18 23:47–23:52（Asia/Shanghai）
- 仓库 / 分支 / HEAD：`D:\XHHinfo\projects\lab-safety-agent-v0.1` / `1218noon` / `466a2cff177bee53aa04c28a49a9776fb050ccef`
- 审查对象：`ui/index.html`，**SHA256 `bb59451c19b57127f0344cc18a28d60aedfa82dc6cb06e5b836e351a0397042b`**，141036 bytes，mtime 2026-12-18 23:00:14；捕获时 `git diff HEAD -- ui/index.html` 为空，与 HEAD 一致。
- 方法：真实 Chromium 内核 **Microsoft Edge 159.0.4402.55 `--headless=new`** + CDP；`file:///.../ui/index.html` 静态页；未启动服务、未调用任何模型 API、未运行 `blind_v1`、未修改源码/测试/配置。
- 证据目录：[gui_screenshot_review_assets/](gui_screenshot_review_assets/)（17 个 PNG，其中 desktop fullpage 与 firstscreen 同哈希，去重 16 张；均已用 read_image 查看或同哈希复核；另含抓取脚本与原始 metrics JSON）。
- **快照边界（重要）**：上述 SHA 是本次截图实际渲染版本。23:55:08 起 lead 的并行“模型设置 override_env 修复”开始修改 `ui/index.html`（`+4/-1`，已查看 diff，仅涉及 `#panel-settings` 与 `renderSettings/readSettings/saveSettings`），不属于本报告快照；该 diff 不在首屏渲染路径，但合入后如需把设置面板/最终 HEAD 纳入视觉验收，应以最终 SHA 重跑一次截图。

## 结论（先看）

| 项目 | 结果 |
| --- | --- |
| **发布阻断级 blocker** | **0** |
| 桌面 1440×1000 首屏 | **通过**：无横向溢出、无遮挡、按钮可见、文本完整，全部内容一屏内可见 |
| 手机 390×844 首屏 | **通过**：无横向溢出、无遮挡、主按钮完整可见；结果区在首屏下沿自然续到滚动，长图完整 |
| 抽屉 / 高级设置层级 | **通过**：抽屉与模态框均完整在视口内、遮罩命中正确、Esc/点外关闭并归还焦点 |
| 键盘导航 | **基本通过**：Tab 顺序、roving tab list 方向键、对话框焦点约束均正常；**有 1 个非阻塞焦点缺陷**（见 F-01，建议修） |
| 其他非阻塞观察 | F-02 两个触控目标偏小；F-03 负 margin 导致既有 mobile smoke 的 `inner` 假阳性（均非阻塞） |

**Verdict：首屏视觉无 blocker，可按“桌面 1440 / 手机 390 首屏视觉通过”记录；若验收口径要求键盘可见焦点严格通过（WCAG 2.4.7），建议先修 F-01 再宣称无障碍通过。**

## 本次实际运行与证据

1. **现有移动端脚本（未改动）**：`node scripts/gui_mobile_smoke.mjs`，exit 0，原始输出：
   `{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":["DIV.:359>253","SPAN.visually-hidden:70>1"]}`
   - `over=[]`、`sw=bsw=390` 与本次独立抓取一致。
   - `inner` 两条均非真实截断：`DIV` 是 `.page-head>div` 被 `#pageSub` 的负 margin 撑大；`SPAN.visually-hidden` 是读屏专用隐藏文本。详见 F-03。
2. **独立浏览器抓取**：复用现有 `gui_mobile_smoke.mjs` 的 Edge CDP 路径并补足截图/度量/焦点/抽屉/对话框；脚本存于证据目录 [capture.mjs](gui_screenshot_review_assets/capture.mjs)（端口 9461）、[probe.mjs](gui_screenshot_review_assets/probe.mjs)（端口 9462）。不覆盖仓库既有 `labscope_*_20261218.png` 与 `labscope_visual_smoke.json`，全部写入 `gui_screenshot_review_assets/`。
3. 原始结果：[capture_metrics.json](gui_screenshot_review_assets/capture_metrics.json)（23:47:22–23:47:40）、[probe_metrics.json](gui_screenshot_review_assets/probe_metrics.json)（23:51:56–23:52:17）。等待页面 `readyState=complete` 且 `#sampleGrid` 渲染完成后再截图/测量；`console=[]`（无 JS 异常）；5 次 `Fetch net::ERR_FAILED` 是 `file://` 离线态访问 `/api/*` 的预期失败，页面正确落到“离线演示模式 / 本地服务离线”静态回退。

### 关键截图（均用 read_image 查看，或与已查看截图同哈希复核）

| 截图 | 尺寸 / bytes | 观察用途 |
| --- | --- | --- |
| [desktop_1440x1000_firstscreen.png](gui_screenshot_review_assets/desktop_1440x1000_firstscreen.png) | 1440×1000 / 197577 | 桌面首屏（=整页，文档高 1000） |
| [desktop_1440x1000_fullpage.png](gui_screenshot_review_assets/desktop_1440x1000_fullpage.png) | 1440×1000 / 197577 | 与首屏同哈希 `5e134fb5…`，桌面无第二屏 |
| [mobile_390x844_firstscreen.png](gui_screenshot_review_assets/mobile_390x844_firstscreen.png) | 390×844 / 84829 | 手机首屏 |
| [mobile_390x844_fullpage.png](gui_screenshot_review_assets/mobile_390x844_fullpage.png) | 390×1253 / 110801 | 手机整页：结果区与页脚完整，SHA `6cbe7022…` 与旧基线整页一致 |
| [mobile_390x844_sidebar_open.png](gui_screenshot_review_assets/mobile_390x844_sidebar_open.png) | 390×844 / 56055 | 手机抽屉打开、遮罩与全部导航项 |
| [mobile_390x844_advanced_open.png](gui_screenshot_review_assets/mobile_390x844_advanced_open.png) | 390×844 / 55534 | 手机高级设置模态框完整可见 |
| [desktop_1440x1000_advanced_open.png](gui_screenshot_review_assets/desktop_1440x1000_advanced_open.png) | 1440×1000 / 206014 | 桌面高级设置模态框、背景虚化层级 |
| [desktop_focus_01.png](gui_screenshot_review_assets/desktop_focus_01.png) ～ [desktop_focus_06.png](gui_screenshot_review_assets/desktop_focus_06.png) | 1440×1000 | 前 6 个 Tab 停靠点（01 场景分析、02 导航切换、03 模式药丸、04 使用帮助、05 面板无环、06 高级设置） |
| [mobile_focus_01.png](gui_screenshot_review_assets/mobile_focus_01.png) ～ [mobile_focus_03.png](gui_screenshot_review_assets/mobile_focus_03.png) | 390×844 | 手机前 3 个焦点环：导航切换、模式药丸、帮助图标 |
| [mobile_390x844_focus_04_panel_scrolled.png](gui_screenshot_review_assets/mobile_390x844_focus_04_panel_scrolled.png) | 390×844 / 85775 | **F-01 证据**：第 4 次 Tab 后页面自动下滚 161px，顶栏/标题滚出，焦点落在大面板上且无环 |

桌面首屏/整页与旧基线同像素哈希 `5e134fb50672f509019991101a99c58ceafe3a50584cb531e744b587df5e7bb3`；手机整页与旧基线同哈希 `6cbe70224ebbcaaf7737f31d22da3641bccff933cc9b53b1eab446e1b6317743`。本次为 23:47 重新实测（新目录、新 mtime），不是复用旧图。

## 通过项与证据

### 1. 桌面 1440×1000 首屏

- `innerWidth=1440, innerHeight=1000, devicePixelRatio=1`；`documentElement/body scrollWidth=1440`，`scrollHeight=1000`（body 内容高 918），首屏即整页。
- **横向溢出 0**：无任何可见元素 `right > 1440.5` 或 `left < -0.5`；`scrollWidth>clientWidth` 的可见文本/控件为 0。
- **遮挡 0**：22 个可见可交互/可聚焦节点（9 个导航 tab、3 个样例按钮、dropzone、panel、高级设置、换一组、场景下拉、运行分析、最近分析、导航切换、模式药丸、帮助）中心点 hit-test 全部命中自身或子节点。`#latestBtn`（最近分析）在离线态为 `disabled`，视觉变灰并正确跳过 Tab，符合离线语义。
- 页面结构完整可见：左侧 224px 导航含全部分组与底部“模型设置/本地服务离线”；顶栏“分析工作台 › 场景分析”、离线药丸、使用帮助；主区“分析素材”卡片（dropzone、3 张样例、场景下拉、运行分析按钮）与“分析结果”空态/指标/离线提示同屏；页脚完整显示。截图中无重叠、无文字截断、无按钮出屏。

### 2. 手机 390×844 首屏

- `innerWidth=390, innerHeight=844, dpr=1`；`documentElement/body scrollWidth=390`、`scrollHeight=1253`；`overRight=[] / overLeft=[]`（可见元素无越界）。
- **无横向溢出**：`sw=bsw=innerWidth=390`。界面采用单列堆叠，卡片左右边距各 13px，内容宽 364。
- **按钮/控件可见**：默认态 13 个可见交互节点中 12 个可聚焦（`#latestBtn` 离线 disabled），中心点 hit-test 全部命中自身；无元素被顶栏/卡片遮挡。关键控件实测矩形：
  - 导航切换 32×32 @(10,11)；离线药丸 105×28.8 @(224,13)；帮助图标 17×25 @(356,14)（文字被 ≤640 断点隐藏，保留 `aria-label="使用帮助"`，图标/焦点环可见）。
  - 拖拽区 332×218 @(29,232)；3 个样例各 104×72；场景下拉 332×43 @(29,613)；**运行分析 332×46 @(29,670–716)**，完整位于 844 首屏内。
  - 分析结果卡自 y≈751 开始，首屏下沿截在指标行中部，是正常纵向滚动延续而非裁切：整页图（高 1253）完整显示风险条目/模型调用/分析耗时、空态插图与提示、离线说明及两行页脚。
- **首屏文本完整**：标题、副标题、dropzone 三行、样例叠字（个人防护/试剂管理/热源操作）、“换一组”、“分析场景”、下拉选项、“运行分析”、“分析结果/等待分析”均完整可读，无省略号/截断。
- 唯一 `inner` 项是 F-03 的负 margin 容器（`scrollWidth 359 > clientWidth 253`），非文本裁切、非文档溢出；实际文字 range 末端 x=273，最近分析按钮左缘 x=278，两者不重叠，详见 F-03。
- 手机底部/结果区与页脚在整页截图中全部可见，无文本截断；未发现按钮被遮挡或不可见。

### 3. 手机抽屉层级（真实点击）

- 点击前：`#navToggle aria-expanded=false`；`#sidebar` `visibility:hidden; transform:translateX(-239.4px)`（不参与命中/不显示），文档宽仍 390。
- 点击 `#navToggle` 后：`aria-expanded=true`；侧栏 `position:fixed`，矩形 `(0,0,228,844)`，`z-index=10`，`visibility:visible`，`transform:translateX(0)`；遮罩 `#shade` 矩形 `(0,0,390,844)`、`z-index=8`，位于侧栏之下。`elementFromPoint` 在 `(300,400)/(240,100)/(300,800)` 均返回 `BUTTON#shade`，在 `(220,400)` 返回抽屉 `div.tabs`——层级正确。
- 打开后焦点自动到 `#closeNav`；截图显示全部 9 个导航项、底部分隔线后的“模型设置”和“本地服务离线/策略版本 —”完整可见，无项被截断；右侧背景被遮罩压暗，无布局抖动（doc sw 仍 390）。
- **点击遮罩外部 (300,400)**：抽屉关闭，`aria-expanded=false`、`visibility:hidden`、`transform:translateX(-239.4px)`、activeElement 回到 `#navToggle`。**按 Esc**（capture 阶段）：同样关闭、焦点回 `#navToggle`。
- 抽屉打开时 Tab 走查（12 次）：焦点只在 `#closeNav → #tab-result → BODY(回绕) → #closeNav …` 循环，未跳到背景控件；`aria-expanded` 保持 true。其余非激活 tab 为 roving tabindex `-1`，由 Arrow 键切换（同组件在桌面已实测，见下；抽屉打开态未单独按 Arrow 复测）。

### 4. 桌面键盘 / 焦点 / Tablist

- 初始 Tab 顺序（16 次实测）：`#tab-result → #navToggle → #modePill → #help → #panel-result → #advancedBtn → #dropzone → #swapSamples → 样例×3 → #scenario → #runBtn → BODY → 回到 #tab-result`。`#latestBtn` 离线 disabled 被跳过。
- 除 `#panel-result` 外，其余 12 个停靠点计算样式均为 `outline: solid 3px rgb(59,175,172); outline-offset:3px`；截图 focus_01–04、06 与手机 focus_01–03 均能看到青色焦点环（含紧贴右上角的帮助按钮），未被裁切。
- **Roving tablist 正常**：初始只有 `#tab-result aria-selected=true tabindex=0`，其余 8 个 tab `tabindex=-1`。聚焦 `#tab-result` 后：ArrowDown → 焦点与选中切到 `#tab-trace`，唯一激活面板 `#panel-trace`、`#pageTitle=Agent 过程`；再 ArrowDown → `#tab-report` + `#panel-report` + `分析报告`；ArrowUp 回 `#tab-trace`；再 ArrowDown 到 `#tab-report`。没有卡死或面板错配。
- **F-01**：第 5 个停靠点 `DIV#panel-result`（`tabindex=0`）无任何可见焦点（`outline:none; box-shadow:none`）；`desktop_focus_05.png` 与默认首屏 `desktop_1440x1000_firstscreen.png` **SHA256 完全相同**（`5e134fb5…`），证明该步无像素变化。详见发现部分。
- 手机第 4 次 Tab 同样落到 `#panel-result` 且无环，并触发 scrollY 0→161 的自动滚动，见 F-01。

### 5. 高级设置模态框（桌面 / 手机，真实鼠标点击打开）

- 桌面：`DIALOG#advanced` 原生模态（`dialog:modal`），矩形 `(455,170.6,530,658.7)`，在 1440×1000 内，无溢出；截图显示标题、关闭 X、观测时间、传感器事件 JSON 示例（两行完整）、4 个消融复选项及“预期”说明、“恢复默认/完成”按钮全部可见，背景被压暗虚化，层级清楚，无遮挡。
- 手机：矩形 `(17,84.5,356,674.9)`，在 390×844 内（右边距 17、下边距 84.5），无溢出、`scrollHeight=clientHeight=675` 整框无需滚动；截图显示所有字段与按钮完整可见；JSON placeholder 在 302px 宽度内折成 3 行并以 `}]` 完整结束，无明显截断。
- 焦点：打开后 activeElement 为对话框内“关闭设置”按钮（鼠标打开，`:focus-visible` 不显示环属预期）；随后连按 14 次 Tab，焦点依次为 关闭设置 → 观测时间（两次，datetime-local 原生段）→ 传感器事件 textarea → 4 个复选/标签 → 恢复默认 → 完成 → BODY（原生 dialog 回绕）→ 关闭设置。除回绕瞬间的 BODY 外全部 `insideDialog=true`，未逃逸到背景页；文本域/复选框/按钮键盘焦点显示 3px outline，输入框按 CSS `:focus` 改用边框色+3px 阴影（`ui/index.html:175`）。Esc 后对话框关闭，activeElement 回到触发按钮 `#advancedBtn`。
- 注：模态框 Tab 走查只记录了抓取期前 14 步，未测试日期选择器内部键盘、未做真实读屏测试；未打开“模型设置”面板（不在本任务范围，且捕获后正在被并行修改）。

## 发现（均非 blocker）

### F-01（P2，无障碍/焦点，非阻塞但建议修）：`#panel-result` 可获得键盘焦点却无可见焦点指示；手机端 Tab 到此会突然下滚 161px

- 位置：`ui/index.html:40` `.panel:focus{outline:none}` + `ui/index.html:477` `<div id="panel-result" ... tabindex="0">`。复核时该文件 SHA `bb59451c…`。
- 桌面证据：第 5 次 Tab 后 `activeElement=DIV#panel-result`；计算 `outline:none 3px rgb(23,39,58)`、`boxShadow:none`、`scrollY=0`；`desktop_focus_05.png` 与默认首屏逐字节同哈希（见上）。键盘用户在这里失去“焦点在哪”的反馈。
- 手机证据：第 4 次 Tab（`#help` 之后）后 `activeElement=DIV#panel-result`，`outline:none`；浏览器为显示高 1013px 的整个面板，把 `scrollY` 从 0 自动滚到 **161px**，顶栏和页面标题被滚出视口；截图 [mobile_390x844_focus_04_panel_scrolled.png](gui_screenshot_review_assets/mobile_390x844_focus_04_panel_scrolled.png) 只剩“分析素材”卡片以下内容，且没有任何焦点环。`docScrollW` 仍为 390，纯纵向跳动。
- 影响：只影响键盘/开关控制用户（鼠标、触屏首屏不受影响），不会自动触发 API 或破坏布局，故不列 blocker；但不可见焦点违反 WCAG 2.4.7，是明确的“焦点异常”。
- 修复建议（本次不改源码）：二选一——移除整个大面板的 `tabindex=0`（保留各控件自身可聚焦），或保留面板跳转但加 `:focus-visible` 可见外框/内阴影并给 `#panel-result` 设 `scroll-margin-top`；同时处理 `.panel:focus` 规则，避免把 focus 与 focus-visible 一起清掉。
- 验收：桌面 Tab 走到面板时可见焦点环，或面板不再成为停靠点；手机第 4 次 Tab 不再出现“无环 + 161px 跳动”；重跑 `capture.mjs`/`probe.mjs` 并重新看图；不改变 `desktop_focus_05` 与首屏同哈希的现象。

### F-02（P3，触控舒适度，非阻塞）：两个文字按钮的点击目标偏小

- `#swapSamples`“换一组”实测 55×19.2px（桌面/手机同高），移动端 `#help` 仅 17×25px；另 `#advancedBtn` 75×28.8、`#modePill` 105×28.8、`#navToggle` 32×32。均完整可见、图标/文案未被裁切、中心点命中自身且焦点环可见；按 WCAG 2.5.8 最小 24×24 触控目标，仅 `换一组` 的高度与手机帮助的宽度不达标，触屏可能难点准。非 blocker，可后续给文字按钮加内边距/透明外扩热区（不改动文案与布局）。

### F-03（信息，非阻塞）：既有 mobile smoke 的 `inner` 非空来自负 margin 与读屏隐藏节点，不是真实溢出/截断

- `scripts/gui_mobile_smoke.mjs` 的 `inner` 输出 `DIV.:359>253` 精确对应 `.page-head > div`：其矩形宽 253（x=13..266），但 `#pageSub` 应用了 `margin-right:-106px`（`ui/index.html:343`，≤760px 断点），p 盒宽 359（x=13..372），故父容器 `scrollWidth=359`。实际文字 Range 仅一条：x=13→273（y=125.3→142.3）；`#latestBtn` 矩形 x=278→377（y=85.5→118.5），**横向/纵向均不重叠，`textOverlapsLatestButton=false`**；`docScrollW=390`；截图可见副标题一行完整。另一个 `SPAN.visually-hidden:70>1` 是标准读屏隐藏文本（`aria-live` 提示），有意裁到 1px。
- 结论：现有 smoke 的 `inner` 检测对此页有 2 类假阳性，不应据此判移动端溢出。唯一风险是负 margin 使副标题仅用 5px 横向余量“借用”按钮走行外的空间，未来更窄视口/字体放大/文案变长可能相碰，属于维护脆弱点；本次 390 下未见异常。可后续改为正常换行/独立行，或让 smoke 忽略 `.visually-hidden` 与 `overflow-x:visible` 的负 margin 装饰溢出。

## 未覆盖 / 边界（不要外推）

- 只实测 **Edge 159 headless（Chromium）** 的 **1440×1000** 与 **390×844** 两个视口、dpr=1；未测 320/360/768/1920、横屏、浏览器缩放或 200% 文字放大，未测 Firefox/Safari，也未用真实手机/触屏手势。
- 截图是 `file://` **离线演示模式**（不启服务、不调模型）：顶栏“离线演示模式”、左侧“本地服务离线/策略版本 —”、结果卡“离线模式仅展示固定样例，无法识别上传内容”和置灰的“最近分析”是该模式下的预期表现，不是视觉缺陷；**未覆盖在线服务态、上传预览态、分析进行中/错误/413 Banner、报告/事件/试剂登记/模型设置等其它面板的实际内容与响应式布局**（仅通过方向键验证了 tab 切换标题/面板挂载，通过抽屉截图确认导航项可见）。实际模型输出的长文本、表格、图片与极小屏幕不在本次“首屏”范围。
- 未做完整读屏（NVDA/JAWS/VoiceOver）或完整 WCAG 审计；F-01 的“不可见”来自计算样式 + 截图像素证据，不依赖读屏；模态框/抽屉焦点走查为合成 CDP 键盘事件。
- 捕获后 `ui/index.html` 已被并行的 settings override 修复改动（`+4/-1`，仅设置页与设置脚本）；最终是否合入、合入后设置面板的布局/焦点未审。本报告所有通过项对应 **SHA `bb59451c…`**，不是之后的工作区版本。

## 复现（不改源码；约 20–30 秒）

```powershell
$node='C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 1) 既有移动端冒烟（只输出度量，不写仓库）
& $node scripts\gui_mobile_smoke.mjs
# 2) 独立截图 + 焦点/抽屉/对话框（Edge headless CDP；输出至 reports/fusion/gui_screenshot_review_assets）
& $node reports\fusion\gui_screenshot_review_assets\capture.mjs
& $node reports\fusion\gui_screenshot_review_assets\probe.mjs
```

> 复跑会覆盖 `gui_screenshot_review_assets/` 中同名输出；若 `ui/index.html` 已变，请先记录新 SHA 并与本报告区分。`scripts/labscope_visual_smoke.mjs` 写死覆盖 `reports/fusion/labscope_*_20261218.png` 与 `labscope_visual_smoke.json`，本次未运行它以避免改动旧跟踪文件；抓取脚本采用同样的 `Emulation.setDeviceMetricsOverride + Page.captureScreenshot` 路径并额外输出度量。本报告不声称运行了该脚本。

## 后续可接活清单

### 由本次审查产生（均独立、默认不碰 blind_v1）

1. **修 F-01 焦点缺陷**：`ui/index.html` 的 `.panel:focus` / `#panel-result tabindex`（联动 lead 正在改的 settings override 提交，避免同文件冲突）；补 `test_gui.py` 断言仅作辅助；验收以真实 Edge 的 Tab 走查截图 + `probe_metrics.json` 为准（桌面/手机两视口）。
2. **把带截图的视觉回归正式化**：目前 `scripts/gui_mobile_smoke.mjs` 只有数字且 `inner` 有 F-03 假阳性，`labscope_visual_smoke.mjs` 只出首屏且写死覆盖跟踪路径；可将已归档的 `capture.mjs/probe.mjs` 提炼为 `scripts/gui_visual_review.mjs`（输出目录可配置、忽略 `.visually-hidden`/负 margin 误报、覆盖 1440/390 + 焦点/抽屉/对话框、保存 metrics），可选接入慢测/手工验收。
3. **触控目标小优化（F-02）**：给 `#swapSamples`、移动端 `#help` 增加内边距/热区至少 24×24（最好 44×44），不改文案与布局；补一张手机截图即可验证。
4. **在线/动态态视觉补拍**：启动隔离本地 Flask 服务（只查 `/api/status`、不触模型），补拍 online 顶栏/状态、上传选中/超限错误/分析 busy 的桌面+手机截图；只在另行授权且有安全测试素材时测结果报告长内容。验收：截图 + 无横向溢出 + 不调真实模型 API。
5. **收尾 F-03 的布局负 margin**：把手机副标题从 `margin-right:-106px` 改为正常流式换行/独立行并重看 390 截图，让既有 mobile smoke `inner` 归零（非阻塞，可随 UI 小改一起做）。

### 共享任务板当前 `ready=true`（供认领；与本 UI 审查独立）

- `task-1` 人工复核 blind_v2 的 25 条硬分歧（需人类 reviewer；授权仍 pending 不得冻结/当盲测结果）
- `task-2` 人工复核临时 no 前 10 漏报候选（需人类 reviewer；同上限制）
- `task-7` 在支持文件 symlink 的环境复验 frame 边界（需 Linux/macOS 或有符号链接权限的 Windows；只写复验报告）

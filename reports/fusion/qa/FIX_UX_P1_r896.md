# FIX_UX_P1_r896 — UX-01 / UX-02 / UX-03 前端修复

- 执行：`audit-ui-1`（改前只读审计过 ui/index.html 1–1525；本轮按 lead 新任务改 UI + tests，未 commit/未重启服务/未删数据/未打印 key）
- 时间：2026-12-21 23:16 +08:00
- 改动文件：`ui/index.html`；新增 `tests/test_ux_p1_r896.py`；更新两个旧测试的“首屏 DOM 顺序”断言：`tests/test_ux_frontdoor_r877.py`、`tests/test_gui_ai_transparency_r810.py`
- 未碰：`src/*`、`app/server.py`、`.env`、数据。临时浏览器文件只在 `D:\XHHinfo\tmp`。
- 交付：本报告 + `reports/fusion/qa/fix_ux_p1_r896_pytest.txt`；新测试第一次运行 **8 failed**（改前），改后 **8 passed**。

## 1. 改了什么

### UX-01 手机顶栏塌陷 / 横向滚动
- `@media (max-width:640px)`：`.topbar .page-name{display:none}`；`.topbar`、`.topbar>*`、`.top-actions` 加 `min-width:0`；`#modePill{flex:none}`。
- `#costPill` 在 ≤640 固定 **94px**（保留原 a11y 几何断言：modePill 仍 x=224/w=105 at 390）并 `overflow:hidden`；新增 `<span id="costPillText" class="pill-text">`，窄屏由 `renderCostPill` 只显示 `本次 $X`（`r892UsdShort`：0→`$0`，<0.01→`<$0.01`，其余 2 位），完整 `本次 est. … · 累计 est. …` 在 title 和桌面文本里保留；未知费用次数也写进 title，不静默丢。
- `node --check`（内联脚本抽取）exit 0。

### UX-02 首屏被 5 层提醒占满
- `#startGuide` 初始 `class="collapsed"`；`uxStartCollapsed()` 默认 **true**（localStorage 无值/读不了也折叠，只有显式 `0` 才展开）。
- `#startCollapse` 去掉 `hidden`，始终可点；加 `aria-controls="startGuideSteps"` / `aria-expanded`；步骤 `<ol id="startGuideSteps">`。`renderStartGuide` 不再 `collapse.hidden = !configured`，改 `collapse.hidden = false` + `box.classList.toggle('collapsed', uxStartCollapsed())`（同时修掉“已配置→未配置时折叠后无展开按钮”的旧路径）。展开后仍保留三个按钮（含 `startUseRecommended`）。
- 折叠态只留主 CTA `#startGoSettings`（CSS 隐藏 `.ux-start-actions` 里非 `#startGoSettings` 的按钮）；标题改为 `三步开始<span class="ux-start-pointer">：接入模型 → 选素材 → 开始分析</span>`，折叠时隐藏 pointer，一行标题。折叠 padding/status/actions 收紧。
- `renderMockBanner`：首屏不再叠第二条同义黄条（`box.hidden = true`）；startGuide 的 `#uxStartStatus` 仍显示“没配模型只会出演示结果，不是真实识别”，`#honestyBar` 仍有 NO-GO 一句，保留警示不静默。`#mockBanner` 元素/文案仍在 DOM（旧测试/将来复用）。
- `renderLocalWeightsNotice` 改成 `<details><summary>…（点开看影响与处理）</summary><div class="local-weights-detail">…</div></details>`，`#localWeightsNotice` 样式压小；默认折叠，点开仍能看到“本地权重缺失，已静默跳过本地 YOLO (仅 VLM)”原文。
- DOM 顺序把 `#aiVisionGuide` 从 duty 之前移到 `#results` 之后（把长引导降到结果之后）；旧顺序断言同步改为 `startGuide < honestyBar < mockBanner < dutyCockpit < source < aiVisionGuide`。`aiVisionGuide < dutyCockpit < source` 的旧断言删除/改写为新 UX 约定。
- **≤640 用 grid `order`** 把 `#dutyCockpit`、`#aiVisionGuide` 排到 `#results` 之后（桌面保持原顺序）；这样 360/390 首屏先出现上传区。
  - 说明：这是纯 CSS 视觉顺序调整，手机视觉顺序与 DOM 顺序在 duty/ai 两块不同（读屏/键盘仍按 DOM）。为赶时限没有改 HTML 顺序；如后续要求严格一致，可把 duty/ai 的 HTML 块也后移（测试同步）。
- 用 Headless Edge CDP 实测（file://，把 `state.live=true` 注入 mock backend + renderCostPill 0 数据）：

| 视口 | scrollWidth / innerWidth | dropzone top | 选择文件按钮 top-bottom | 可见 |
|---|---:|---:|---:|---|
| 1440×900 | 1440 / 1440 | 720.6 | 862.6–896.6 | 是 |
| 390×844 | 390 / 390 | 514.7 | 676.7–712.7 | 是 |
| 360×800 | 360 / 360 | 569.0 | 729.1–765.1 | 是 |

- 390/360 各切完 12 个 tab 后 `scrollWidth == innerWidth`（390/390、360/360），`.page-name` display:none，`#costPill` 94px，`#modePill` 未被压窄；文字不竖排。截图：`D:\XHHinfo\tmp\ux_p1_1440_first.png`、`ux_p1_390_first.png`、`ux_p1_360_first.png`。

### UX-03 两套模型配置入口
- 新增 `openRecommendedProfile(key)`：`selectTab(settings)` → `openProfileForm(null)` → 设 `profilePreset` → `applyProfilePreset()` → 预填 `profileName`（label 新增：Kimi K3.1 Pro / CommandCode DeepSeek V4.1 Flash / 智谱 GLM-4V-Flash / OpenAI GPT-4o mini / Anthropic Claude / 本机 Ollama）→ 提示 → 滚到 `profileFormWrap` → focus `profileApiKey`。
- `goModelSettings('commandcode')` 不再走旧 `applyAiPreset`，直接 `openRecommendedProfile`；`goModelSettings()`（无预设，“去配置模型”）→ `selectTab(settings)` + `openProfileForm(null)` + focus `profileName`。`applyAiPreset(key)`（AI 指引的 data-ai-preset 按钮）也改为 `closeAiGuide(); openRecommendedProfile(key)`，不再填旧单模型表单。
- 旧单模型配置（`#setProvider` … `#envKv`/`#settingsMsg`）整块包进 `<details class="legacy-settings" id="legacySettings">`，summary=`高级兼容：旧单模型配置（环境变量 / llm_config.json）`，默认折叠；所有旧 ID 保留。
- 多模型卡 `#profilesBox` 顶部新增 `#profilesCurrent`（role=status aria-live）：`renderProfilesCurrent()` 根据 `state.settings.has_api_key`/`model`/`key_source` 和 `r892.profiles` 中第一个 `enabled && usable && tasks.risk` 的档案，显示“当前生效（优先）… 来源：模型设置 / settings（Key：环境变量/本机配置文件）”或“模型档案（风险分析）”，都没有则“只走模拟模式”；`renderProfiles()` 和 `renderSettings()` 后都调用。state 新增 `settings:null`。
- 长“调度候选顺序”黄框改成 `<details class="r892-warnbox"><summary>调度候选顺序与用途（点开看）</summary>…</details>` 默认折叠；README 式说明“统筹调度 AI …暂无消费端”与另一处“用于反馈→prompt 提案、路由兜底等”的冲突文案统一为“预留用途，当前无消费端”；识别模型 hint 改成“用于模型评测的 bbox56”。
- 设置页顶部 hint 改为“主路径：在下方「多模型 / API Key 管理」…旧单模型配置已折叠到页面底部「高级兼容」”。（旧 `applyAiPresetFields`/`pendingAiPreset` 保留不删，供旧代码/测试兼容。）

## 2. 测试

- 新 `tests/test_ux_p1_r896.py`：8 条。改前（未动 ui）运行 **8 failed in 0.45s**；改后 **8 passed in 0.88s**。
  - UX-01：CSS 媒体块、costPill 紧凑文本（Node 抽 `r892Usd`/`r892UsdShort`/`renderCostPill` + DOM 桩）、costPillText span。
  - UX-02：初始 collapsed、始终可见的 toggle/aria、非主 CTA 隐藏、`uxStartCollapsed` 默认 true（Node localStorage 桩）、mockBanner 隐藏、DOM 顺序 source < aiVisionGuide、details 文案、权重 notice details。
  - UX-03：goModelSettings/applyAiPreset 不再走旧表单、openRecommendedProfile 调用、legacySettings details+summary+旧 ID、profilesCurrent 函数在 renderProfiles/renderSettings 都调用、Node 三种来源文案（settings 有 key / 档案有 key / 无可用）、说明折叠与“无消费端”文案一致。
- 关键集合（新测试 + 2 个被改旧测试 + test_ui_wave2_r892 + test_ui_logic_fixes_r896 + test_gui_a11y）：**56 passed in 14.82s**。
- 所有引用 `ui/index.html` 的测试文件全集（`Get-ChildItem tests/test_*.py` + 内容匹配 `index.html`，共 **28 文件**，含新测试）：**390 passed, 2 skipped in 52.92s**（exit 0；原始输出 `reports/fusion/qa/fix_ux_p1_r896_pytest.txt`）。注：加 `--basetemp=D:\XHHinfo\tmp\pytest_ux_p1`（C: 临时目录之前满过）。
- 其余 6 个 GUI 相关文件（test_gui / controls / high_risk_ppe / model_accuracy / refresh / ui_click）：**92 passed in 11.81s**。
- `node --check` 抽出的 `<script>`：exit 0。
- 说明：上轮所说的“27 文件 394 passed/2 skipped”的清单没有逐项拿到；本轮跑的是“所有引用 index.html 的 28 文件”+“其余 6 个 GUI 文件”，全部通过。未跑全仓。

## 3. 已知取舍 / 未覆盖
1. 手机 `<640` 的 duty/ai 用 CSS `order` 后移（不改 DOM）。桌面顺序不变，DOM 顺序测试仍通过。若必须读屏与视觉顺序严格一致，需把 #dutyCockpit / #aiVisionGuide 的 HTML 块也移到 #results 之后并同步旧测试。
2. 首屏 1440×900 的“选择文件”按钮在 896.6px，只比 900 高 3.4px 余量；若再全球加一行 banner/字体放大，可能重新掉出首屏。建议后续用固定 900 回归（已在报告中记录测量，但未把 Edge 测量写成 pytest；pytest 目前是静态+Node 桩，test_gui_a11y 的 CDP 测的是 topbar 不是 dropzone 首屏）。
3. 没有真起 Flask/GUI；file:// 静态 + 注入 state.live/ mock backend 测首屏。没有真实点击“用推荐模型”的浏览器自动化；静态+Node 桩断言了函数链与渲染分支，openRecommendedProfile 没有 Node 行为桩（需要大量 selectTab/openProfileForm 依赖）。
4. `applyAiPresetFields` / `pendingAiPreset` 仍保留（未清死代码）；`AI_PRESETS` 仍在但不再驱动 UI 预填。
5. 未改 `renderCostPill` 的桌面长文案（原样保留）；手机 done through matchMedia；窗口从窄拉宽需等下一次 15s cost 刷新才会换回长文本（可后续监听 resize）。
6. 未碰 UX-04/06（ui4 已修），未碰任何后端/安全/准确率。

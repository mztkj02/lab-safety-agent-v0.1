# UX 前门 r877 — 首屏「三步开始」/ 诚实边界 / 演示模式黄条 / 人话错误 / 整改建议 / 简单·专家

> 负责：`ux-frontdoor-r877`（UX/人性大改第一波）。日期：2026-12-21。
> 范围：`ui/index.html`、`app/server.py`（本波独占）；新增 `tests/test_ux_frontdoor_r877.py` 与 4 个 QA 产物；**未 commit**。
> 文案来源：`configs/ux_copy_r875.json`（ux-content-r875 落盘，27.6KB，7 类人话卡 / 12 条失效场景 / 12 个错误 / 4 档模型 / honesty / onboarding）。
> 结论：**P0-1～P0-5 + P1-6～P1-8 全部落地**；指定测试集 **238 passed, 2 skipped**；Edge headless 真浏览器 1440×900 + 390×844 **57/57 项通过**（10 张截图）。

---

## 1. 做了什么（逐条对账）

| 条目 | 状态 | 落点（实现） | 证据 |
| --- | --- | --- | --- |
| **P0-1 首屏「3步开始」** | ✅ | `#startGuide` 位于 `#panel-result` 最顶部（`#aiVisionGuide` 之前）：① 接入视觉模型（选服务商→填 Key→测试连接→保存）→ ② 选样例/传图 → ③ 开始分析；按钮「去配置模型」`#startGoSettings`、「用推荐模型（CommandCode DeepSeek V4.1 Flash）直接去填」`#startUseRecommended`（预填 provider/base_url/model）、「看接入指引 / 测试连接」`#startOpenAiGuide`。`renderStartGuide()` 按 `/api/status` 的 `backend.mode` 切换：api → 绿色「✓ 已接入：`<model>`」+「收起三步 / 展开三步」；mock → 琥珀提示「还没接入视觉模型…只会出演示结果」。折叠状态写 `localStorage['labscope.uxStartCollapsed']`，刷新保持。 | 浏览器：`d_start_guide_visible`、`d_start_steps_3`、`d_recommended_preset_filled`、`d_configured_status_api`、`d_configured_collapses_steps`、`d_configured_expand_btn_still_visible`、`d_configured_collapse_survives_reload` 等 10 项；截图 `1440_start.png` / `1440_configured_collapsed.png` |
| **P0-2 mock 大横幅** | ✅ | `#mockBanner`（黄条、左侧 5px 深黄边）紧随 `#honestyBar` 之后，`renderMockBanner()` 在 `live && backend.mode !== 'api'` 时显示：「**演示模式（未配置 API Key）：下面结果是模拟的，不是真实识别。** → 去配置模型」。结果区旧 `#demoNotice` 文案同步改成「演示模式（未配置 API Key）：这些结果是模拟的，不是真实识别，别写进报告。」；`#resultBanner` 的 mock 警示保留。api 模式下黄条自动隐藏。 | 浏览器：`d_mock_banner_visible`、`d_mock_banner_after_report`、`d_configured_mock_banner_hidden`、`m_mock_banner_visible`；截图 `1440_start.png`、`390_first.png` |
| **P0-3 人话错误** | ✅ | **服务端**（`app/server.py`）：新增 `llm_error_code()` / `error_payload()`（模块级，读 `configs/ux_copy_r875.json:errors` + 5 条本地码 `missing_key / key_change_guard / bad_request / busy / internal`）；`/api/settings`、`/api/settings/test`、`/api/analyze` 的失败响应在**保持旧 `error` 字符串不变**（`test_gui.py:222/436` 等旧断言零改动）的前提下，追加 `error_code`、`error_hint{label,reason,action,code,detail,status}`。HTTPError 401/402/403/404/429/529 按状态码归类；`URLError`/超时/JSON 解析失败按文本归类。`/api/analyze` 未预期异常：`logger.exception()` 保留完整 traceback 到 `labsafety.server` 日志，响应只给「分析失败：内部错误，已记入本地日志」+ 中文 hint，**英文异常类名/消息不下发**。**界面**：`api()` 把 `error_code/error_hint` 挂到 Error；`humanErrorHtml()` 渲染「**label：reason** / 怎么办：action」；`saveSettings`、`loadSettings`、`runAnalysis` 三个入口全部接入；英文原文只留在专家模式折叠的「技术细节」里。 | `tests/test_ux_frontdoor_r877.py` 7 项服务端用例（空 Key / 401 / 429 / 网络 / Key 换地址守卫 / analyze 内部异常 + 日志 / Key 不回显）；浏览器：`d_error_human_readable`、`d_error_no_traceback`、`d_error_map_*` 6 项、`m_error_human_readable`；截图 `1440_error.png`、`390_error.png` |
| **P0-4 诚实边界 + 已知失效场景** | ✅ | `#honestyBar`：徽标「研究原型 · 独立验收未通过（NO-GO）」+「结果仅供参考，不得替代正式安全评估；重大风险一律以人工复核为准。」+ `<details id="honestyMore">`「它什么时候会不准（点开看实测依据）」，列出 **6 条带数字**的失效场景（密集货架 47px/32-71、反光 AP50 0.1873、遮挡 14 个 uncertain、低清 Kimi 0.4044→GT v2 0.3984、快动作 1.02 FPS、演示模式）+ 「必须停下来找人」4 条。数据来自 `UX_COPY.failure_modes`。 | 浏览器：`d_honesty_visible`、`d_honesty_expandable`、`d_failure_modes_have_numbers`(6/6)、`d_must_stop_lines`、`m_honesty_expandable`；截图 `1440_honesty.png`、`390_honesty.png` |
| **P0-5 结果卡人话 + 整改建议** | ✅ | `renderRisk()`：中文名改取 `UX_COPY.risk_types[*].name`（`RISK_LABELS` 补上缺失的 `packaging_damage` / `container_bulging`，其余场景仍走原表）；标题下加「**是什么：**one_liner」+ 绿色「**整改建议 · 复核级别**」有序列表（`fixes.slice(0,4)`，每类 4 条）；**原有证据 / 建议 / 位置 / 不确定性 / 英文 risk_type 枚举 / 规则与案例依据 / shelf 审计** 全部保留。 | 浏览器：`d_risk_chinese_name`（易燃物靠近热源）、`d_risk_one_liner`、`d_risk_fixes_2_to_4`、`d_evidence_kept`；截图 `1440_result_simple.png` / `1440_result_expert.png`；静态断言见新测试 |
| **P1-6 简单 / 专家模式** | ✅ | 首屏右上 `#uxModeToggle`（`aria-pressed`，文案「切到专家模式 / 切到简单模式」）+ `#uxModeLabel`；**默认简单**，写 `localStorage['labscope.uxMode']`（`expert`/`simple`），`boot()` 读取并恢复。简单模式 `body.ux-simple .expert-only{display:none!important}` 隐藏：系统把握（置信度数值）、规则与案例依据、shelf 审计、`#resultTechnical`（技术详情/证据账本）等；专家模式全部展开。 | 浏览器：`d_default_simple_mode`、`d_simple_hides_technical`、`d_expert_toggle`、`d_expert_persisted`、`d_expert_shows_technical`、`m_simple_expert_persisted`、`m_toggle_back_to_simple` |
| **P1-7 测试连接显眼** | ✅ | 模型设置里 `#testSettings` 改为 `.primary`「**测试连接（先测再保存）**」并排在保存前；下方 `#testHint` 说明「先测再保存、测通只代表接口连通」。接入指引 `#aiGuide` 底部新增「去测试连接」`#aiGuideTest` → 关弹窗、切到模型设置并触发一次测试；预设行新增「预填 Anthropic Claude」`data-ai-preset="anthropic"`（服务端 `/api/settings/test` 的 Messages 协议分支原已存在，r873 测试覆盖；本次补 UI 入口与文案）。 | 浏览器：`d_test_button_primary`、`m_test_button_reachable`（390 下 ≥44 高、不出界）、`d_recommended_preset_filled`；静态断言 `test_test_connection_is_primary_and_reachable_from_guide` |
| **P1-8 模型推荐三档** | ✅ | 模型设置顶部 `#modelRecBox`：4 张卡（省钱 qwen2.5vl:3b / glm-4v-flash、推荐 DeepSeek V4.1 Flash、最强 Kimi K3.1 Pro），展示 探索性 AP50、费用、适合场景；底部琥珀提示「以上准确率仅供参考…0.40 左右，离 90% 硬线很远…」。由 `renderModelRecCards()` 从 `UX_COPY.model_recommendations` 渲染。 | 浏览器：`d_modelrec_cards`(4)、`d_modelrec_tiers`、`d_modelrec_caveat`；截图 `1440_settings.png` |

**附带**：`#uxStartStatus` 也作离线提示（`live=false` → 「离线演示：连不上本机服务…」）；`#honestyBar` 在离线演示（file://）时也正常渲染（`UX_COPY` 内嵌进主 `<script>`，不依赖网络）。

---

## 2. 文案数据怎么来的（单一来源 + 可重生成）

- 唯一文案源：`configs/ux_copy_r875.json`（未改）。
- `ui/index.html` 主 `<script>` 里内嵌 `const UX_COPY = {...}`（约 8.3KB 紧凑快照：7 类风险卡 name/one_liner/fixes[:4]/复核级别、6 条失效场景、honesty、errors 12+5、4 档模型 + caveat/verdict、onboarding、severity/status labels）。
  **内嵌而不是 fetch**：首屏在 `file://` / 后端断开时也必须能显示诚实边界与人话错误。
- 生成/同步脚本：`reports/fusion/qa/ui_frontdoor_r877_embed_ux.py`（**幂等**，改完 ux_copy 后重跑即可）。它会把字符串里的 ASCII `()` `{}` 换成全角，保证 `tests/test_gui.py::test_gui_script_has_balanced_braces` 的朴素括号计数仍平衡。
- `tests/test_ux_frontdoor_r877.py::test_ux_copy_snapshot_covers_risk_types_errors_and_model_tiers` 校验快照与 JSON 同集合同文案（抽查 honesty / verdict 等硬文案）。

---

## 3. 测试

```
.venv\Scripts\python.exe -m pytest -q tests/test_gui.py tests/test_gui_a11y.py \
  tests/test_gui_ai_transparency_r810.py tests/test_gui_controls_r855.py \
  tests/test_gui_high_risk_ppe_r773.py tests/test_gui_model_accuracy_r816.py \
  tests/test_gui_refresh_r838.py tests/test_server_api.py tests/test_gateway_wiring_r825.py \
  tests/test_cleanroom_r864.py tests/test_anthropic_support_r873.py \
  tests/test_prompt_presets_r868.py tests/test_ui_click_fixes_r866.py \
  tests/test_ux_frontdoor_r877.py
→ 238 passed, 2 skipped（最终版复跑 40.62s；含新增 15 例 r877 用例）
```

- 新增 `tests/test_ux_frontdoor_r877.py`：**15 passed**（服务端人话错误 6 项 + 界面静态 9 项）。
- **改了一条旧测试的探针**：`tests/test_gui_a11y.py::test_dom_keyboard_focus_and_touch_targets` 的 `readGeometry()`。
  原因：首屏新增「三步开始 / 诚实边界」约 355px 后，1440×1000 视口下「换一组」`#swapSamples` 落到折叠线以下（实测 y≈1323），`document.elementFromPoint` 在视口外恒为 `null` → 原「热区命中自身」断言失败。
  修法：**不改任何断言**，只在探针里把 `#swapSamples` `scrollIntoView({block:'center'})` 后重测它的 rect 与 5 点命中（同坐标系同步重测 `#sampleGrid`），`scrollY` 仍返回滚动前的值（0）。「触控热区必须命中自身」的意图不变；布局断言（热区 ≥44×32、不压样例网格）在同一滚动坐标系下继续成立。
- 旧断言未改：`/api/settings/test` 的 `error` 文案保持原样（`test_gui.py:222/436` 的精确相等仍通过）。

## 4. 真浏览器走查（Edge headless + CDP）

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File reports\fusion\qa\ui_frontdoor_r877_build_temp.ps1
# 在隔离副本 D:\XHHinfo\tmp\r877_frontdoor\root（.env 清空 Key、无 llm_config → mock）
cd D:\XHHinfo\tmp\r877_frontdoor\root
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe src\main.py serve --port 8139
# 另开窗口：
node reports\fusion\qa\ui_frontdoor_r877_verify.mjs
```

- **57 checks / 0 failed**；`Edge 159.0.4402.55`；`page_errors=0`、`console_errors=0`（仅 2 条预期噪声：故意空 Key 点测试连接触发的 400 网络日志）。
- 视口：**1440×900** 与 **390×844**；覆盖：首屏三块、mock 黄条、示范错误提示（空 Key 真点「测试连接」→ 服务端 400 → 中文「原因+怎么办」）、样例 `flammable_01` 真跑一次 mock 分析（7~10s）→ 中文名 + 是什么 + 4 条整改建议、简单/专家切换（含 `localStorage` 持久化、刷新后保持）、错误码映射 11 个（401/403/402/404/429/timeout/network/json_parse/missing_key/key_change_guard/internal）、手机端无横向溢出、手机端热区、**已配置（api）模式**（隔离副本写一份占位 Key 的 `llm_config.json`，不发起模型请求）→「✓ 已接入：deepseek/deepseek-v4.1-flash」+ 折叠/展开/刷新保持。
- 证据：`reports/fusion/qa/UI_FRONTDOOR_r877.json`（57 项逐条 + 截图清单）。

**截图（`reports/fusion/qa/ui_frontdoor_r877_shots/`，10 张）**

| 文件 | 内容 |
| --- | --- |
| `1440_start.png` | 首屏：三步开始 + 诚实边界 + 演示模式黄条 + 视觉模型引导卡 |
| `1440_honesty.png` | 展开「它什么时候会不准」：6 条失效场景带实测数字 |
| `1440_settings.png` | 模型设置：三档推荐卡 + 准确率仅供参考 + 预填的 DeepSeek V4.1 Flash |
| `1440_error.png` | 空 Key 点测试连接 → 中文「还没填密钥：… / 怎么办：…」+ 技术细节折叠 |
| `1440_result_simple.png` | 简单模式结果卡：中文名「易燃物靠近热源」+ 是什么 + 4 条整改建议；无置信度/规则账本 |
| `1440_result_expert.png` | 专家模式：同一张卡显示「系统把握 45% · 上报：…」+ 规则与案例依据 + 技术详情 |
| `1440_configured_collapsed.png` | 已配置 api 模式：绿「✓ 已接入：deepseek/deepseek-v4.1-flash」+「展开三步」仍在头部可点 |
| `390_first.png` | 手机 390 首屏（无横向溢出，步骤纵向堆叠） |
| `390_honesty.png` | 手机展开失效场景 |
| `390_error.png` | 手机端测试连接人话报错 |

## 5. 改了哪些文件

| 文件 | 变更 |
| --- | --- |
| `ui/index.html` | +约 670 行：CSS（首屏前门/黄条/建议卡/推荐卡/`ux-simple` 规则）、`#startGuide` / `#honestyBar` / `#mockBanner`、`#uxModeToggle`、`#modelRecBox`、`#aiGuideTest`、`#testSettings` 改主按钮、RISK_LABELS 补 2 类、内嵌 `UX_COPY`、`ux*` 函数族（`applyUxMode/renderStartGuide/renderMockBanner/renderHonesty/renderModelRecCards/humanErrorHtml/uxErrorParts/…`）、`api()` 带 `error_code/error_hint`、`renderRisk` 人话块 + `expert-only`、renderEnv/bindEvents/boot 接线 |
| `app/server.py` | +约 150 行（仅追加）：`logging`、`_EXTRA_ERROR_HINTS`、`_ux_error_hints()`、`llm_error_code()`、`error_payload()`；`/api/settings`、`/api/settings/test`、`/api/analyze` 的错误响应追加 `error_code/error_hint`（旧 `error` 原样）；异常写 `labsafety.server` 日志 |
| `tests/test_ux_frontdoor_r877.py` | 新增，15 用例 |
| `tests/test_gui_a11y.py` | 仅探针 `readGeometry()` 增加「换一组滚入视口再量命中」；断言未改 |
| `reports/fusion/qa/UX_FRONTDOOR_r877.md` | 本报告 |
| `reports/fusion/qa/UI_FRONTDOOR_r877.json` | 57 项走查证据 |
| `reports/fusion/qa/ui_frontdoor_r877_verify.mjs` | 浏览器走查脚本 |
| `reports/fusion/qa/ui_frontdoor_r877_build_temp.ps1` | 隔离副本构建脚本（只写 `D:\XHHinfo\tmp\r877_frontdoor`，不碰真实 reports/configs/memory） |
| `reports/fusion/qa/ui_frontdoor_r877_embed_ux.py` | ux_copy → UX_COPY 快照生成/写回（幂等） |
| `reports/fusion/qa/ui_frontdoor_r877_shots/*.png` | 10 张截图 |

## 6. 已知局限 / 留给下一波

- **简单模式没有隐藏全部技术物件**：`renderSensorFusion`（传感器融合表）与 `renderTracking`（视频跟踪表，含置信度列）在简单模式下仍显示——它们是本次分析的补充证据，不是「融合权重/hash/证据账本」；融合权重（`modelRef` 弹窗）、准确率表、提示词模板等本来就在专家向弹窗/页面里。若产品要求「简单模式一律不见数字」，可给这两块加 `expert-only`（一行 CSS/模板改动）。
- **UX_COPY 是静态快照**：改 `ux_copy_r875.json` 后必须重跑 `ui_frontdoor_r877_embed_ux.py`；`test_ux_copy_snapshot_*` 会因集合/硬文案不一致而失败，提醒同步。
- **错误码归类是启发式**：`llm_error_code()` 先看 HTTP 状态码，再看中文消息特征（"API Key"、超时、JSON 等）；上游若把额度不足包成 400 且消息里没有「额度/余额」，会落到 `internal`（界面仍显示原因原文+通用建议）。
- **`error_hint.detail`**：401/403 等只放 `HTTP <code> <reason>`；analyze 内部异常**不放**异常类名/消息（只进日志）。专家模式「技术细节」在 analyze 失败时只显示中文 error。
- **未处理**：`/api/feedback`、`/api/inventory`、事件复核等其它写接口的报错仍是原文（本波范围只要求 测试连接 / 分析 / 保存）。
- **未 commit**（按 lead 要求）；真实仓库的 `reports/sessions`、`reports/uploads` 未被本波写入（浏览器走查全在隔离副本，临时探测产生的 4 组已删）。

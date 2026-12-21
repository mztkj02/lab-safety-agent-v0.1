# UX_REAUDIT_r894 — 61 张实拍的 UX 复审（只读，未改代码）

- 执行：`ux-reaudit-r894`（lead 派活）；工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。
- 复审时间：2026-12-21 21:15–21:50 Asia/Shanghai。**只新增本文件与 `ux_reaudit_r894_findings.json`**，未改代码、未改他人报告、未 commit、未删文件、未读/打印任何 Key。
- 输入：`reports/fusion/qa/ux_reaudit_r894_shots/` 共 **61 张 PNG**，文件 mtime **2026-12-21 20:33:14–20:42:31**。分辨率：**51 张 1440×900、9 张 390×844、1 张 360×800**（用 PIL 逐张核过尺寸）。逐张记录见 §4。
- 对照快照（读图当日）：`ui/index.html` 400,312 B，sha256 `67b1d5d27f3e6a63b8db3f829c3599b0af0da1e0d8dc06f73b1e690a3c485ed2`（mtime 20:42:24）；`app/server.py` 325,542 B，sha256 `69e99d79af253b5bd18aa0be3b3af0bcf863c4ac748895475ec97d05ddac2aaa`（mtime 20:42:36）。`ui/index.html` 的哈希与 `PROFILES_WIRING_r893.md` §6 记录一致，即截图之后没有再改到本文件；`app/server.py` 哈希与 r893 报告不同（之后有别的线改过，本轮只读未改）。
- 方法：① 用 `read_image` 逐张打开 61 张，记画面与异常（不只看文件名的“应该是什么”）；② 把候选问题对照**当前** `ui/index.html` / `app/server.py`（以及出异常文案的 `src/agents.py`）源码逐行核对，确认是否仍在；③ 只在“截图有现象 + 当前代码能对上”时判 `仍存在`；仅截图、代码对不上则判 `待验证`。**没有启动服务器、没有新拍浏览器照片、没有跑测试**（本任务只写报告）；所有 `仍存在` 是“截图 + 当前源码路径”的静态结论。
- 结论：**P0 = 0，P1 = 6，P2 = 8，共 14 条。**未发现“流程走不通 / 误导用户做错安全决定 / 数据或隐私泄漏”的截图证据；不编 P0。6 条 P1 都直接影响“我该信哪句话 / 我点了以后看到什么”。

## 1. 一张总表

> 现状：`仍存在` 指 20:33–20:42 实拍有现象，且 21:1x 当前源码同一路径仍会触发；本轮未真机复拍。`待验证` 未作为发现计数。级别定义：P0=流程走不通/误导做错决定/数据或隐私风险；P1=明显影响理解或体验；P2=打磨。

| ID | 级别 | 标题 | 截图证据 | 用户影响 | 现状 | 建议修复 | 文件指针 |
|---|---|---|---|---|---|---|---|
| UX-01 | P1 | 手机顶栏塌陷：面包屑一字一行、花费/模式药丸被裁、页面横向滚动 | `43_mobile_390_first_reload.png`、`44_narrow390_home.png`、`45_narrow390_{benchmark,records,settings,stream}.png`、`46_narrow360_home.png`、`02_home_first_390.png` | 390/360 用户开头看到竖排“景分析”和截断的“模拟模…”，每页一条横向滚动条，部分内容在右边看不到 | 仍存在 | ≤640 隐藏 `.page-name` 或让顶栏可换行/收进菜单；花费/模式改短文案并 `flex:none`；`.topbar`/`.top-actions` 加 `min-width:0`，`html,body{overflow-x:hidden}` 只当兜底 | `ui/index.html:659-712`（`@media(max-width:760px/640px)`，640 只藏 `.crumb`，没藏 `.page-name`）、`825`（`#costPill` nowrap）、`898-909`（topbar 结构） |
| UX-02 | P1 | 场景分析首屏被 5 层提醒/引导占满，1440×900 看不到上传区 | `01_home_first_1440.png`、`20_running_1440.png`、`29_expert_top_1440.png`、`35_after_run_top_scrolled.png` | 打开就是“本地权重缺失→三步开始→NO-GO→演示模式→推荐大模型”；上传/选样例/“运行分析”入口都在首屏 900px 之外；专家模式也一样 | 仍存在 | 未配置时保留 1 个主 CTA（三步压成 1 行或放折叠），已配置时默认折叠；`localWeightsNotice` 降为图标提示；把“值班总览 + 分析素材”提到首屏 | `ui/index.html:917-955`（`localWeightsNotice`→`startGuide`→`honestyBar`→`mockBanner`→`aiVisionGuide`）、`959-1010`（推荐卡）；`4377-4396`（只有已配置才允许“收起三步”） |
| UX-03 | P1 | 两套模型/Key 配置入口并存；首屏“用推荐模型”只导向旧单模型表单，调度优先级埋在长黄框 | `05_settings_top_from_sidebar_1440.png`、`03_settings_scroll_620.png`、`04_recommended_landing_1440.png`、`06_profile_add_form_1440.png`、`11_ai_guide_dialog_1440.png` | 页面上有旧“模型设置→API Key”和新“多模型 / API Key 管理”两套 Key 框；点推荐按钮落到旧表单；new 档案该何时生效、谁是当前模型不直观，容易填了 A 却跑了 B | 仍存在 | 只留 1 条主路径：改“用推荐模型”落到新档案表单（或明确二选一的“高级：旧单模型表单”折叠）；在多模型卡顶部显示“当前生效：模型 X（来源 settings/档案）”；静态说明压缩成一句 + 详情折叠 | `ui/index.html:1379-1438`（旧表单与新 `#profilesBox` 同页；`1404` 调度顺序长黄框）、`3843-3844`（推荐按钮→`goModelSettings('commandcode')`）、`4442-4448`（走旧预填）、`1462-1560`（旧单模型表单）、`1567-1568`（指引） |
| UX-04 | P1 | 从“分析记录”点「打开」后，桌面端回到场景分析页首，看不到已打开的结果 | `28_record_opened_1440.png` 与 `01_home_first_1440.png` **sha256 完全相同**（`3f2a534c…`）；`27_records_1440.png` | 点了“打开”像没反应：用户停在“场景分析”的引导页首，要自己向下滚过整段引导才看到结果；会重复点/以为记录坏了 | 仍存在 | `openAnalysisRecord` 成功后，在桌面也 `scrollIntoView(#resultSummary 或 #results)` 并聚焦结果标题；把结果页顶端的关键摘要同步到滚动目标 | `ui/index.html:5362-5367`（`openReport → selectTab(tab-result) → focusResult()`）、`3177-3202`→`2070-2073`（换页 `window.scrollTo(0,0)`）、`2091-2093`（`focusResult` 只在 `mobile.matches` 时滚动） |
| UX-05 | P1 | mock 分析里，思考块写“未降级·尝试 0 次”，下面时间线却写“风险分析 Agent 的模型调用失败，已回退为规则默认等级”；报告又写“模型调用 3 次” | `24_trace_thinking_1440.png`（降级/失败：未降级·尝试 0 次·成功调用 0 次）＋`25_trace_thinking_scroll_1440.png`（失败已回退）＋`26_report_1440.png`（模式 mock，模型调用 3 次｜工具调用 2 次） | 同一份 mock 结果里，用户无法判断“到底有没有调模型、失败没失败、这个结论是不是降级来的”；对透明性页面是信任伤害 | 仍存在 | `_ask_llm` 返回 `None` 的原因分三类：未启用 LLM（mock/策略）、真实调用异常、空输出。mock/strategy 路径写“演示：未调用真实模型，按规则默认等级”，不要复用“模型调用失败”的 conflicts 文案；报告里 mock 的“模型调用 N 次”标成“模拟调用（非真实）”，与真实尝试次数分开 | `src/agents.py:1524-1526`（`llm_results is None and payload_candidates` 无条件写“模型调用失败”）、`1676-1693`（`use_llm=false` 也返回 None）；`ui/index.html:5437-5441`（思考块“失败/降级信息”只读 analysis_errors，与 conflicts 不同源）；`26_report_1440` 报告头 |
| UX-06 | P1 | 同一屏「最终判定：需人工复核」与单条 guard「auto_decision_allowed 是 · needs_human_review 否」并排，没有说明哪个是最终、哪个是闸门前 | `39_trace_risk_1440.png`（最终判定 需人工复核 / mock_simulated_output_not_confirmable；同屏 guard auto_decision_allowed 是、needs_human_review 否、status simulated）；对照 `24_trace_thinking_1440.png` | 读者会得出相反结论（“都让自动了为什么还说需人工”；或反过来照着 auto 放行）；这是最需要可信的“思考过程”区 | 仍存在 | 思考块分两栏并写明“闸门前 guard（原始字段）→ 最终有效决定（上方）”；若最终决定是 `human_review_required/record_only`，把该条 guard 标灰并加“已被闸门覆盖”说明；或 UI 直接读 effective decision 字段，不把原始只读值当结论 | `ui/index.html:5405-5431`（上半段最终判定来自 `data`；5431 无条件打印 finding 原始 `auto_decision_allowed` / `needs_human_review`，没有 gate 后置语义） |
| UX-07 | P2 | 花费药丸永远是 6 位小数：`本次 est. $0.000000 · 累计 est. $0.000000` | 所有 1440 宽截图的顶栏（如 `01_home_first_1440.png`、`15_stream_1440.png`、`39_trace_risk_1440.png`） | 零花费和低于 1 分的小钱都显示六个 0，既难读也显得像没格式化的调试输出；长数字还加剧 390 宽度拥挤（见 UX-01） | 仍存在 | `r892Usd`：0 → `$0`；>0 且 <0.01 → `<$0.01`；其余 ≤4 位小数；顶栏不再撑宽。验收：$0/$0.00003/$0.0123 三档截图分别显示 `$0`/`<$0.01`/`$0.0123` | `ui/index.html:4563-4567`（`<0.01` 走 `toFixed(6)`）、`4860-4867`（`renderCostPill` 直接拼接 `r892Usd`） |
| UX-08 | P2 | 模型评测已跑完仍写“评测运行中”，只在后面的进度小字里写“（完成）” | `14_benchmark_mock_result.png`（顶部“评测运行中：bbox56 · n=8…（mock 自检）”，进度“已跑 8/8…（完成）”） | 读完结果还要怀疑是不是没跑完；状态文案与结果卡自相矛盾 | 仍存在 | `pollBenchJob` 在 `status==='done'` 时把 `#benchProgress` 的标题改为“评测已完成 · 用时 X 秒 · 样本 n”，并停止进度条呼吸动画；`error` 已有分支，统一。验收：done 后整块文本不含“运行中” | `ui/index.html:5004`（开头一次写入“评测运行中…”）、`5014-5028`（done 只改 `#benchProgressText`，不改标题） |
| UX-09 | P2 | 新档案表单：名称没随预设自动填；校验红条“请填写名称。”出现在多模型卡顶部、离名称框很远，选完预设还留在那 | `06_profile_add_form_1440.png`、`07_profile_empty_save_msg.png`、`08_profile_preset_filled.png` | 选好预设以为都填完了，点保存被拒；红条在 150px 外的上方，还要回头找哪个字段空了；“请填写名称”在选预设后仍挂着 | 仍存在 | 预设同时给一个默认名称（如 `GLM-4V-Flash（智谱）`，可改）；错误就地放在 `#profileName` 下方（`aria-invalid`+`aria-describedby`），输入/换预设即清除；滚动/聚焦已做了，保留 | `ui/index.html:4672-4675`（`r892SetMsg('profilesMsg', …请填写名称…)` 写在整个 `profilesBox` 顶部 `#profilesMsg`）、`4664-4670`（`applyProfilePreset` 未填 name）；HTML `1405,1411`（`profilesMsg` 在 `profileFormWrap` 之外的上面） |
| UX-10 | P2 | 旧单模型表单空 Key 测连：红条叫用户“去「模型设置」把 Key 贴进 API Key 框”，而当前页就是模型设置，且同一页还有第二个 API Key 框 | `09_test_empty_key_error.png` | 指示“去某页面”但人已在那一页，且页上有两个 Key 框，会不知道该填哪个（与 UX-03 同根） | 仍存在 | 文案改成“就在本页下方/上方的 API Key 框粘贴”（按新主路径就写“到本页的「多模型 / API Key 管理」”）；或按 UX-03 合并入口后自然消失 | `ui/index.html:1859-1861`（action 文案）、`app/server.py:77-79`（同文案的服务端来源）；`09_test_empty_key_error.png` |
| UX-11 | P2 | “接入指引”弹窗仍是旧的单模型口径：只提到 `configs/llm_config.json` / 「模型设置 → API Key」，完全没提多模型档案、`configs/llm_profiles.json` 和用途接线 | `11_ai_guide_dialog_1440.png`（三步接入、预填 Kimi/CommandCode 按钮；文件路径只写 llm_config.json） | 看指引的人不知道新加的“多模型 / API Key 管理”，会跑去填旧表单；两种保存位置（llm_config.json vs llm_profiles.json）各自是什么，文档层对不上 | 仍存在 | 弹窗改成“推荐：多模型档案（llm_profiles.json）；旧的单模型快捷设置仍在下面（llm_config.json）”，或加一段“两种方式的关系”；预填按钮指向新档案；标题里的“视觉识图能力”改成“视觉识别能力” | `ui/index.html:1559-1600`（dialog 正文，尤其 `1567-1569` 写 llm_config.json）、`960-961` 标题 |
| UX-12 | P2 | “本地权重缺失”黄条在**每个** tab 顶部都重复，包括模型评测、分析记录、分析过程、分析报告这些跟本地 YOLO 权重无关的页面 | `12_benchmark_1440.png`、`16_records_empty_1440.png`、`17_trace_empty_1440.png`、`18_report_empty_1440.png`、`15_stream_1440.png`、`24_trace_thinking_1440.png`、`39_trace_risk_1440.png` | 每换一页都被同一段 2 行黄字挤下去；警告疲劳，真正“这次是模拟结果”的警告反而被淹 | 仍存在 | 只在场景分析页显示完整黄条；其它页收缩成一行可点的小 badge（详情仍可开）；或全局只留一个可关闭/折叠的“运行环境：仅 VLM”提示。验收：切到评测/记录页，首屏不出现整段权重黄条 | `ui/index.html:917`（`#localWeightsNotice` 位于 `<main>` 内、panel 外的共享顶部）；`01_home_scroll_560.png` 等 |
| UX-13 | P2 | “试剂登记表与相容性提醒”里的“中风险（同柜）”与图像风险卡同级牌面显示，但摘要计数只算图像风险：同一屏“发现风险 1 / 高风险 1”＋“中风险（同柜）” | `21_result_simple_1440.png`（发现风险 0＋中风险（同柜））、`30_expert_result_1440.png` / `36_result_risk_simple_1440.png`（高风险 1＋中风险（同柜）） | 用户会问“到底 1 条还是 2 条风险？中风险为什么没计数？”虽然卡脚有“与本次画面无关”的小字，但字号小、颜色与其他风险同级；容易被当作图像识别结果 | 仍存在 | 该卡标题改“登记表核对（与本次画面无关）”，severity 徽标换中性色（不用“高风险/中风险”同一套红橙色）；与图像风险列表用分隔线/灰底明确隔开，摘要里另列“登记表提醒 1（不计入画面风险）” | `ui/index.html` 风险结果渲染中登记表提醒区（`renderReport`/`twinBox` 一带；详见截图）；`21/30/36` |
| UX-14 | P2 | “无风险”结果同一屏重复三遍：标题“演示：未识别到明确风险”、“无风险候选（不代表安全）”、“未识别到明确风险。注意：这不等于场景安全。”再加黄条“本次是模拟的…” | `21_result_simple_1440.png`、`22_result_simple_scroll_1440.png`（同图） | 同一句话四遍，真正要看的两个数字（0 发现 / 0 待复核）被安全声明包围；读一遍后每次要略过 | 仍存在 | 只保留标题旁一枚“无风险候选（不代表安全）”徽标 + 一条脚注；正文空态不再重复整句；既有“模拟结果”黄条就够了 | `ui/index.html` 结果摘要/空态渲染（`renderReport`、`21_result_simple_1440.png`） |

### 1.1 已排除、不报为“新发现”的候选（防止把修过的当新 bug）

- `12/13` 模型评测下拉与静态 hint：截图里还是“下拉来自 /api/profiles 的已启用可用档案 + 当前生效模型；只列与所选基准用途匹配的档案”的占位文案；**当前** `ui/index.html` 已有 `#benchModel` / `model_options` / `renderBenchModelHint` / `syncBenchStart` 动态 hint（r893 报告 §5 说明已改）。不报。
- `03_settings_top_1440.png` 名为 top 却从“单次花费上限”中间开始：**当前** `switchPage()` 在换页时 `window.scrollTo(0,0)`（`ui/index.html:2072`），且 `05_settings_top_from_sidebar_1440.png` 是从侧栏点进去的真正页首（有标题/提示词模板/推荐卡）。该截图不能证明“换页不回落顶部”，只当截图命名/时机不一致，列入局限，不报。
- “无 Key 时当前模型仍可选 / 报缺 Key 后评测按钮不可用”：r893 的 `syncBenchStart` 逻辑仍在；`12_benchmark_1440.png` 的“开始评测”灰色是因为确认框未勾（正常禁用），不是 bug。
- `22/23`、`38`、`42`、`14b`、`01_scroll_1450/1900` 等与上一张**同哈希**：不是 UI 问题，是这组截图没滚出第二屏（见 §2 局限）。
- `19_sample_selected_1440.png` 与 `01_home_first_1440.png` 同哈希：无法从图像确认选中态有没有变化；不据此报“选中无反馈”（可能只是拍照时机在 setFile 完成前）。列为待验证。
- 已知功能边界（r892 §8 写明、不是新发现）：视频/监控流结果不进“分析记录”；监控流未连真 RTSP；无 Key 为 mock；本轮截图也都是 mock（页面显示“模拟模式”/“模拟结果”）。这些不冒充 UX 新缺陷。

## 2. 方法、证据强度与局限（必读）

1. **数量/时间/分辨率**：61 张全被 `read_image` 打开过（分 13 批；同哈希的重复帧也逐张打开核对过哈希）。20:33:14–20:42:31 实拍；51 张 1440×900、9 张 390×844、1 张 360×800。
2. **不是重新实测**：没有起服务、没有新截屏、没有跑浏览器脚本或 pytest；`仍存在` 是“截图现象 + 当前源码同一分支”的静态复核。要判定“修复通过”需要实现者重拍并跑现有 `ui_wave2_r892_verify.mjs` / `profiles_wiring_r893_verify.mjs`。
3. **同一快照内的重复帧**（sha256 相同，说明滚动没生效/是同一帧）：`01_home_scroll_1450`=`01_home_scroll_1900`（`e7b94976…`）、`14`=`14b`（`947feb63…`）、`21`=`22`=`23`（`a91d0caa…`）、`33`=`34`（`47a583d6…`）、`37`=`38`（`a2359190…`）、`41`=`42`（`b2c3ba98…`）、`44_narrow390_desktop`=`44_narrow390_home`（`6a2051eb…`）、`19`=`28`=`01_home_first`（`3f2a534c…`）、`28` 同时与首页同图。另有 `20_running` 与 `01_home_first` 仅差 66 B、肉眼同画面。→ **这些页面的下半段没有截图证据**（simple 结果卡的整段滚动、expert 结果的下半段等）；不对没拍到的地方下结论。
4. **时间边界**：截图是 20:33–20:42，`ui/index.html` mtime 20:42:24，`app/server.py` mtime 20:42:36。20:42:24 之后的 `45_*`（20:42:24–29）与 `46`（20:42:31）可视作对当前 UI 的最后一拍；20:33–20:42:22 的图可能早于 20:42 的 r893 收尾编辑，但**我逐条对照了当前源码**：当前 640px 媒体查询仍只藏 `.crumb` 不藏 `.page-name`（UX-01）、`r892Usd` 仍 `toFixed(6)`（UX-07）、`5004` 仍写“评测运行中”（UX-08）、`focusResult` 仍只在手机滚动（UX-04）、`5431` 仍直打原始 guard（UX-06）、`1526` 仍写“模型调用失败”（UX-05），所以这些结论不靠旧截图单独成立。
5. **只校验了截图里可见的**：截图全部是 mock（无 Key）的流程，没有真 Key、真付费评测、真 RTSP、真视频结果；这些的 UX 不评价。没有屏幕阅读器/键盘走查；无移动端触摸测试（只是 390/360 视口截图）。
6. **代码只读**：只读了 `ui/index.html`、`app/server.py`、`src/agents.py` 的相关函数/模板行；没有改代码、没提交、没删东西。行号对应当前快照（见头信息哈希）；若之后别人改了文件，行号可能漂移。
7. **截图里没有任何 Key 明文**：`09/10` 的 Key 框为空，`04` 的预填表单也没有值；本报告不复述任何凭据。

## 3. 逐条细节与复现步骤（6 P1 + 8 P2）

### UX-01（P1）手机顶栏塌陷 + 横向滚动

- 证据：`43_mobile_390_first_reload.png` 顶栏：导航图标后面是竖排的“景 / 分 / 析”（OCR 读到 `[101,18,129,131] 景分析`），花费药丸 `[186,43,627,67] 本次 est. $0.000000·累计 est. $0.000000`，模式药丸只显示“模拟模”（右截），底部有一条横向滚动条；`44_narrow390_home` 同图（同 hash），`45_narrow390_benchmark/records/settings/stream` 五个页每页同症，`46_narrow360_home` 360 更窄仍同症。`02_home_first_390` 是早一拍（面包屑四字竖排，药丸还能放下）也同症。
- 代码：`ui/index.html:706` 的 `@media (max-width:640px)` 只写 `.topbar .crumb,.crumb-chevron,#help span{display:none}`，**没有藏 `.page-name`**（`#crumbName`，即“场景分析”/“模型评测”/“分析记录”/“模型设置”/“监控流”），也没给 `.page-name` 或 topbar `white-space:nowrap`/`min-width:0`/换行；`.top-actions{margin-left:auto;gap:...}` 在 122 行；`#costPill{white-space:nowrap}` 825 行（药丸不收缩却把全名文字撑宽）；`#help` 708 行负 margin 只是省宽度。`01` 等截图在 `#pageSub{margin-right:-106px}`（664 行）下副标题也被挤。
- 复现：起服务，浏览器 DevTools 设 390×844（或 360×800）→ 打开 `/` → 看顶栏；点左侧栏四/五个页（评测/记录/设置/监控流）→ 每页同。或横向滚到最右，内容仍被切。
- 建议：`@media(max-width:640px)` 里连同 `.page-name` 隐藏（导航可看 h1），或 `.topbar{flex-wrap:wrap}` + `.top-actions{flex:0 0 auto}`；药丸文案缩成 `本次 $0 · 累计 $0`（配合 UX-07）；给顶栏所有 flex 子项 `min-width:0`，用 `overflow-x:clip` 仅兜底。
- 验收：390×844 与 360×800 的 6 个 tab 全部 `document.documentElement.scrollWidth <= window.innerWidth`（+1）；顶栏文字无竖排无右裁；`.page-head` 仍可见；`ui_wave2_r892_verify.mjs` 的 `mobile_settings_no_horizontal_overflow` 还须保持 PASS。

### UX-02（P1）首屏被提醒/引导占满，核心上传区在首屏之外

- 证据：`01_home_first_1440.png` 1440×900 内自顶向下只有：本地权重黄条、三步开始（含警示+3 按钮）、NO-GO 条、演示模式条、推荐大模型卡的上半；完全不见“分析素材”上传区（出现在 `01_home_scroll_560.png` 才刚露头、`01_home_scroll_1000.png` 才完整）。`20_running_1440.png`（思为运行中）与 `29_expert_top_1440.png`（切专家后）画面也是一样被这些占住；`35_after_run_top_scrolled.png` 滚回顶部后同样。`46_narrow360_home.png` 里到 800 高仍没进上传区。
- 代码：`917-955` 的 5 个顶层提示/引导块 (weights → `startGuide` → `honestyBar` → `mockBanner` → `aiVisionGuide`) 全在 `#panel-result` 的 job 区之前；`startCollapse`(“收起三步”)只在 `configured`（且 `localStorage` 记住）时显示——`renderStartGuide` 4382-4396。未配置的人无法折叠；专家模式只展开技术细节，不缩短这些。
- 复现：新配置（无 Key）打开 1440×900 `/`；截图/看 `document.querySelector('#dropzone').getBoundingClientRect().top` 应 > 900；再 `#uxModeToggle` 切专家仍 >900。
- 建议：未配置态保留一个主 CTA（“去配置模型”+1 行说明），把三步折叠; 已配置态默认折叠；`localWeightsNotice` 改小图标或折叠；`honestyBar` 移脚或单行；把 `值班总览`+`分析素材` 提到首屏。
- 验收：1440×900 首屏内同时可见 `#dropzone`（或“选择文件”按钮）和至少一处“模拟/真实”状态；已配置态三步默认折叠且可展开；切专家不改变；`46` 360×800 首屏至少出现“选择文件”按钮。

### UX-03（P1）两套模型/Key 入口，推荐按钮与优先级说明不一致

- 证据：`05_settings_top_from_sidebar_1440.png` 顶部是旧“模型设置”（提示词、视觉模型状态、三档推荐卡），到 `03_settings_scroll_620.png` 才出现“多模型 / API Key 管理”，两块都说 Key：旧：“默认环境变量优先；只有勾选‘覆盖环境变量’后，此页配置才接管分析”（1380）；新：“Key 只存本机 configs/llm_profiles.json”（1403）；空 Key 时测试连的红条也是旧表单（`09`）。`04_recommended_landing_1440.png`：点“用推荐模型”落在旧表单的“服务商预设 = CommandCode DeepSeek V4.1 Flash”，提示“粘贴你的 API Key → 点「测试连接」→ 点「保存设置」”，**没有**进入新档案表单（其主 CTA 是“保存并测试连接”）。`03_settings_scroll_620` 的黄框里才写调度顺序：settings 当前模型 → 勾了 risk 的 profiles → registry；而 `06` 的新档案表单在页下。
- 代码：`ui/index.html:3844` `startUseRecommended` → `goModelSettings('commandcode')`（4442-4448 只预填旧 `AI_PRESETS` 并 `selectTab`），`profilesAddToggle/Profile*` 是另一套（1401、5451-）；旧表单在 `1462-1560`，新 `#profilesBox` 在它前面（1398）但页内顺序因旧提示文案与 `prefsBox` 之间，用户从 CTA 来的落点是旧表单。`1404` 把“谁优先”写在密集黄框里。`11` 的接入指引也只讲旧。
- 复现：无 Key 状态打开首页 → 点“用推荐模型（CommandCode DeepSeek V4.1 Flash）直接去填” → 观察滚动落点为旧单模型表单、预设已填、并无“多模型档案”；回设置页，看上下两处 API Key 输入框；在旧表单留空 Key 点“测试连接” → 红条；在下方“添加模型”保存档案后回首页走一次分析，看 `routing` 里用的是 settings 还是 profile。
- 建议：只留一条主流程（推荐按钮→新档案表单），旧单模型表单折叠为“高级/兼容设置（llm_config.json）”；在多模型档案区顶栏显示“当前生效模型：…（来源）”；压缩并链接调度顺序；给新档案保存成功加“将用于：…”明确信息。
- 验收：从首页“用推荐模型”一步落在“添加模型”表单（`#profileFormWrap` 可见，字段已预填 name/base_url/model/protocol）；设置页同一时刻只看到一个主 Key 输入框（旧表单折叠）；无 Key 时主 CTA 所在区显示“当前：模拟模式”；保存新档案后“当前生效模型”同步刷新。

### UX-04（P1）从“分析记录”打开后停在页首

- 证据：`27_records_1440.png` 有两条记录，卡片有“打开”；`28_record_opened_1440.png` 与 `01_home_first_1440.png`（从未做任何分析的初始首屏）sha256 完全相同 `3f2a534c…`：画面里没有 ppe_coat_02 摘要、没有“已打开”的提示，停在场景分析页首。
- 代码：`ui/index.html:5362-5367` `openAnalysisRecord` 成功后 `openReport(data.report); selectTab($('tab-result')); focusResult();`。从 records 切到 result，`switchPage` 因 `document.body.dataset.page !== 'result'` 而 `window.scrollTo(0,0)`（2070-2073）；接着 `focusResult()`（2091-2093）只有 `if(mobile.matches)` 才 `#results.scrollIntoView`，**桌面不动**。所以桌面必须手滚到 y≈900 才能看到刚打开的结果。
- 复现：桌面 1440×900 → 做完一次分析 → “分析记录”→点某条“打开” → 观察停在页面顶部（h1 场景分析），下方是引导，无结果；懒一点可对比截图 hash。
- 建议：桌面也滚到结果摘要（`#resultSummary` 或 `.results` 的 `.card` 开头），不要滚到页首；或打开记录时把结果作为模态/顶部替换视图。把 `focusResult()` 改为不区分 `mobile`，或给它一个 `scrollTarget` 参数；`scroll-margin-top` 可用。
- 验收：1440×900 点“打开”后 500ms 内视口内可见记录标题+“发现风险/待复核”摘要（`getBoundingClientRect().top` 在 0..300 且 `<innerHeight`）；键盘焦点落在结果标题；无任何额外点击。加一条浏览器回归 `record_open_shows_result_on_desktop`。

### UX-05（P1）mock 的“未降级 · 尝试 0 次”与“模型调用失败”同屏互斥

- 证据：`24_trace_thinking_1440.png` 第 1 段：“路由摘要 演示模式（未配置 API Key，未调用真实模型）· 配置模型 mock；降级/失败 未降级 · 尝试 0 次 · 成功调用 0 次”；`25_trace_thinking_scroll_1440.png` 往下同一次分析的“风险分析 Agent”时间线：“模型调用失败，已回退为规则默认等级。”；`26_report_1440.png` 模式 mock、。“模型调用：3 次｜工具调用：2 次”。三处对同一轮 mock 给出三个口径。
- 代码：`src/agents.py:1524-1526`：`llm_results = self._ask_llm(...); if llm_results is None and payload_candidates: conflicts.append("风险分析 Agent 的模型调用失败，已回退为规则默认等级。")`。而 `_ask_llm` 在 `use_llm=false`（1662、1679-1680）直接 `return None`——未调模型也算“模型调用失败”。`ui/index.html:5437-5441` 的“失败/降级信息”只看 `analysis_errors`，所以显示“本次没有 analysis_errors（未记录到模型调用失败…）”，与 conflicts 文本不同源；顶部 routing 的 attempts 只统计 dispatcher 真实调用（0 次），也不含这个 agent 的 None。
- 复现：无 Key 起服务，点样例 ppe_coat_02 → 运行分析（mock）→ 分析过程页看 1/4 段；滚到时间线看“风险分析 Agent”；再打开分析报告看模式/调用次数。
- 建议：把 `_ask_llm` 的 None 原因返回三态（`skipped_not_enabled` / `failed_exception` / `invalid_json`）；mock/策略路径在 conflicts 写“演示：未调用真实模型，按规则默认等级”，不要用“失败”。报告里 mock 的“模型调用 N 次”改为“模拟调用 N 次（未真实调用）”，并让顶部“失败/降级信息”把 conflicts 一并纳入，统一口径。
- 验收：mock 结果的分析过程页整页不出现“模型调用失败”；第 1 段尝试 0 次与时间线、报告一致；真实 Key 的失败路径（可 monkeypatch）仍显示原错误且不进 mock 分支。单测断言 `agents` 在 use_llm=false + candidates 时的 conflicts 不含“失败”。

### UX-06（P1）最终判定“需人工复核” vs 单条 guard “auto_decision_allowed 是 / needs_human_review 否”

- 证据：`39_trace_risk_1440.png`：上半“2. 判官三态与理由 → 最终判定：需人工复核 mock_simulated_output_not_confirmable；判官调用 未调用·mock·claims 0；判官结论 —·mock_not_judged；复核开关 开启”；同屏“3. … guard 判定 auto_decision_allowed 是 · needs_human_review 否 · status simulated · coverage covered_weak”。`24_trace_thinking_1440.png` 的无风险结果里只有“未调用/无风险条目”，不冲突；`39` 是风险结果。
- 代码：`ui/index.html:5405-5416` 顶部 `decision` 是整套最终判定（`r892DecisionLabel`）；`5431` 逐 finding 直接打印 `f.auto_decision_allowed` 与 `f.needs_human_review`。两者不同层级（宏观 decision 可能是 simulated/闸门后置的 `human_review_required`；finding 字段是闸门前 rule judge 的原始值），页面没有任何“闸门前 / 最终有效”标注。
- 复现：无 Key/mock → 选“热源操作” flammable_01 → 运行分析 → 分析过程页 → 对照第 2 段“最终判定”与第 3 段第一条 guard 字段（见截图）。
- 建议：在 guard 行前加“闸门前原始 guard（仅供排查）”，并把被最终决定覆盖的字段加删除线/灰标 +“不生效：最终判定=需人工复核”；或在渲染前用后端有效字段覆盖 `auto_decision_allowed=false` / `needs_human_review=true`，使 UI 只有一个权威答案；再在说明中固定写明“最终有效判定看第 2 段”。
- 验收：当 `最终判定` 为 `human_review_required`/`record_only` 时，该页不得再出现无说明的 “auto_decision_allowed 是”；改为“生效：auto_decision_allowed 否（被闸门/模拟覆盖，原始值 是）”。截图回归：39 这一 state 搜索 “auto_decision_allowed 是” 为 0 或紧随“原始/未生效”。

### UX-07（P2）花费药丸 6 位小数

- 证据：几乎每张 1440 截图顶栏 `本次 est. $0.000000 · 累计 est. $0.000000`（`01_home_first`、`15_stream`、`16_records`、`39_trace_risk` 等）；`03_settings_scroll_*` 同。`$0` 被写成 6 个 0，长文本在手机还导致 UX-01。
- 代码：`4563-4567`：`$` + `(Math.abs(n) >= 0.01 ? n.toFixed(4) : n.toFixed(6))`；`4863` 拼进顶栏。`app/server.py` 的 est 值可为 0.0 或小额。
- 复现：任意页面看顶栏；或 console 调 `r892Usd(0)` → `$0.000000`。
- 建议：`0 → $0`；`(0,0.01) → <$0.01`；其余 `toFixed(4)` 或两位；超长加 `title` 显示原值。验收：$0/$0.00003/$0.0123 三档分别显示 `$0`/`<$0.01`/`$0.0123`，且在 390 宽不撑破顶栏。

### UX-08（P2）评测完成仍显示“评测运行中”

- 证据：`14_benchmark_mock_result.png`（及同 hash 的 `14b`）：结果卡上方仍“评测运行中：bbox56 · n=8 · 8 workers · 模型 …（mock 自检）”，进度文本“已跑 8 / 8…（完成）”。`12_benchmark_1440` 的“开始评测”按钮已恢复。`13` 也是未开跑前。
- 代码：`5004` 的一次性 innerHTML 写死“评测运行中：…”；`5022` done 只改 `#benchProgressText` 为 `已跑 …（完成）`，标题没改；`5023-5028` 只停止 timer、render。没有别的 done 标题。
- 复现：模型评测→选 mock 自检→开始→等 done；看进度块标题。
- 建议：done 分支重写 `#benchProgress` 的第一行（`评测已完成 · 用时 … · 样本 n · 模型 …`），给 `.r892-infobox` 移除 running 状态；error 分支保持清空；验收：done 后 `document.body.innerText` 不匹配 `评测运行中`，并含 `完成`。

### UX-09（P2）新档案表单校验提示位置、预设不填名称

- 证据：`06_profile_add_form_1440.png` 名称空、预设=智谱 GLM、provider=zhipu、base_url/model 已有；`07_profile_empty_save_msg.png` 红条“请填写名称。”出现在“多模型 / API Key 管理”标题下方、黄说明下方、“共1个档案”上方（整块顶部，离名称框约 150px）；`08_profile_preset_filled.png` 换预设后名称仍空且红条仍在。
- 代码：`saveProfile` 的 `if (!name) { r892SetMsg('profilesMsg', '<div class="banner err">请填写名称。</div>'); $('profileName').focus(); return; }`（4675）把错误写到 `#profilesMsg`（1405，`#profileFormWrap` 之前，且 `#profilesSummary` 之上）；`applyProfilePreset`（4664-4670）填 base_url/model/provider/protocol，不填 `profileName`；换预设/输入不主动清 `profilesMsg`。
- 复现：设置→多模型→＋添加模型→（可先选智谱 GLM）→ 名称留空→保存并测试连接→看红条位置；换预设 CommandCode→名称仍空、红条依旧。
- 建议：预设给默认名（如 `智谱 GLM-4V-Flash`）；名称错误就地在 `#profileName` 下方（`aria-invalid="true"` + `aria-describedby="profileNameErr"`，`role=alert`），输入/换预设清掉；`#profilesMsg` 留给保存结果。验收：错误显示在名称框 24px 内；选预设后名称非空、无错误；focus 仍落在 `#profileName`。

### UX-10（P2）“去模型设置”的报错在模型设置页

- 证据：`09_test_empty_key_error.png` 在“模型设置”页（h1=模型设置，侧栏高亮），红条：`测试连接失败：还没填密钥：这个接口需要 Key，但当前没有可用的 Key。怎么办：去「模型设置」把 Key 贴进 API Key 框，再点「测试连接」。`
- 代码：`ui/index.html:1859-1861` 的 `uxErrorParts` 映射 `action` 文案；`app/server.py:77-79` 同文案。触发后页面未换，所以“去…”的指向就是当前页。同时页面还有第二个 Key 框（UX-03）。
- 复现：模型设置→页面下方旧“服务商预设”留 Key 空→点“测试连接（先测再保存）”→看红条。
- 建议：改成“在本页 `API Key` 框粘贴（或在‘多模型 / API Key 管理’新增档案）后再点测试连接”，或与 UX-03 合并入口后删掉旧表单。验收：报错文案不再出现“去「模型设置」”，定位词含当前页可见的 field label。

### UX-11（P2）接入指引只讲旧单模型/llm_config.json

- 证据：`11_ai_guide_dialog_1440.png` 弹窗“接入带视觉识图能力的大模型”：三步“①选服务商与模型→②填 API Key：模型设置→API Key→③测试并保存”；内文只写 `configs/llm_config.json` 与环境变量 `SAFETY_LLM_API_KEY`，底部有“预填 Kimi K3.1 Pro / CommandCode / Anthropic Claude”和“去模型设置填写”；全文无“多模型 / API Key 管理”“llm_profiles.json”。
- 代码：`ui/index.html:1559-1600` 的 `#aiGuide` dialog 文案，`1567-1569` 明确只写旧路径；`ui/index.html:960-961` 首页标题“接入带视觉识图能力的大模型”也是重复措辞（“视觉识图”）；新 profiles 的说明只在 `1398-1437`。
- 复现：首页→使用帮助/看接入指引（或首页“看接入指引 / 测试连接”）→ 看三步与 Key 路径文案；对比设置页“多模型 / API Key 管理”的 `configs/llm_profiles.json`。
- 建议：指引开头加“推荐：多模型档案（`configs/llm_profiles.json`，可多用途）；旧的单模型快捷设置（`configs/llm_config.json`）仍在‘模型设置’下部”；预填按钮若走旧路径要标注；统一名称与文件路径；修正“视觉识图”措辞。验收：弹窗同时出现 `llm_profiles.json` 与 `llm_config.json` 且说明关系；无“识图”措辞（可选）。

### UX-12（P2）本地权重黄条在无关页面重复

- 证据：`12_benchmark_1440.png`（模型评测）、`16_records_empty_1440.png`（分析记录）、`17_trace_empty_1440.png`（分析过程）、`18_report_empty_1440.png`（分析报告）、`15_stream_1440.png`（监控流）、`24_trace_thinking_1440.png`/`39_trace_risk_1440.png` 顶部都有同一段“本地权重缺失，已跳过本地 YOLO…”。`01` 等首页也有。
- 代码：`#localWeightsNotice` 在 `ui/index.html:917`，位于 `<main>` 的共享顶部、在 `#panel-result` 之前，不属于任何 tab；JS 只是填充/显隐（`localWeightsNotice` hidden 切换），没有按 page 隐藏。也注意当前页面没有“这一页不需要本地权重”的说明。
- 复现：起服务→点“模型评测”“分析记录”“监控流”→每页顶部看同一 2 行黄条。
- 建议：只在 `scene/result` 页面显示完整黄条；其它页不显示（或收 1 行小 badge）；不改后端/权重逻辑。验收：在 1440×900 的评测/记录/过程/报告/监控流页面，`#localWeightsNotice` bounding box 高度为 0 或不在视口；场景分析仍可见。

### UX-13（P2）“中风险（同柜）”登记表提醒与图像风险同级/不计入计数

- 证据：`21_result_simple_1440.png`：摘要“未识别到明确风险 / 高风险 0 / 待复核 0 / 无风险候选（不代表安全）”，同屏下有“试剂登记表与相容性提醒 / 乙醇 + 丙酮 [中风险（同柜）]”，橙色编号与图像高风险卡视觉同等级；`36`/`30`：摘要“高风险 1 / 待复核 1”，下有两张卡（易燃物靠近热源 [高风险]、试剂登记表…[中风险（同柜）]），卡片计数只算前者。卡脚确有“与本次画面无关”的说明，但是小字号灰字。
- 代码：`renderReport` 的试剂提醒区与图像 finding 共用 severity badge 类（C 色）：文字是 `ui/index.html` 中“试剂登记表与相容性提醒”/“同柜”区块；本报告只给指路，未改。`21/30/36` 是直接证据。
- 复现：运行 ppe_coat_02 或 flammable_01（mock）→ 看右栏摘要数字与下面卡片；注意“中风险（同柜）”没在“发现风险/高风险”计数里。
- 建议：登记表卡独立标题“登记表核对（与本次画面无关）”，用中性灰/蓝色徽标；摘要旁另显“登记表提醒 1 · 不计入画面风险”；或把该卡折叠到“登记表”tab。验收：摘要数字和风险卡数量一一对应；只看摘要不会被“中风险”误导；灰色提醒可展开。

### UX-14（P2）“无风险”三/四重声明

- 证据：`21_result_simple_1440.png`：绿框标题“演示：未识别到明确风险”；正文“这 不代表现场安全，请继续按日常巡检要求确认”；徽标“无风险候选（不代表安全）”；下方灰框“未识别到明确风险。注意：这不等于场景安全。”；黄条“未配置 API Key：本次按演示模式运行，结果是模拟的，不是真实识别，不能用于现场安全判断。”——同一屏 4 次“不是安全”声明，加上“发现风险 0/需要复核 0”。
- 代码：`ui/index.html` 的 `renderReport` 摘要/空态渲染（`21` 对其输出）。`01/20/29` 的 honestyBar 也与之重复，但本条只算结果区内的重复。未改代码。
- 复现：无 Key → 点“个人防护”样例（ppe_coat_02）→ 运行 → 看结果框；截图 `21`。
- 建议：标题保留“未识别到明确风险”+徽标一枚；正文只保留一句“结果不是安全保证 + （模拟）不可用于现场判断”；其它空态删掉；验收：结果区 ≤2 处安全声明，数字仍清晰可见；新增 snapshot 文字计数断言（或人工检查）。

## 4. 61 张逐张读图记录（ID = `ux_reaudit_r894_shots/` 下文件名去扩展名）

> 每行都实际用 read_image 打开后写；`画面` 只记可见内容，`问题` 只记对应本报告发现；同哈希重复帧也列（说明拿不到新画面）。`正常` 指未发现异常，不代表功能被验证。

| # | 截图 ID | 画面（读到什么） | 正常？/问题 |
|---|---|---|---|
| 1 | 01_home_first_1440 | 场景分析首屏：本地权重黄条→三步开始→NO-GO→演示模式→推荐模型开头；不见上传区。 | 问题 SEO-02/12 |
| 2 | 01_home_scroll_560 | 推荐卡尾→值班总览（待复核0/告警0/在线）→分析素材上传区开头；黄条仍在。 | 正常；UX-02/12 |
| 3 | 01_home_scroll_1000 | 完整上传卡/试用样例3张/分析场景下拉/高危勾选/运行分析；右栏暂无结果。 | 正常 |
| 4 | 01_home_scroll_1450 | 已接近底部，运行分析按钮与空结果“暂无分析结果”。与 #5 同 hash。 | 正常（重复帧） |
| 5 | 01_home_scroll_1900 | 与 01_home_scroll_1450 完全相同（sha `e7b94976…`）。 | 重复帧，无新画面 |
| 6 | 02_home_first_390 | 390 首屏：面包屑竖排四字、药丸/模式挤一行；三步+警示；无上传。 | 问题 UX-01/02；窄屏 |
| 7 | 02_home_scroll_900_390 | 390 中段：NO-GO→演示模式→推荐卡→值班总览→分析素材；顶栏挤。 | 正常内容；UX-01 |
| 8 | 03_settings_scroll_1300 | 多模型三列复选、全部模型档案卡（默认，gpt-4o-mini，未配 Key）、偏好设置开头。 | 正常；UX-03 相关 |
| 9 | 03_settings_scroll_2000 | 偏好设置：人工复核/立即告警/防抖/workers/花费上限/保留天数/保存/恢复默认/准确率估算；旧服务商预设开头。 | 正常；UX-03 |
| 10 | 03_settings_scroll_2800 | 旧“服务商预设 OpenAI/base_url/gpt-4o-mini/API Key/传参/保存设置”与运行环境“模拟模式”；顶部黄条。 | 正常；UX-03/12 |
| 11 | 03_settings_scroll_620 | 三档模型推荐卡尾→多模型/API Key 管理：红黄说明、三技能列勾选、档案统计。 | 正常；UX-03 |
| 12 | 03_settings_top_1440 | **名为 top 但实际从“单次花费上限/保留天数/保存偏好”中间开始**，非页首；黄条与超长设置页可见。 | 命名/时机不一致（§1.1），非新顿 |
| 13 | 04_recommended_landing_1440 | 点推荐后落在旧单模型表单：预设 CommandCode，蓝条提示“粘贴 Key→测试连接→保存设置”，运行环境模拟。 | 问题 UX-03 |
| 14 | 05_settings_top_from_sidebar_1440 | 真正设置页首：标题模型设置/提示词模板/未检测到视觉模型/三档推荐卡；无多模型区。 | 正常；UX-02/03/12 |
| 15 | 06_profile_add_form_1440 | “＋添加模型”展开：预设智谱GLM，name空，provider zhipu，base_url/model已填，protocol auto，两用途勾，保存并测试连接。 | 问题 UX-09；正常其余 |
| 16 | 07_profile_empty_save_msg | 空名保存后红条“请填写名称。”在多模型卡顶部（黄框下面），名称空，档案1。 | 问题 UX-09 |
| 17 | 08_profile_preset_filled | 换 CommandCode 预设后 base_url/model/protocol(openai) 变，name仍空，红条还在。 | 问题 UX-09 |
| 18 | 09_test_empty_key_error | 旧表单空 Key 测试连：红条“还没填密钥…去「模型设置」把 Key 贴进 API Key 框”，而当前就是模型设置。 | 问题 UX-10/03 |
| 19 | 10_save_empty_key_error | 旧表单空 Key 保存：绿条“设置已保存；环境变量仍优先。如需此页接管…”；运行环境模拟模式。 | 可理解的正常提示（不报） |
| 20 | 11_ai_guide_dialog_1440 | 接入指引弹窗：三步/预填按钮/`llm_config.json`/SAFETY_LLM_API_KEY；“带视觉识图能力”措辞；无多模型。 | 问题 UX-11/03 |
| 21 | 12_benchmark_1440 | 模型评测页：模型下拉、基准bbox56(56张/439框)、n=16、workers8、确认未勾→开始禁用；说明/权重黄条。 | 正常（禁用符合未确认） |
| 22 | 12_benchmark_top_1440 | 同上但 n=8；其余同。 | 正常；重复状态 |
| 23 | 13_benchmark_risk_plan | 切 risk71：基准“71张（保守漏报率…）”、n=16、token估价“价格未知不估价”、禁止互比。 | 正常 |
| 24 | 14_benchmark_mock_result | mock bbox n=8 结果：AP50 0.0%、TP0/GT60、并发/延迟/预警滞后/费用；警告“mock 自检不代表能力”；仍“评测运行中”+“已跑8/8（完成）”。 | 问题 UX-08 |
| 25 | 14b_benchmark_bottom_1440 | 与 14 完全相同（sha `947feb63…`）。 | 重复帧，无新画面 |
| 26 | 15_stream_1440 | 监控流页：URL/品牌模板/主机用户密码/通道码流/采集帧数/测试连接/抓帧预览/开始采集/边界文案。 | 正常；权重黄条 UX-12 |
| 27 | 16_records_empty_1440 | 分析记录空态：说明/刷新记录/共0条/“还没有分析记录…”；黄条。 | 正常；UX-12 |
| 28 | 17_trace_empty_1440 | 分析过程空态：“请先在场景分析中运行一次分析”。 | 正常 |
| 29 | 18_report_empty_1440 | 分析报告空态：四个导出按钮灰、暂无报告提示。 | 正常 |
| 30 | 19_sample_selected_1440 | 与 01_home_first 同 hash `3f2a534c…`：画面还是初始首屏，看不到选中变化。 | 同帧；选中态待验证（§1.1） |
| 31 | 20_running_1440 | 第二轮样例流程的“运行中”帧，画面几乎同 01 首页（仅 66B 差），无可见分析中状态。 | 只作 UX-02 证据；不判“无 loading” |
| 32 | 21_result_simple_1440 | 简单 mock ppe_coat_02：未识别到明确风险、0/0、模拟结果；下面“中风险（同柜）”；多次安全声明。 | 问题 UX-13/14 |
| 33 | 22_result_simple_scroll_1440 | 与 21 同 hash（未滚）。 | 重复帧，无下屏 |
| 34 | 23_result_simple_bottom_1440 | 与 21 同 hash。 | 重复帧，无下屏 |
| 35 | 24_trace_thinking_1440 | 思考块4段：routing mock/未降级·尝试0次；判官未调用；无风险条目；无 analysis_errors。 | 正常；与25/39矛盾 UX-05 |
| 36 | 25_trace_thinking_scroll_1440 | 往下：风险分析 Agent 时间线“模型调用失败，已回退为规则默认等级”。 | 问题 UX-05 |
| 37 | 26_report_1440 | 分析报告 markdown：mock、模型调用3次/工具调用2次；无图像风险条目；下载按钮。 | 问题 UX-05（口径） |
| 38 | 27_records_1440 | 分析记录2条（ppe_coat_02、flammable_01）：mock 徽标/摘要/时间/ID/打开/下载 PDF。 | 正常 |
| 39 | 28_record_opened_1440 | 与 01_home_first 同 hash：点打开后停在场景分析页首，看不到结果。 | 问题 UX-04 |
| 40 | 29_expert_top_1440 | 切专家后场景分析页首：hero/警告/推荐全在；唯一变的是“专家模式”、技术细节展开开关。 | 问题 UX-02相关；正常切换 |
| 41 | 30_expert_result_1440 | 专家风险结果（flammable_01）：1高风险/1待复核、摘要、整改建议、位置时间证据建议、登记表提醒。 | 正常；UX-13 |
| 42 | 31_expert_result_scroll_1440 | 同页再往下：整改建议、位置、时间、证据、建议、登记表与相容提醒、查看分析过程/报告。 | 正常（细节同30） |
| 43 | 32_before_run_realistic_scroll | 已选 flammable_01+热源操作：结果旁“素材就绪 确认场景后点运行分析”，左运行按钮；顶部值班条被截。 | 正常 |
| 44 | 33_after_click_running | 点击后：1高风险/1待复核、模拟警告、发现风险1、整改建议/位置/证据；侧栏热源操作带“1”角标。 | 正常 |
| 45 | 34_after_run_viewport | 与 33 完全相同（sha `47a583d6…`）。 | 重复帧，无新画面 |
| 46 | 35_after_run_top_scrolled | 滚回顶部：三步开始 + 未接入视觉模型黄条 + 本地权重黄条；hero占首屏。 | 问题 UX-02/12 |
| 47 | 36_result_risk_simple_1440 | 简单风险结果，同 33 的右栏首屏（一张风险卡+登记表开头+按钮）。 | 正常；UX-13 |
| 48 | 37_result_risk_simple_scroll1 | 滚到风险卡下半：位置/时间/证据/建议→登记表提醒→查看按钮。 | 正常；UX-13/14（重复建议） |
| 49 | 38_result_risk_simple_scroll2 | 与 37 同 hash。 | 重复帧，无下屏 |
| 50 | 39_trace_risk_1440 | 风险思考块：最终判定“需人工复核 mock_simulated_output_not_confirmable”，同屏 guard auto_decision_allowed 是 / needs_human_review 否 / status simulated / coverage covered_weak。 | 问题 UX-06 |
| 51 | 40_result_risk_expert_1440 | 专家风险结果：1/1、系统把握45%、位置/时间/证据/建议、规则与案例依据折叠。 | 正常 |
| 52 | 41_result_risk_expert_scroll1 | 继续：规则与案例依据折叠→登记表与相容性提醒（中风险同柜）→按钮。 | 正常；UX-13 |
| 53 | 42_result_risk_expert_scroll2 | 与 41 完全相同（sha `b2c3ba98…`）。 | 重复帧，无下屏 |
| 54 | 43_mobile_390_first_reload | 390 刷新首屏：顶栏竖排“景分析”，模式药丸被截“模拟模”，花费药丸占满；底部横向滚动条；三步卡挤。 | 问题 UX-01/02 |
| 55 | 44_narrow390_desktop | 与 44_narrow390_home 同 hash：390 首屏（同样顶栏/裁切/横向滚动）。 | 问题 UX-01；重复帧 |
| 56 | 44_narrow390_home | 同 55（sha `6a2051eb…`）。 | 问题 UX-01 |
| 57 | 45_narrow390_benchmark | 390 模型评测：顶栏竖排/右侧裁、“模型评测”标题和说明，控件纵向；横向滚动条。 | 问题 UX-01 |
| 58 | 45_narrow390_records | 390 分析记录：同顶栏、记录卡（两条）和按钮被右侧裁切；横向滚动条。 | 问题 UX-01 |
| 59 | 45_narrow390_settings | 390 模型设置：同顶栏；提示词/未检测到视觉模型卡；横向滚动。 | 问题 UX-01 |
| 60 | 45_narrow390_stream | 390 监控流：同顶栏；URL 输入/品牌模板/通道码流等纵向；横向滚动条。 | 问题 UX-01 |
| 61 | 46_narrow360_home | 360 首屏：顶栏更窄、竖排“景分析”、药丸被裁、三步卡占满 800 高，上传区仍在屏外。 | 问题 UX-01/02 |

## 5. 交给实现者的可接活清单

> 只列可落地条目；P0 没有。每个条目含文件范围与“改成什么样算完”。验收必须在 1440×900 + 390×844 + 360×800 真浏览器重拍；并保留现有 r892/r893 回归（`tests/test_ui_wave2_r892.py`、`tests/test_profiles_wiring_r893.py` 等）。本报告未改代码。

### P0（无）

- 本轮 61 张里没有看到“主流程必死 / 会让人做错安全决定 / Key 或隐私被展示”的证据；不为凑数造 P0。已知功能缺口（真 RTSP、真风险评测、视频不进记录）如要升 P0 属产品/验收决策，不在本轮 UX 发现内。

### P1（建议按此顺序接）

1. **UX-01 手机顶栏** — 文件：`ui/index.html`（`@media(max-width:760px/640px)` 659-712；`.page-name` 121；`#costPill` 825；topbar 898-909）。
   验收：390×844/360×800 的 6 个 tab `scrollWidth<=innerWidth+1`；顶栏文字不竖排、不裁切；模式/帮助仍可点；`mobile_settings_no_horizontal_overflow` 仍 PASS。可在 `ui_wave2_r892_verify.mjs` 加 `mobile_topbar_not_wrapped`。
2. **UX-04 打开记录落点** — 文件：`ui/index.html`（`openAnalysisRecord` 5362-5367；`switchPage` 2070-2073；`focusResult` 2091-2093）。
   验收：1440×900 从“分析记录→打开”后 500ms 内视口可见记录标题与“发现风险/待复核”摘要（top ∈ [0,300] 且 < innerHeight）；键盘焦点在结果区；加浏览器回归 `record_open_shows_result_on_desktop`（当前会失败）。
3. **UX-05 mock 口径** — 文件：`src/agents.py`（1524-1526、1657-1693）；`ui/index.html`（5437-5441、`renderThinking` 5405-5432）；如需报告口径改 `app/server.py` 报告生成/`render_report`（先 grep “模型调用：”）。
   验收：mock 下分析过程整页不出现“模型调用失败”；顶部“尝试 0 次/未降级”与时间线、报告一致（“模拟调用 N 次（未真实调用）”）；真实失败分支不改语义。加单测：`use_llm=false` + candidates 的 conflicts 不含“失败”。
4. **UX-06 最终判定 vs guard** — 文件：`ui/index.html`（`renderThinking` 5405-5436，重点 5431；可选后端 `app/server.py` 给 effective 字段）。
   验收：最终判定为 `human_review_required`/`record_only` 时，同屏不再出现无说明的“auto_decision_allowed 是”；显示“生效：否（被闸门/模拟覆盖，原始值 是）”或等价；39 的 state 重拍断言通过。
5. **UX-03 模型入口二选一** — 文件：`ui/index.html`（`#profilesBox` 1398-1438；旧表单 1462-1560；AI 指引 1559-1600；`startUseRecommended` 3844；`goModelSettings` 4442-4448；`applyAiPreset` 一带有 `AI_PRESETS`）。后端一般不需改（r893 已通）；若改应按 r893 的 profiles wiring 测试。
   验收：首页“用推荐模型”一步落到新“添加模型”表单（`#profileFormWrap` 可见、name/base_url/model/protocol 已预填）；设置页只保留一个主 Key 位（旧表单折叠为“高级（兼容 llm_config.json）”）；档案区顶部显示“当前生效模型 + 来源”；新档案保存后状态翻转可见。回归 `profiles_wiring_r893` 全过。
6. **UX-02 首屏收敛** — 文件：`ui/index.html`（917-1010；`renderStartGuide` 4377-4396；`#localWeightsNotice` 917）。
   验收：1440×900 未配置态首屏可见 `#dropzone`/“选择文件”且保留一处“模拟/真实”状态；已配置态三步默认折叠可展开；360×800 首屏出现文件入口；`#startCollapse` 不再只在已配置才出现。需保留 NO-GO / 演示警示（可合并成一行），不能为了精简删掉安全边界。

### P2（顺手清单，单独修或搭车）

- UX-07 `ui/index.html:4563-4567` — `r892Usd`：`$0` / `<$0.01` / 4 位。
- UX-08 `ui/index.html:5004,5014-5028` — done 后把“评测运行中”整块改“评测已完成”。
- UX-09 `ui/index.html:4664-4675,1405,1411` — 默认名称 + 就地错误 `aria-invalid`；换预设/输入清错误。
- UX-10 `ui/index.html:1859-1861` + `app/server.py:77-79` — 去掉“去「模型设置」”自指；与 UX-03 合并入口后自然消。
- UX-11 `ui/index.html:1559-1600,960-961` — 指引补 `llm_profiles.json` 与多模型档案；统一路径/措辞。
- UX-12 `ui/index.html:917` — `#localWeightsNotice` 只在场景/结果页显示完整条，其余页隐藏或 badge。
- UX-13 `ui/index.html` 结果渲染的试剂登记表提醒块 — 与图像风险卡分隔、中性色、“不计入画面风险”，摘要另列。
- UX-14 `ui/index.html` 无风险摘要/空态渲染 — 保留一个徽标+一句声明（含模拟），≤2 处。

## 6. 复现/复核命令（只读，供实现/QA 用）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 本报告用到的静态对照（只读）
Select-String -Path ui\index.html -Pattern '评测运行中|toFixed\(6\)|function focusResult|startUseRecommended|请填写名称'
Get-FileHash ui\index.html,app\server.py -Algorithm SHA256
# 截图哈希/尺寸（只读）
.\.venv\Scripts\python.exe -X utf8 -c "from PIL import Image; from pathlib import Path; p=Path('reports/fusion/qa/ux_reaudit_r894_shots'); [print(f.name, Image.open(f).size) for f in sorted(p.glob('*.png'))]"
# 截图目录 61 张，按 mtime 20:33:14–20:42:31；重复帧见 §2
```

（完）

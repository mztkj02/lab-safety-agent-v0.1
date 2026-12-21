# r856 功能演示视频 · 脚本与交付说明

> 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`  
> 成片：`reports/fusion/DEMO_r856/lab_safety_demo_r856.mp4`  
> 日期：2026-12-21（Asia/Shanghai）｜采集自本机正在运行的真实 GUI 服务 `http://127.0.0.1:8000`  
> 口径：全片只做**功能演示**，不是验收；**整体 NO-GO，不 claim 完成**；准确率相关数字均标注「仅供参考·非验收」。

## 1. 成片规格（ffprobe 实测，2026-12-21）

| 项 | 值 |
|---|---|
| 文件 | `lab_safety_demo_r856.mp4` |
| 时长 | **92.800 s**（**2784 帧 @30fps**，与 22 段时长合计一致）|
| 分辨率 | **1440×900** |
| 编码 | h264（High @L4.0），yuv420p，30/1 fps，CRF 19，无音轨，faststart |
| 大小 | **7,380,743 bytes（7.04 MiB）**，平均 636 kb/s（< 100 MB）|
| SHA-256 | `E8A78F01E12B9B3EACB3E0551FB7ECF9CCB58C32C01EB12ADB487D76A89EB992` |
| 结构 | 片头 1 + 真实界面 20 + 结尾卡 1 = **22 个画面**；内容画面 3.2–4.6 s，片头 4.2 s，片尾 10.0 s |
| 转场 | 片头 0.45 s 淡入、片尾 0.6 s 淡出；场景之间硬切（未加转场）|

ffprobe 原始结果见 `ffprobe_r856.json`；时间轴/字幕的机器可读清单见 `scenes_r856.json`。

## 2. 采集方式（真实界面，不造假）

- **服务**：lead 已启动的 GUI server（`http://127.0.0.1:8000`，HTTP 200，`state.live === true`）。本任务未杀、未重启该服务。
- **浏览器**：Edge headless（`--headless=new` + CDP），视口 1440×900、DSF=1；`Page.captureScreenshot` 直接存 PNG。采集脚本：`scripts/explore_r856.mjs`、`explore2_r856.mjs`、`explore3_r856.mjs`。
- **只读操作**：打开弹窗、在弹窗内滚动、切 9 个 tab、点「最近分析」恢复本地最近报告。**没有**点「保存设置 / 保存权重 / 测试连接 / 回滚 / 确认成立 / 驳回 / 登记 / 删除」等会写 config、写报告或写库的按钮。
- **字幕**：PIL 在真实截图底部叠加（深色半透明条 `#06151a` + 白字/黄字；标题 28px 加粗自适应、说明 20px；左侧黄色编号胶囊）。片头/片尾卡由 PIL 绘制。**界面本身未改造**。
- **数据**：准确率/融合/网关/版本/复核数字都来自页面读取的真实 API 并实时渲染；`/api/model_accuracy` 返回核对为 **23 行 / 4 组**（bbox、confirmed56、risk、throughput）。网关快照时间：`2026-12-21T11:57:03+08:00`（页面显示）。

## 3. 场景表（时间轴 + 屏幕字幕 + 截图）

| # | 起止 (s) | 时长 | 成片帧 | 原始截图 | 屏幕字幕（标题 / 说明） |
|---:|---|---:|---|---|---|
| 片头 | 0.0–4.2 | 4.2s | `cards/00_intro.png` | `—` | **片头：LabScope 功能演示 —— 从一张图，到一条可追溯的证据链**<br>22 个画面 · ≈93 秒 · 1440×900 · 30 fps · 真实服务 127.0.0.1:8000；全片真实界面截图，只加字幕与章节卡 |
| 01 | 4.2–8.8 | 4.6s | `shots/01_home.png` | `shots_raw/01_home.png` | **场景分析 · 首屏先讲清：视觉模型引导 + AI 透明入口**<br>「强烈建议接入带视觉识图能力的大模型」引导卡；待复核 4 条；当前策略版本 v0.9-rules-fast |
| 02 | 8.8–13.4 | 4.6s | `shots/02_ai_overview.png` | `shots_raw/02_ai_overview.png` | **AI 透明总览 · 先亮 NO-GO，再讲能力与边界**<br>数据量 / 标注边界 / VLM 探索性结果一页看完；底部可直达准确率、融合来源与模型网关 |
| 03 | 13.4–17.0 | 3.6s | `shots/03_accuracy_top.png` | `shots_raw/03b_accuracy.png` | **识别准确率（参考）· 23 行 / 4 组，先看口径**<br>pilot15 in-sample、56 张独立确认、风险回溯、吞吐四组；口径不同不可横比，仅供参考·非验收 |
| 04 | 17.0–20.6 | 3.6s | `shots/04_accuracy_8451.png` | `shots_raw/03c_accuracy_8451.png` | **练过 15 张 · 含 Kimi 多路 WBF 84.51%（TP 63 / 71）**<br>同一 pilot15 上选权重 / 方案，in-sample 偏乐观；不是独立测试，仅供参考·非验收 |
| 05 | 20.6–24.2 | 3.6s | `shots/05_accuracy_4674.png` | `shots_raw/03d_accuracy_4674.png` | **新 56 张 · 含 Kimi 多路融合仅 46.74%（TP 255 / 439）**<br>56 张独立确认，GT 为 Kimi AI 预标、未经用户确认；未站住，仅供参考·非验收 |
| 06 | 24.2–28.2 | 4.0s | `shots/06_accuracy_risk645.png` | `shots_raw/03e_accuracy_645.png` | **风险旧题 · 回溯漏报 6.45%（2 / 31，越低越好）**<br>r785 holdout 回溯诊断（已参与设计），保守口径；非独立验收，仅供参考·非验收 |
| 07 | 28.2–32.6 | 4.4s | `shots/07_fusion_overview.png` | `shots_raw/04a_fusion_top.png` | **本地多路融合 / 我的模型 · 8 路内置 + 1 路我的模型**<br>WBF 加权框融合，已启用 5 路、权重合计 4.40；在线可调、只改本地 config、可回滚 |
| 08 | 32.6–36.6 | 4.0s | `shots/08_fusion_controls.png` | `shots_raw/04b_fusion_controls.png` | **每路来源 · 启用 / 停用、改权重、保存权重**<br>写前备份 + 审计记录；探索性配置，不代表已实测或验收通过 |
| 09 | 36.6–40.8 | 4.2s | `shots/09_fusion_my_model.png` | `shots_raw/04c_my_model.png` | **我的模型 · 我的视觉模型 glm-4v-flash：已启用，权重 0.30**<br>标签写明「未实测」；来自「模型设置」，保存后进入融合运行时，但不保证推理已跑通 |
| 10 | 40.8–45.2 | 4.4s | `shots/10_gateway_registry.png` | `shots_raw/05a_gateway_top.png` | **模型网关 / 本地模型发现 · 健康徽标一眼看全**<br>注册表 6 条（启用 4），只做 GET /models 健康探测；本地发现 4 个 Ollama 模型（含 qwen2.5vl:3b） |
| 11 | 45.2–49.6 | 4.4s | `shots/11_gateway_routes.png` | `shots_raw/05b_routes_alt.png` | **路由预览 · auto / local_only × bbox / risk**<br>4 条候选链与降级顺序；local_only 链不经过 DeepSeek API，只读预览不代表实际调用 |
| 12 | 49.6–53.0 | 3.4s | `shots/12_settings_top.png` | `shots_raw/06_settings.png` | **模型设置 · 视觉模型接口配置**<br>服务商预设、base_url、模型名、API Key、图片传参格式；默认环境变量优先 |
| 13 | 53.0–56.6 | 3.6s | `shots/13_settings_save.png` | `shots_raw/06b_settings_scrolled.png` | **模型设置 · 保存设置 / 测试连接 / 运行环境**<br>保存后把当前视觉模型写入「我的模型」；当前 Key 来自环境变量，页面不回显 Key |
| 14 | 56.6–60.8 | 4.2s | `shots/14_events_queue.png` | `shots_raw/07_events.png` | **事件复核 · 待复核队列 4 条，逐条看原因与证据**<br>确认成立 / 驳回误报 / 改类型；必须填复核人，操作留痕、原始报告保留 |
| 15 | 60.8–65.2 | 4.4s | `shots/15_versions.png` | `shots_raw/08_versions.png` | **策略版本 · 当前 v0.9-rules-fast，已过闸版本可回滚**<br>v0.5 / v0.7 / v0.8 提供「回滚到此版本」；当前版本仍待人工验收 |
| 16 | 65.2–68.8 | 3.6s | `shots/16_trace.png` | `shots_raw/10_trace.png` | **分析过程 · 逐 Agent 看输入、工具调用与分歧**<br>恢复最近一份 mock 模拟报告（2026-12-11）；仅演示界面流程，不是真实识别结果 |
| 17 | 68.8–72.4 | 3.6s | `shots/17_report.png` | `shots_raw/11_report.png` | **分析报告 · Markdown 预览 + JSON 导出**<br>同一份 mock 模拟样例；正文明确标注模拟结果，不可作为真实识别结论 |
| 18 | 72.4–76.0 | 3.6s | `shots/18_bbox.png` | `shots_raw/12_bbox.png` | **框选纠错 · 在原图 / 视频帧上改 YOLO 标签**<br>拖动框选 → 填原标签 / 正确标签 / 提交人；待人工确认后才生效（当前为恢复样例） |
| 19 | 76.0–79.2 | 3.2s | `shots/19_feedback.png` | `shots_raw/13_feedback.png` | **纠错反馈 · 43 条纠错案例，沉淀新策略草案**<br>选风险类型 → 填正确类型 / 等级 / 说明 → 提交并生成策略草案 |
| 20 | 79.2–82.8 | 3.6s | `shots/20_inventory.png` | `shots_raw/09_inventory.png` | **试剂登记 · 登记 / 更新 + 4 条相容性提醒**<br>名称、危害类别、存放位置、别名与备注；相容性为规则推理，不是模型判断 |
| 结尾 | 82.8–92.8 | 10.0s | `cards/21_outro.png` | `—` | **真实成绩与边界 · NO-GO，不 claim 完成**<br>练过 15 张 85 分(in-sample) / 新 56 张 47 分 / fresh60 互证 44 分 / 风险旧题漏 6.45% / 1.02 FPS / 完成度 ≈62% / NO-GO |

## 4. 需求覆盖对照（9 项）

| 需求 | 画面 | 画面里实际可见的关键内容 |
|---|---|---|
| 1) 首屏（场景分析页）：视觉模型引导卡 / AI 透明入口 | 01 | 引导卡「强烈建议接入带视觉识图能力的大模型…」+ 已检测到 `glm-4v-flash`；右上「AI 透明：能力与边界」入口；值班总览（待复核 4 / 需关注告警 0 / 系统状态 在线）；左下版本 `v0.9-rules-fast` |
| 2) 打开 AI 透明总览弹窗 | 02 | 顶部红色 **NO-GO · 未独立验收** 横幅；已检测到 `glm-4v-flash`；能力与边界快照；数据量/标注边界；VLM 视觉标框探索性结果；底部四入口（识别准确率/融合来源、模型网关/本地发现、刷新、接入视觉模型） |
| 3) 「识别准确率 / 融合来源」弹窗（`aiOverviewModelRef`）：23 行 / 4 组；含 Kimi .8451、56 .4674、risk 6.45%；再滚到「本地多路融合 / 我的模型」（启用 / 权重 / 我的模型） | 03–09 | 03 表头+口径；04 行 8「含 Kimi 多路 WBF（当前 config 默认）**84.51%**（TP 63 / 71）」；05 行 14「含 Kimi 多路融合 **46.74%**（TP 255 / 439）」；06 行 20/21「**6.45%**（2 / 31）」（r785 holdout 回溯）与行 22「60/60 · 1.02 FPS」；07 融合概览「内置 8 路 · 我的模型 1 路 · 已启用 5 路」；08 每路「启用/停用 + 权重 + 保存权重」；09「我的视觉模型 · glm-4v-flash」未实测/已启用/权重 0.30、可开关；05b 融合摘要含「我的视觉模型 · glm-4v-flash · 0.30」 |
| 4) 模型网关 / 本地模型发现：健康徽标、本地发现（Ollama 模型）、路由预览 | 10–11 | 10 注册表 6 条（启用 4）·ok 6·needs_key 0·unreachable 0·missing_weights 0；6 张条目卡带 `ok 健康可用` 徽标；「本地发现 4 个模型」含 `qwen2.5vl:3b`（视觉候选）、`qwen2.5-coder:7b`、`qwen3:8b`、`qwen3:4b`；11 路由预览 4 条 `auto·bbox` / `auto·risk` / `local_only·bbox` / `local_only·risk` + 融合摘要（我的视觉模型 0.30）|
| 5) 模型设置页（`#tab-settings`）：视觉模型配置 / 保存 | 12–13 | 12 服务商预设「智谱 GLM」、base_url `https://open.bigmodel.cn/api/paas/v4`、模型名 `glm-4v-flash`、API Key「已配置（留空保留）」、base64 图片格式；13 滚动到「保存设置 / 测试连接」、Key 来源环境变量提示、运行环境（真实模型 API）|
| 6) 事件复核页（`#tab-events`）：复核队列 | 14 | 「显示 4 条事件，待复核队列 4 条」；每条有原因（abstain / low_confidence）与证据、处理建议；操作「确认成立 / 驳回误报 / 改类型 / 查看详情」；复核人输入框；记录标「模拟结果」|
| 7) 策略版本页（`#tab-versions`）：版本 / 回滚 | 15 | 当前生效 `v0.9-rules-fast`（审批 pending_api_evaluation）；`v0.5 / v0.7 / v0.8` 已过闸并带「回滚到此版本」+「晋升为当前策略」；`v0.9–v0.12` 草案；`v0.3/v0.4/v0.13` 待人工验收 |
| 8) 其它页快切：trace / report / bbox / feedback / inventory | 16–20 | 16 分析过程（场景感知 / 风险分析 / 证据复核 Agent + 工具调用）；17 分析报告（Markdown 正文 + 下载按钮）；18 框选纠错（`synth_ppe_missing_02` 原图 + 框选表单）；19 纠错反馈（43 条纠错案例、另有 12 条空转已排除）；20 试剂登记（表单 + 4 条相容性提醒，标注「规则推理，不是模型判断」）|
| 9) 结尾卡「真实成绩与边界」 | 21 | 练过 15 张 **85 分**（84.51%，in-sample）/ 新 56 张 **47 分**（46.74%）/ fresh60 互证 **44 分**（.4434/.4339）/ 风险旧题漏 **6.45%**（2/31）/ **1.02 FPS** / 完成度 **≈62%**；红框 **NO-GO · 不 claim 完成**；「硬线未达：独立测试 mAP@50 ≥ 90% 远未达到；其余数字均为探索性结果，仅供参考·非验收」 |

## 5. 如实标注与边界（重要）

- **16–18 三幕是 mock 模拟样例**：点「最近分析」= `GET /api/latest`，返回的是 2026-12-11 11:00:59 的 **mock 模拟报告**（`sample_id=synth_ppe_missing_02`、`model=mock`、`analysis_mode=multi_agent`、`strategy_version=v0.9-rules-fast`；trace 里还有一行「风险分析 Agent 的模型调用失败，已回退为规则默认等级」）。因此这三幕字幕明确写「**mock 模拟报告（2026-12-11）；仅演示界面流程，不是真实识别结果**」，17 幕写「正文明确标注模拟结果，不可作为真实识别结论」。**没有把 mock 画面当真实成绩。**
- **没有在 GUI 里新跑分析**（避免写 `reports/`、避免调用真实 VLM）；「场景分析 / 报告 / 过程 / 框选」展示的是 `GET /api/latest` 恢复的最近报告，原样保留页面上的「模拟结果」标记。
- **事件复核**队列里的记录在页面上标「模拟结果」；本片只展示队列与操作入口，**未提交任何复核**（未点确认/驳回/改类型）。
- **准确率口径**（页面与字幕一致）：84.51% 是与 Kimi 融合后在**同一 pilot15 上选权重**的 in-sample 结果（偏乐观，不是独立测试）；46.74% 的 GT 是 **Kimi AI 预标、未经用户确认**；6.45% 是 r785 holdout **回溯诊断**（非独立验收，也不等于总体漏报率）；1.02 FPS 是单 key 单时段 paced 实测（非 SLA）。全部「仅供参考·非验收」，口径不同不可横向比较。
- **全片不出现「验收通过 / 已完成 / 达标」**：片头、AI 透明弹窗、片尾三处均有 NO-GO 表述；片尾明确「不 claim 完成」；结尾卡同时列出「独立金标缺失、fresh60 无 gold、吞吐非 SLA、复核与回滚闭环仍有缺口」。
- 数字来源：`/api/model_accuracy`（23 行/4 组，与页面逐字一致）、`/api/gateway_status`、`/api/latest`、`/api/versions`、`/api/events` 等实时接口；收尾结论依据 `reports/fusion/COMPLETION_SCORE_r843.md`、`reports/fusion/fresh60_r835/SUMMARY_r842.md`、`reports/fusion/SOFTWARE_README_r855.md`。

## 6. 成片抽帧验证（QA）

- **每场景中点抽 1 帧** → `qa/frame_00.png … qa/frame_21.png`（共 22 帧，直接从最终 MP4 解码）；拼成 `qa/contact_sheet_22.png`（4×6，1980×2090）并逐格检查：**22 个画面全部有内容，无空白帧、无错误态/离线横幅**。
- **全尺寸回看**（`qa/frame_*.png` 与 `shots/` / `cards/` 源图）：`frame_01` 首屏、`frame_03` 准确率表、`frame_11` 路由预览、`frame_21` 结尾卡、`cards/00_intro`、`shots/05`、`shots/13` —— 字幕清晰、未溢出、无乱码；说明行未被截断。
- **采集健康度**：三轮 CDP 采集（`explore_r856.json`、`explore2_r856.json`、`explore3_r856.json`）的 `errors` 均为空（无 page exception、无 console error）；页面无「读取失败 / 离线演示」类错误横幅；`10_trace` 等页在恢复最近分析后均成功加载出内容。
- **ffprobe 断言**：`h264 / High / 1440×900 / yuv420p / 30/1 fps / 2784 帧 / 92.800 s / 7,380,743 bytes`；时长与 22 段精确帧数合计一致（`Σ round(dur×30) = 2784`）。
- **连续性**：逐场景单独编码到精确帧数（`-loop 1 -framerate 30 -t dur`），再 `concat -c copy` 无重编码拼接 + `+faststart`；不存在 concat 丢时/多时问题（此前用图片 concat 直接转码曾出现 86.4s/102.8s 偏差，已弃用，见 `scripts/encode_r856.py`）。
- **已知呈现取舍**：字幕条覆盖画面底部 106 px；在弹窗画面（03–11）里弹窗页脚按钮（刷新/去模型设置/知道了）被字幕条遮住，但**弹窗正文与表格完整可见**；非弹窗画面的底部免责声明同样被字幕条覆盖，`09` 等页面底部内容截断处均为字幕条所致。

## 7. 文件清单（均在 `reports/fusion/DEMO_r856/`）

| 路径 | 说明 |
|---|---|
| `lab_safety_demo_r856.mp4` | **成片**（92.8 s / 1440×900 / 30 fps / H.264 High / yuv420p / 7.38 MB）|
| `DEMO_SCRIPT_r856.md` | 本文件（脚本、场景表、覆盖对照、QA）|
| `README_r856.md` | 一页速览 |
| `shots/01_home.png … 20_inventory.png`（20 张）| 已加底部字幕条的成片帧（1440×900）|
| `cards/00_intro.png`、`cards/21_outro.png` | 片头卡、结尾「真实成绩与边界」卡 |
| `shots_raw/`（33 张）| 真实 GUI 截图原始素材（含未入片的探查帧）|
| `qa/frame_00.png … frame_21.png`（22 张）+ `qa/contact_sheet_22.png` | 从最终 MP4 抽帧回看 + 4×6 联系表 |
| `scenes_r856.json` | 机器可读时间轴（序号/文件/时长/字幕/原始截图）|
| `ffprobe_r856.json` | ffprobe 实测结果 |
| `concat_r856.txt`、`concat_segs_r856.txt` | 图片 concat 清单（旧方案备查）、段 concat 清单（现方案）|
| `segs/seg_00.mp4 … seg_21.mp4` | 逐场景精确编码的 H.264 中间段（无重编码拼接用）|
| `explore_r856.json`、`explore2_r856.json`、`explore3_r856.json` | 三轮 CDP 采集日志（DOM 文本、滚动位置、错误列表）|
| `scripts/explore_r856.mjs`、`explore2_r856.mjs`、`explore3_r856.mjs` | Edge headless CDP 采集脚本（场景 1–9 / 恢复报告+准确率关键行 / 融合控制+路由构图）|
| `scripts/build_assets_r856.py` | 字幕条 + 片头/片尾卡 + concat + scenes JSON |
| `scripts/encode_r856.py` | 逐场景精确编码 + 无重编码拼接 + ffprobe 验证 |
| `scripts/verify_frames_r856.py` | 成片抽帧 + 联系表 |
| `scripts/write_doc_r856.py` | 由 scenes/ffprobe 生成本文档与 README |

## 8. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 1) 采集（需 GUI server 已在 http://127.0.0.1:8000 运行）——本任务实际已跑过，产物在 shots_raw/
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' reports\fusion\DEMO_r856\scripts\explore_r856.mjs
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' reports\fusion\DEMO_r856\scripts\explore2_r856.mjs
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' reports\fusion\DEMO_r856\scripts\explore3_r856.mjs
# 2) 合成字幕/卡片/时间轴
.venv\Scripts\python.exe reports\fusion\DEMO_r856\scripts\build_assets_r856.py
# 3) 逐场景编码 + 拼接 + ffprobe
.venv\Scripts\python.exe reports\fusion\DEMO_r856\scripts\encode_r856.py
# 4) 抽帧 QA + 联系表
.venv\Scripts\python.exe reports\fusion\DEMO_r856\scripts\verify_frames_r856.py
# 5) 文档
.venv\Scripts\python.exe reports\fusion\DEMO_r856\scripts\write_doc_r856.py
```

## 9. 已知限制

- 这是**静帧演示视频**（每场景一张真实截图 + 字幕），不是录屏动画；无旁白 / BGM；场景间硬切。
- 界面原始中文小字约 12–13 px；1440×900 全屏或 100% 观看清晰，播放器缩小后细节会变小。
- 16–18 幕是 mock 最近报告（见 §5），不代表真实识别；如需真实识别画面，应在允许写 `reports/` 与调用真实 VLM 的前提下另跑一次分析后重录。
- 融合权重 / 网关路由均为**只读展示**：本片没有实际修改权重、启用/停用、保存设置或回滚（避免改动状态/config）。
- 弹窗页脚被字幕条遮挡（§6），不影响正文；如后续需要保留页脚，可把字幕条改为「缩放画布 + 下方字幕区」的方案。
- 页面数据随服务实时状态会变化；本片所有数字是 **2026-12-21 11:56–12:02** 采集时的快照。

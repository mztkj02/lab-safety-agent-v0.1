# GPT 写作提纲：详细聊天记录 + 软件进化过程（PDF / PPT）

> **给 GPT 的任务**：基于同目录 `sanitized_chat_log.md`、`evolution_timeline.md`、`sources.json`，生成两份**最终成品**：一份「详细聊天记录 + 软件进化过程」PDF，一份汇报 PPT。你负责叙述、结构、版式与图表；**事实、数字、时间线只用本目录素材能支撑的内容**。
>
> **不要重复已有 25 页结题报告 / 15 页答辩 PPT**：`0a92a32` 已有 `reports/defense/report/lab-safety-agent-defense-report-1218noon.pdf`（25 页，工程结题）与 `reports/defense/ppt/实验室安全风险识别与自进化Agent_结题汇报.pptx`（15 页，答辩）。本次两份成品应是它的**“人机协作实录 + 进化史”姊妹篇**，更重对话、决策、Swarm 过程，而不是重讲验收线。
>
> **建议主标题**：从“能跑”到“可审计”：实验室安全风险识别 Agent 的一周进化实录
> **副标题**：用户 × Lead × 科研团队 Swarm · 1218noon 分支 · 2026-12-10～12-19（脱敏版）

## 0. 红线（先读，不遵守就返工）

1. **整体 NO-GO**：`blind_v1` 冻结单次 FAIL（19 张漏 8，漏报 **42.11%**），真实风险泛化未达标；`blind_v2` 临时标签 **不是金标**、授权 pending、未冻结、**不报准确率**；shelf 仍 **HOLD**；storage 189 份未验收（02:31 仅新增 3 张真实图的 pilot，3 sidecar/3 obs、0 candidate、manifest 未签名）；传感器未接；真实视觉只完成 02:34 的 **2 张合成图 Gate A 低量 canary**（完整 5+2 Gate B 与真实场景识别验收未做）。
2. **四个数字分开写**：ChemEq25 25 类器材 test mAP@50 **0.9859**（1990 年代旧 90 类 0.9161 已因泄漏作废；strict-v2 为 0.6903）；streaming single-case **9.711 FPS**；工程回归 **1044 passed / 2 skipped / 2 xfailed**；真实盲测漏报 **42.11%**。任何“准确率 98.59%”“整体达标/验收通过”的写法都是错误。
3. **临时标签、dev、probe、benchmark、单测数 ≠ 真实风险验收**。`blind_v2` 的 89 yes/36 partial/22 no 与 25 条硬分歧只能写“临时/待人工”。
4. **引语只引 `sanitized_chat_log.md` 中引号内的原话**；摘要/转述不能加引号当逐字。每个关键数字/引语标注 `M:L…`/`T#…`/`git hash`/`报告名+行`，并在页脚/附录列出 `sources.json`。
5. **不编造**：不编造未做的 E2E、不编造盲测准确率、不编造截图、不编造人物/对话、不编造“提速 N 倍”；未做逐 Agent token/成本与串行对照，只能说并行线/提交/发现的问题，不可量化成倍速。
6. **脱敏**：不出现任何 API Key/cookie/token/手机号/邮箱/本地用户名；提到 Key 只写“已脱敏/更换了 Kimi Code Key”。项目路径可保留 `D:\XHHinfo\projects\lab-safety-agent-v0.1`；个人目录用 `~/.dsh/…`。
7. **对失败的诚实**：必须写 blind_v1 FAIL、blind_v2 非金标/授权 0/6、shelf 机理错配与 HOLD、storage 189 份 0 观测（task-29 pilot 仅 3 张真实图/3 sidecar/3 obs/0 candidate/未签名，非验收）、传感器 unavailable、单模型共享/无 per-role、Kimi 429/内存/团队协作摩擦、release 旧包问题、symlink skip、A/B 不显著、forecast 未验收、真实视觉仅 2 张合成图 Gate A（非完整 Gate B/识别验收）。

## 1. PDF 章节与页数预算（建议 32–40 页，A4，中文）

| 章节 | 建议页数 | 内容 | 关键素材/图 |
|---|---:|---|---|
| 0 封面 + 文档说明 | 1–2 | 标题/副标题；写作日期、快照 HEAD `0a92a32`；性质：“脱敏实录+工程复盘，非验收报告”；阅读口径四行（0.9859/9.711/1044/42.11%） | 封面图建议用真实 LabScope 桌面首屏截图（`reports/fusion/gui_screenshot_review_assets/desktop_1440x1000_firstscreen.png` 或 `reports/defense/report/assets/`） |
| 1 执行摘要：这一周到底发生了什么 | 2 | 一段话结论：“原型可跑、可演示、可审计；真实风险验收 NO-GO；工程与协作出色”；6 个阶段各一句；3 条最大教训；1 页“数字边界四象限”图 | 四象限图：工程子目标 PASS（0.9859、9.711、1044） vs 真实验收 FAIL（42.11%）；切勿做成“2 好 2 坏”对称图造成错觉；脚注写口径 |
| 2 缘起：用户如何定义目标与验收线 | 2–3 | 12-10→12-17 用户原话：识别所有仪器+少量试剂 → 95%/5% → 三步架构+调度/仲裁 → 风险模型可配 API Key → 至少 1 FPS → ≥90/<10 → 多模型评审团 → 数据不干净质疑 → 护目镜域规则 | “需求演进时间轴” + 用户头像占位卡片（不出现真人信息）；引语用 `M:L8376`、`L10167`、`L16684`、`L16692`、`L17044`、`L25203`、`L46486`、`L45549`、`L45699` |
| 3 进化阶段一：把指标“降”下来，把评测做可信（12-11～12-16） | 3 | 旧 0.9161 → 近重复发现 → 作废 → strict-v2 0.6903；多路线负结果表；四模评审与数据泄漏排除；11 月自进化闸门前史一句带过 | 时间轴 + 指标对照条形图（0.9161 划掉，0.6903 保留；注释“旧划分泄漏/干净重训”）；`lab_yolo_progress.md` L45-80、L199-222 |
| 4 进化阶段二：护目镜改 warning 与 140 张干净开发集（12-17） | 2–3 | 用户领域裁决；“四模复核抓两漏洞”；从 39.8% 误报压到 24.6%、Macro F1 .526→.565、条件漏报 9.1%、690 passed；真实 EHS 45 张复核与 27 争议/8 high；检测仍 0.7790 的诚实交代 | 漏斗/流程：341 Commons→145 候选→140 dev（22 合成风险 +118 正常）；指标 before/after 柱状图；注明 dev，非盲 |
| 5 进化阶段三：Swarm 启动、ChemEq25 0.9859、blind_v1 FAIL（12-18 00:00–10:30） | 4–5 | ①用户 01:43–02:26 发起群聊的原话；团队聊天室 02:58 上线与 7 人创始名册；②ChemEq25 v3 干净 0.9859 + 49 张近重复审计 0.9863；③streaming 9.889（事件未触发）→9.711 FPS/事件 PASS；④blind_v1 冻结 19 张、8 FN、42.11%、FAIL、不调参；⑤blind_v2 177→147、Kimi 105、89/36/22、25 硬分歧、非金标/0/6 授权 | 两张关键图：a)“0.9859 是怎么被验证的”流程（clean split→test 445→near-dup audit→396 张 0.9863→边界）；b)“blind_v1 19 张结果矩阵”/逐类 recall 0.8 vs 0.5；团队聊天室截图（如有真实截图，无则用文字卡片，不伪造） |
| 6 进化阶段四：队友 v0.13、A/B 与发布审计（12-18 10:30–18:30） | 4 | 用户 10:35 交付线→11:50 拉队友→12:02 融合→12:10 更准更低误报；4306328 保核心（直接替换 123 tests 失败）；A/B 表（A 0/19 漏 vs B 15/18，方向性、混杂）；final_review 三 blocker；forecast 默认关；旧包 release 审计 6 文件/61,569 文件风险→release_next 增量包（verify PASS/874）；LabScope GUI 合并与真实浏览器验收（864/874）；媒体边界/frames junction + 2 symlink skip | A/B 并列条形图（标注“反直觉”：B 误报低 3.7% 但有效样本少/3 失败，不能直接比）；“发布线：旧包归档 vs 增量包”对照；LabScope 真截图（桌面/手机）；表格“验收 864→874”。注意：A/B 不是显著结论 |
| 7 进化阶段五：Shelf/Storage、Key/Pool/GUI 与“可审计”转向（12-18 18:30–24:00） | 5–6 | 按“问题→诊断→修复→证据”讲 4 条主线：①shelf 机理错配→保留+HOLD+审计字段/UI（189 份 0 decision/1 audit）；②storage 提案→adapter 43→旁路负例→统一校验 53→语义加固 64→additive shadow 991 但真实 0→provenance 设计；③GUI/设置：截图审查 F-01/F-02、G1/G3/G4/G5 假通过；override_env 8aaca00；④角色审计：VLM facts/规则判定/确定性复核/代码统筹/本地小模型不可终判 | shelf 决策图（189=140+30+19，唯一变 ehs_023；禁 shelf 推算 TP19→18、漏报 0→5.26%）；storage 演进箭头（设计→43→旁路→53→语义残留→64→0 观测/未验收）；Key/Pool/GUI 修复三列 before→after；可放 LabScope 手机/焦点截图与设置截图（真实 assets） |
| 8 进化阶段六：P0 裁决链、1044 回归与结题（12-19 00:00–02:15） | 3–4 | focused 旁路/R1-R2 实关/不回写 → 50eb060；后置写回 → f942752；Key/Pool/GUI → 6516fb8；1044 passed；0a92a32 既有 25 页 PDF+15 页 PPT；用户 00:38 结题要求、01:47 追问、01:56 下一步、01:58 GPT 交接；02:05 六路新任务（含本素材） | “审计→修复→测试数”时间轴（898→1044）；before/after 判定流（focused 由 confirmed/0.85/无 arbitration → uncertain/second_opinion/完整 arbitration+人审）；1044 测试卡（注明工程回归）；可选放 25 页 PDF/15 页 PPT 缩略图（它们是既有交付物） |
| 9 专题：Teamwork / Swarm 到底做对了什么、哪里翻车 | 4–6 | 组织演化（单 Agent→四模评审/8-agent swarm→群聊插件/共享任务板→多波临时团队）；机制（写范围互斥、只读审计+实现双车、交叉确认、可复现探针、完成回执+可接活清单、Lead 终验/接管）；数据（136→140 team msgs、T# 类型计数、348 个 subagent transcript、创始 7 人→50+ 成员名）；4–5 个真实案例（见下）；踩坑表（私聊不同步、429、内存、假通过、临时标签、写冲突）；效率账本与“不报倍数”边界 | 泳道图（用户/Lead/审计线/实现线/人工裁决）；群聊协议图（认领→开工→进展→完成→可接活清单→交叉确认→Lead 验证提交）；案例卡 4 张；“数据来自 snapshot”脚注 |
| 10 失败的进化：没解决的、不能宣称的、需要人做的 | 3 | 未达标（blind_v1、blind_v2）；HOLD（shelf/storage）；可复现性/边界（release 旧包、symlink、依赖）；模型与验收边界（单模型共享、本地小模型、forecast、连接测试只文本）；人工依赖（25 硬分歧+临时 no 前10、6 家授权、EHS 27 争议/8 high、用户答辩/提交决策）；团队失败模式 | “红/黄/绿”三色状态表；人工输入依赖图（用户→金标/授权→冻结→盲测→验收）；不用“失败 = 全是错”，写“选择不宣称” |
| 11 结论与展望：从可用的 MVP 到可信的第二意见 | 2 | 一句话：工程原型可用、证据链完整；真实风险验收没到线，按真实结果结题；下一步 3 条（独立第二意见异 provider/异族/独立凭据；roles 注册表+预算熔断+shadow A/B；blind_v2 人工金标+授权+单次冻结）；长期价值：可审计、可回滚、不造假 | 路线图 3 步；结尾“致谢科研团队与用户“；可选引用 `M:L65381` 原话 |
| 12 附录 | 3–4 | A 关键数字口径表；B 时间线/提交表（约 25 个关键 commit）；C 引用出处与脱敏说明（指向 `sources.json`/`sanitized_chat_log.md`）；D 术语表（blind_v1/v2、dev、probe、R1/R2、focused、shelf、sidecar、additive/cutover、NO-GO） | 纯表格即可；附录不堆系统 prompt/原始长日志 |
| **合计** | **约 36–44 页**（可按版面压缩到 30+） | | |

**PDF 必备视觉件**：
- 真实截图只从 `reports/fusion/gui_screenshot_review_assets/`、`reports/defense/report/assets/`、`reports/defense/ppt/assets/` 等现有真实素材选，并在图注写“Edge headless 离线演示态/真实截图，非在线分析结果”；**没有的图不要画成截图**，可用示意图但标注“示意”。
- 图表数据全部来自 `evolution_timeline.md` §9，图旁放口径脚注；不要混合 90 类与 25 类检测，不要混合 dev/probe/blind。

## 2. PPT 页序（建议 20–24 页，16:9；每页 ≤ 60 字主文 + 讲稿备注）

| 页 | 标题 | 核心内容 | 图/视觉 | 对应素材 |
|---:|---|---|---|---|
| 1 | 封面：从“能跑”到“可审计” | 副标题：一周进化实录 · 用户×Lead×Swarm · 1218noon | 真实 LabScope 桌面截图做背景/半透明；不露个人信息 | `sanitized_chat_log` §0；`gui_screenshot_review_assets` |
| 2 | 一页看懂：四张牌，一票否决 | 0.9859 / 9.711 FPS / 1044 passed / 42.11% FAIL → 整体 NO-GO | 2×2 四象限，最后一张红色“一票否决”；脚注“口径不同，不可相加” | `evolution_timeline` §0、§9；`reports/defense/ppt/讲稿大纲.md` p2 |
| 3 | 用户的七个关键词 | 识别几乎所有仪器→95%/5%→三步+调度→API Key 可配→≥1 FPS→≥90/<10→Teamwork/Swarm | 词云/时间轴；引用原话卡 | `M:L8376`、`L10167`、`L16684`、`L17044`、`L20654`、`L25203`、`L49824` |
| 4 | 进化总览：六个阶段、一条主线 | 12-10 定目标 → 12-11 首发 → 12-16 评测诚信 → 12-17 领域规则 → 12-18 Swarm/融和/审计 → 12-19 P0+结题 | 横向六段里程碑时间轴，下挂关键数字/commit | `evolution_timeline` §0；git log |
| 5 | 起点：1211noon 与“主动降指标” | 旧 0.9161 被近重复推翻；strict-v2 重训 0.6903；把“可信”放第一位 | 下滑柱状图 + 红叉标注“作废”；下方“多路线负结果入档”小字 | `lab_yolo_progress.md` L45-80 |
| 6 | 12-17：护目镜改 warning，误报 39.8%→24.6% | 用户领域规则；四模复核补 chemical_handling；140 张干净 dev；Macro F1 .526→.565；条件漏报 9.1%；690 passed | before/after 柱状；140=22+118 饼/堆叠条；红色小字“dev，非盲，精确率仍低/试剂 7.1%” | `M:L46486`、`L48670`、`L48686`；`lab_yolo_progress.md` L199-208 |
| 7 | 用户发起 Swarm：把“串行等”变成“并行交证据” | 01:43 swarm it；01:50 群聊 2 Kimi+2 DS+2 Lead；02:05 侧边栏；02:21 进度透明；02:58 首条团队消息；7 人创始名册 | 群聊/侧边栏示意（有真实插件截图则用，否则用真实消息原文卡片，不伪造 UI） | `M:L49736`、`L49824`、`L50031`、`L50167`；`T#1`；team-chat members |
| 8 | ChemEq25 0.9859 是真的吗？——是，但有限定词 | YOLO11n 25 类；test 445/0.9859；49 张近重复剔除后 396 张仍 0.9863；不是风险 accuracy、不是 90 类；接入仅 3/25 类当时能进规则 | 漏斗：3179/893/445 → 去近重复 396 → 0.9863；红色“范围围栏”；“用户质疑→Lead 自审”引语卡 | `M:L53490`、`L53529`、`L53625`；`chemeq25_v3/SUMMARY.md`；`T#7`、`#11`、`#16` |
| 9 | 9.711 FPS：速度 PASS 不等于链通过 | 早期 9.889 FPS 但 PPE 事件不触发→修事件链→fixed2 116 帧 9.711 FPS/p95 29.67ms/event=1 PASS；边界：GT labels、慢路径模拟、sensor unavailable | 速度表 + “仅 benchmark harness”标签；不要做成端到端成绩 | `streaming/benchmark_real_yolo_realtime_fixed2/README.md`；`be522e9`；`ACCEPTANCE_SUMMARY.md` L42-48 |
| 10 | blind_v1：唯一一次真实盲测，42.11% FAIL | 19 张 TP11/FP5/FN8；漏报 42.11%；Macro P/R/F1 .900/.650/.733；逐类 flammable .8/reagent .5；**冻结、不调参、不重跑** | 大红色数字 42.11% / 19 漏 8；逐类条形；脚注置信区间；“NO-GO”印章 | `ACCEPTANCE_SUMMARY.md` L80-105；`M:L636?`不用；`T#23`；`fb4c4d3` |
| 11 | blind_v2：临时标签不是金标 | 177→147 双标→Kimi 105 条第三轮→临时 89/36/22→25 硬分歧；6/6 问路 0/6 授权；freeze=false；不报准确率 | 漏斗+授权 0/6 印章；人工表/联系表小图；红字“非金标，不可冻结” | `T#33`、`#69`；`swarm_blindv2_integrity.md`；`POST_RELEASE_1218NOON.md` L14、L29 |
| 12 | 队友 v0.13 融合：看起来更好，为什么只做备选 | 直接替换 123 tests 失败；A 0/19 漏 vs B 15/18 漏；normal30 A 10% vs B 3.7%（3 失败分母不同）；base64 vs data_uri 混杂；保留 A，B 备份；forecast 默认关闭 | 左右并排 A/B 双表；黄色“仅 dev 单次方向性/不显著/不可比”；“假 spill 17/19”注 | `FUSION_STATUS.md` L4；`AB_MEASUREMENTS.md`；`final_review.md`；`T#34`–`T#37`；`4306328`、`a08097a` |
| 13 | 发布线审计：文档、哈希与旧包 | 旧 zip 6 文件不符/25 项/无插件；同步 61,569 文件/2.51GB；旧包归档；release_next 绑定 `b0ac939` verify PASS/874；仍 NO-GO；symlink 2 skip | 旧包 vs 增量包两栏；红色“verify FAIL→PASS(仅包)”；脚注“旧包同步/依赖未彻底修复” | `RELEASE_AUDIT.md` L9-24、L36-78；`release_next/VERIFICATION.md`；`T#63`–`#73` |
| 14 | LabScope：从“合并 GUI”到真实浏览器验收 | 65c90c2 合并；4f4534f 保留旧报告；81ad30f 拖放/焦点；e423f21 单次触发；4229046 详情保留/媒体边界；864→874；真实 Edge 截图 | 桌面 1440 与手机 390 真截图并排 + 焦点环/触控 44×44 局部放大；小字“离线演示态” | `gui_screenshot_review_assets/`；`gui_focus_touch_fix.md`；`T#42`、`#47`、`#52` |
| 15 | 当“保存成功”是假的：设置/Key/Pool 三连击 | env 覆盖→override_env；掩码 Key 可被发往新 base→Key 守卫；Pool 300s 旧 LLM→配置摘要缓存键；故障“三件套”由一个真实浏览器问题牵出 | 三列 before→after（现象/根因/修复/测试）；真实设置页截图（可选） | `settings_override_fix.md`；`settings_security_hardening.md`；`pipeline_pool_llm_cache.md`；`T#114`、`#121`、`#124`–`#127` |
| 16 | 审计抓出“潜伏的 P0”：focused 旁路与 R1/R2 断链 | focused 可直出 confirmed/0.85/无 arbitration；`evidence_rules=[]` 令 R1/R2 实关；降级不回写；修复：第二意见只 uncertain+完整审计；R1/R2 显式开启；降级写回；189 份影子 0 命中；后置 5 路径统一写回 | 判定链前后对照箭头；红→绿状态；“F1–F4”卡片；时间线 00:02 审计→00:47 50eb060→01:10 f942752→1044 | `focused_review_audit.md` L14-25；`p0_arbitration_fixes.md`；`post_arbitration_audit_fix.md`；`T#120`、`#127` |
| 17 | Shelf/Storage：已知风险，先审计、不冒进 | shelf 保留但 freeze+HOLD；189 份 0 decision/1 audit（ehs_023）；禁 shelf 推算 TP19→18、漏报 0→5.26%；storage：43→53→64 tests，旁路关闭，但 189 份 0 观测；task-29 pilot 3 张/3 sidecar、0 candidate、非验收；provenance 设计 | 流程：189=140+30+19 → 唯一 ehs_023；storage 演进箭头；两枚章“HOLD”“NOT EVALUATED”；task-29 新证据放“补充：pilot”小框 | `shelf_fastpath_decision.md`；`shelf_audit_implementation.md`；`storage_*.md`；`T#70`、`#74`、`#78`–`#105`、`#140` |
| 18 | Teamwork/Swarm ①：机制与规模 | 创始 7 人→53 个非 lead/user 成员名（含大量临时成员）；**141 条**团队消息（`[接活]` 65/`[完成]` 37）；348 个 subagent transcript；可接活清单/互检/任务板/写范围互斥；Lead 终验与接管 | 泳道图 + 协议流程；数字卡（注明是 transcript 数/消息数，不是效率倍数）；成员名册可列少数代表 | `sanitized_chat_log` §0、§6、§7；`evolution_timeline` §11.1–11.2；`task_board.md`；team-chat 02:34:40 快照 |
| 19 | Teamwork/Swarm ②：五个真实协作案例 | ①GUI/设置/Key/Pool 四连击；②focused/R1-R2 三线互证；③storage 负例→修复→再复核；④shelf 保留+审计+HOLD；⑤blind_v2 人工包/对话式引导；可加 Kimi 429 接管 | 5 张case卡（触发→分工→发现→修复→证据→边界）；避免只写“大家很努力” | `evolution_timeline` §11.3；`T#`/`M:L` 引用 |
| 20 | Teamwork/Swarm ③：效率账本与踩坑 | 18:35–01:10 12 提交/6 线/898→1044；23:06–01:10 8 提交；不报提速倍数（无 token/串行对照）；五个坑：私聊不同步、429/上下文、假通过、写冲突、临时标签/子目标误读；内存/额度真实约束 | 两条阶梯/时间带；红黑“踩坑对照表”；“不报倍速”黄标 | `reports/defense/report/README.md` L25、L53；`evolution_timeline` §11.4–11.5；`M:L65381` |
| 21 | 没解决的、不能宣称的、要人做的 | 未达标：blind_v1 42.11%；blind_v2 非金标/0/6 授权；HOLD：shelf/storage（189 份 0 观测；pilot 3 张/3 obs/0 candidate）；未做：完整 5+2 Gate B / 真实场景视觉识别验收（仅 2 张合成图 Gate A PASS）、传感器、per-role、forecast 验收；人工：25 硬分歧+前10、6 家授权、27 争议/8 high；发布：旧包/symlink；团队：Kimi 429/内存/自动补全 8 缺陷 | 红/黄/绿状态表；依赖图（人→金标/授权→冻结→单次盲测→验收）；“按真实结果结题”引语 | `M:L65381`；`ACCEPTANCE_SUMMARY.md`；`storage_additive_shadow.md`；`T#140`、`T#141`；`release_next` |
| 22 | 更好的下一步：从 MVP 到可信第二意见 | 独立第二意见：只对 uncertain/冲突，异 provider/异族/独立凭据，只 facts-only 或只下调；roles 注册表+预算/熔断+dev shadow A/B；blind_v2 人工金标+授权+单次冻结；完整 5+2 Gate B 视觉 canary（当前仅 2 张合成 Gate A）；storage 受控 provenance runner/签名 manifest；shelf 退役仍需全门 | 3 阶段路线图（现在→下一步→验收）；每个配“进入条件/退出条件”；标“未做” | `M:L65381`；`T#130`；`user_api_onboarding.md` 建议；`T#140`、`T#141` 可接活清单 |
| 23 | 总结与致谢：可审计，是这次真正的“进化” | 三句话：工程能跑/证据可查；真实泛化未达标/NO-GO；协作的价值在“让验证并行发生、让问题可见”；致谢用户与团队；欢迎提问 | 大字号结论 + 一句用户/Lead 原话；回到封面视觉 | `M:L65381`；全篇 |
| 24 | 附录：出处/口径/脱敏（可选） | 关键数字口径表；关键 commit 索引；`sources.json`；脱敏说明 | 表格 | `sources.json`；`evolution_timeline` §9 |

> 若要求 20 页以内，可把 18–20 合并为 2 页（机制+案例+踩坑），删/并 12 与 13 为“融合与发布审计”，把 23 与 22 合并；**不要删**第 10（blind_v1 FAIL）、第 11（blind_v2 非金标）、第 21（未解决/人工依赖）与第 20（踩坑/不报倍速）。

## 3. 必讲清单（少一条都不算完整）

**用户侧（尽量原话/要点）**
- 目标与验收线：“识别几乎所有仪器+少量试剂”“95%/5%”“三步+调度/仲裁”“风险模型用户可配 API Key”“≥1 FPS”“≥90/<10”“多模型评审团”“数据不干净”“护目镜改 warning”“准确率是真的吗”。
- Swarm 指令：“swarm it”“群聊 2 Kimi+2 DS+2 你”“进度透明”“侧边栏”“@成员”“可接活清单”“只用中转 DeepSeek 高速版做轻量子任务”“释放内存多开”“你自己判断开多少”。
- 结题与 GPT：“PDF+PPT+真实截图”“重点写 teamwork/swarm”“这就结题了吗/更好的多 agent”“聊天记录+软件进化过程交给 GPT”“GPT 暂不可用→素材准备/人工判决”。

**Lead/团队侧**
- 数字：0.9859（25 类）与近重复 0.9863；9.711 FPS/116 帧/event=1；blind_v1 19 张/8 FN/42.11%；blind_v2 147/89/36/22/25 硬分歧/0/6 授权；1044 passed/2 skipped/2 xfailed；898→1044；旧检测 0.9161 作废→0.6903；dev 39.8→24.6%、.526→.565、9.1%；A/B A0 漏 vs B15/18 漏。
- 修复：focused/R1-R2/仲裁写回（50eb060、f942752）；Key 守卫/Pool 摘要/焦点（6516fb8）；override_env（8aaca00）；storage 旁路（b3c9c2c→466a2cf）；shelf 审计（4fa50e6/cbc78ac）+ HOLD（32eb20e）；frames junction（3d0f32c）；GUI 合并与真实验收（65c90c2、81ad30f、e423f21）；release_next（14bcc6d）。
- 边界：shelf HOLD；storage 189 份 0 观测；task-29 pilot 3 张/3 sidecar/0 candidate/未签名 manifest（非验收）；sensor unavailable；连接测试仅文本、Kimi preset 未真实验收；本地 qwen 不能终判；单模型共享；forecast 默认关、A/B 不显著；旧包问题部分未关；symlink 2 skip。
- 人工：盲测金标（25+10）、6 家授权、27 争议/8 high、答辩/提交决策、GPT 充值、真实模型预算。

## 4. 关键“反误读”提示（建议写进页面脚注/红框）

1. **0.9859 ≠ 98.59% 风险准确率**；它只是 25 类器材检测 test mAP@50，且与旧 90 类 0.9161 是两套数据/模型。
2. **9.711 FPS ≠ 实时风险系统全面通过**；单一 benchmark、GT PPE 标签、慢路径模拟、sensor unavailable。
3. **1044 passed ≠ 盲测通过**；只是默认路径离线工程回归（2 skipped/2 xfailed 保留）；不替代 blind_v1/v2。
4. **blind_v2 的 yes/partial/no 是临时模型仲裁标签，不是金标，不可冻结、不可报准确率**；人工判决表在 02:11 仍未回填。
5. **A/B 不是统计显著结论**：单次、非盲、两 dev 已迭代、image_format 混杂、B 有失败样本；B 的 0.891/FPR .08 是别的数据集，不能跟 HEAD 并列。
6. **shelf 保留不等于认可其标签机理**；ehs_023 是 sample TP，机制为 storage_issue，故加审计并 HOLD 退役。
7. **storage 189 份 0 观测/not_evaluated**；02:31 task-29 的 3 张/3 sidecar/0 candidate 是新 pilot，解决的是“有没有真实 sidecar 样本”，不是“189 验收通过”；manifest 未签名、非 provenance_verified/release。
8. **不改 blind_v1、不调参、不重跑**；不能用新 dev/probe 冒充 blind_v2 金标。
9. **Kimi 配额/429/内存/自动补全 8 缺陷/私聊不同步是真实摩擦**，不要写成“全自动顺畅 swarm”；强调 Lead 催办、接管与终验。
10. **不报“提速 N 倍”**：没有逐 Agent token/成本、无串行对照；只报并行线/提交/测试数/具体避免的返工。
11. **现有 25 页报告/15 页 PPT ≠ 本次成品**；本次是“详细聊天记录+进化过程”的实录版，可引用它们但不可复制成同一内容。
12. **截图真实来源有限**：`reports/fusion/gui_screenshot_review_assets` 为 23:47 快照（ui SHA bb59451…）；`reports/defense/report/assets` 用于后期报告；不要做“在线分析结果”式伪造图。真实在线 HTTP→浏览器 E2E 未由截图线覆盖（`reports/defense/report/README.md` L54）。

## 5. 建议的叙事钩子（每个阶段一句）

- 12-11：“指标从 0.9161 降到 0.6903，不是退步，是第一次学会不骗自己。”
- 12-17：“用户一句‘有的实验不需要护目镜’，让系统第一次把‘警告’和‘风险’分开。”
- 12-18 01:50：“用户要求：‘两个 Kimi、两个 DS、两个你’，一个群聊，像真正的科研团队。”
- 12-18 09:46：“‘这个准确率是认真的吗？’——0.9859 是真的，但它只是 25 类器材，不是风险识别。”
- 12-18 12:06：“‘测试二者性能，把它的核心先当备选’——融合不是拿来主义，A/B 后 A 留默认、B 进备份。”
- 12-18 23:12：“一个负例探针：未经校验的观察能绕过 load_sidecar 进入 facts；于是有了 43→53→64 测试和 zero-observation 的诚实。”
- 12-19 01:10：“focused 不再能直出 confirmed；R1/R2 真开了；降级写回了；1044 passed——但 blind_v1 仍是 42.11% FAIL。”
- 12-19 01:51：“‘不是所有问题都解决了。’ 能结的是真实、可复现的工程结题，不是验收达标。”
- 12-19 02:06：“GPT 暂时不可用；那就先把素材准备到一流水准，等 GPT 回来直接写。”

## 6. 交付前 GPT 自检

- [ ] 读完 `sanitized_chat_log.md`、`evolution_timeline.md`、`sources.json`；每个数字能在 `sources.json` 找到对应来源/行。
- [ ] 有 6 阶段时间线 + 至少 8 个问题→诊断→修复→证据案例 + 至少 4 个 Swarm 真实案例 + 踩坑/人工依赖。
- [ ] 四个数字口径正确、红框/脚注齐全；没有“整体通过/风险准确率 98.59%/全部解决”。
- [ ] 引语与素材引号一致；摘要没有加引号冒充原话；没有编造截图/人物/对话。
- [ ] 脱敏扫描：无 Key/token/cookie/手机号/邮箱/个人姓名/不必要路径；无“交办/待核”等内部行话残留（面向老师的最终稿建议去掉内部黑话，保留角色名与事实；如需保留 “Swarm/可接活” 请用自然表述）。
- [ ] PPT 每页有讲稿/备注；图表有口径脚注；页数/字号/版面适合投屏；PDF 有封面、目录/页码、页脚、书签、来源附录。
- [ ] 文末注明：基于快照 `0a92a32` 与 2026-12-19 脱敏素材；整体 NO-GO。

---

*本提纲只负责“怎么讲”；事实约束在 `evolution_timeline.md` 与 `sources.json`。最终标题、配色、字体与版式由 GPT 自主发挥。*

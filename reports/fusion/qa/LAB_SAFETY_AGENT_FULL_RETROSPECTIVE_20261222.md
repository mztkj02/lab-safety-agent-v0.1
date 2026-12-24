# lab-safety-agent 工科导论开发全流程复盘

**最终主文档 · `LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222`**

> **r906 最新补记（2026-12-24 04:15，Asia/Shanghai）｜先看 §17。** 交付多账号账密登录、OP/管理员/成员三层权限、多端会话、在线名单、统一操作审计、首次空库 OP 向导与远程通道加固。**r906 专项 98 passed**；**全量 4,490 passed / 2 skipped / 7 failed**（6 个旧基线失败 + 1 个负载偶发，隔离重跑 1 passed），**不是全绿**。Token 04:15 快照 **19,889,295,522（19.89B）/79,010 条 /1,007 会话（子智能体 995）**。整体仍 **NO-GO**，无独立验收。

> **v2.2 最新（2026-12-22 08:10）｜先看 §15.6。** 用户追加真测：**本地 MediaMTX RTSP 协议实测通过**（非真摄像头；3 帧、stop 0.26s、但按含建连墙钟 fps=0.506 的 `meets_1fps=false` 如实记录）；**VLM 默认 `/api/analyze` multi_agent 全链成功**：glm-4v-flash 真实 5 次调用、13,071 tokens、36.39s、HTTP 200、无 fallback/analysis_errors。**最终全量 4294 passed / 2 skipped / 6 warnings in 193.58s**。已 push `origin/1221night`。

> **v2.1 最新（2026-12-22 07:50）｜先看 §15.5。** 用户 07:13 点名的 1–5 项已做：UI4-18 旧报告/PDF 回填、UI1-02 retention 自动清理、真浏览器 E2E、真 VLM E2E（glm-4v-flash）、模拟流 E2E；并修 r930 遗留 EA-11。**最终 4293 passed / 2 skipped / 6 warnings，证据链 135 passed / 0 xfailed，代码 HEAD `dab1725`。** 下方 v2.0 增补（04:00）保留为上一时点。

> **v2.0 增补（2026-12-22 04:00）｜先看第 15 章。** 用户 01:37 要求把还没修的都修完；01:37–04:00 完成 P2 334 条处置（305 fixed / 21 already_fixed / 8 wontfix / 0 handoff）＋残余 P1/E2E 修复。当前全量 **4273 passed / 2 skipped / 6 warnings**，证据链 **0 xfailed**。第 1–14 章与附录 A/B.1–B.5 保留 00:40 基线，其中“P2 少量顺带修、3736 passed、2 xfailed”等是历史，当前状态以 §15 为准。

| 项目 | 内容 |
|---|---|
| 文档版本 | **v2.2 终稿**（v2.0∈04:00、v2.1∈07:50；v2.2 追加 07:55–08:10 真 RTSP 协议实测 + VLM 默认全链 success，**以 §15.6 为最新**） |
| 项目 | lab-safety-agent v0.1（工科导论课程项目） |
| 工程终态 | 分支 `1221night`，HEAD **`38c02d9`**（RTSP E2E test；前有 `dab1725` follow-up、`8101ee2` P2、`2edce92`、`fc97d37`）；已 push origin/1221night |
| 回归终态 | **最终 4294 passed, 2 skipped, 6 warnings, 193.58s，exit 0，0 xfailed**（`full_pytest_final_v22_r896.txt`，含新增 RTSP E2E test）；证据 r940 OWN 5 文件 **33 passed / 0 xfailed**、相关 141 passed；v2.1 的 4293 与 135 为上一时点 |
| 数据截点 | v1.2 00:40；v2.0 04:00；v2.1 07:50；**v2.2 增补 2026-12-22 08:10（Asia/Shanghai）** |
| 一句话结论 | 工程可信度显著提升、融合研究有真实探索价值；但**没有独立测试集、四条硬线无一按独立口径达标，整体自评约 62%，NO-GO**。 |
| 性质 | v1.2 为 00:40 基线；v2.0 §15 是 04:00 P2 清零；v2.1 §15.5 是 07:13 follow-up；**v2.2 §15.6 是真 RTSP 协议 + VLM 默认全链实测（已 push 1221night）**。无 API key/cookie/学号/姓名/用户名/内网地址 |

## 怎么读

1. **先分清三件事**：工程是否可运行可信（看第 2、9 章）、模型在没见过的数据上是否够准（看第 3、4 章；答案是“没有独立证据”）、研究上有没有新东西（看第 5、6 章）。三者不能互相替代。
2. **所有“准确率”都带五件套**：尺子名（旧 GT v1 / GT v2 / pilot15 / r785）、n 与分母、in-sample 还是回溯、是否独立、能不能验收。缺一项就不要引用。
3. **以终态为准**：`2edce92` + `3736 passed` + P0 5/5、P1 91/91 ID（87/87 去重）、UX P1 6/6 已修。写作过程中出现过的“第二轮未 commit”“3585 passed”等是**中间快照**；`RETRO_CHAT_DIGEST` 校正后的日期与 commit 优先于被它纠正的旧说法。
4. **“已修”≠“已验收”**：已修 = 有 FIX 报告 + 相关 pytest；3736 passed 是当前测试集下的回归状态，不是外部有效性或安全认证。P2 334 只少量顺带修，不能说“430 条全修完”。
5. **图不表示准确率上升**：文中的图是开发进步与账本（审计、修复、测试、token），不是模型能力曲线。in-sample 上换权重、换阈值、换 GT 的“涨跌”不能画成泛化进步。

**建议阅读路径**：10 分钟看 [执行摘要](#0-执行摘要) + 第 4 章；30 分钟加第 1、7、8 章；答辩前看第 12 章；要查某个 bug 看第 6 章、附录 A；要复核数字看第 8 章和附录 B。

---

## 目录

| 章 | 标题 | 讲什么 | 建议 |
|---:|---|---|---|
| 0 | [执行摘要](#0-执行摘要) | 一页结论、10 个数字、不能说的话 | 所有人先看 |
| 1 | [全流程编年史与弯路](#1-全流程编年史与弯路) | 10-25 → 12-22 00:40；五幕、日期校正、12-20 断档补回 | 想理解“为什么会这样” |
| 2 | [系统端到端流程与硬门](#2-系统端到端流程与硬门) | API→事实→规则→证据→判官→告警→人审；状态机、预算、视频/流边界 | 工程/答辩 |
| 3 | [数据资产与标签来源](#3-数据资产与标签来源) | 图池、GT 来源、许可、数据债务 | 评估可信度 |
| 4 | [准确率真相与独立测试集](#4-准确率真相与独立测试集) | 没有独立测试集；逐条数字与 CI；为什么不能验收 | 最关键 |
| 5 | [研究成果：多路融合与 Kimi / DS 接入](#5-研究成果多路融合与-kimi--ds-接入) | 8 源 ≤4 源融合、五组数字条件、单模横评、集成资产 | 讲亮点但别夸大 |
| 6 | [踩坑全集与死路](#6-踩坑全集与死路) | C1–C60 六十条、重要 P2、G 的负结果 | 查 bug / 免重踩 |
| 7 | [Swarm / teamwork 发现](#7-swarm--teamwork-发现) | 制度怎么来的、28 路审计、协议审计与弯路 | 方法论文 |
| 8 | [模型与 Token 账本](#8-模型与-token-账本) | 15,037,564,742 总账、22 个 provider-model 全表、按天、主/子、口径警告 | 复核对账 |
| 9 | [QA、测试与提交演进](#9-qa测试与提交演进) | 1356→3585→3736；先红后绿；commit 与分支真相 | 工程可信度 |
| 10 | [UX 与反人性设计](#10-ux-与反人性设计) | 61 张截图、14 条、8 节点、验收尾巴 | 产品/答辩 |
| 11 | [安全与隐私残余风险](#11-安全与隐私残余风险) | 已堵口子、仍留风险、披露口径 | 安全/发布 |
| 12 | [路线图与答辩 10 问](#12-路线图与答辩-10-问) | 四条硬线现状、补实验、样本量、10 问 | 答辩 |
| 13 | [多路草稿比较与校勘](#13-多路草稿比较与校勘) | 覆盖矩阵、冲突裁定、各路线独家内容 | 想知道稿子怎么合 |
| 14 | [附录索引](#14-附录索引) | 附录 A 430 条名录、附录 B 复现与术语 | 查阅 |
| 15 | **v2.0 增补：P2 清零与残余修复** | **当前终态（优先看）**：305 fixed/21 前修/8设计、4273 passed、0 xfailed、未做边界 | 复核最新 |
| A | [附录 A：r896 审计 430 条完整名录](#附录-a-r896-审计-430-条完整名录) | P0 5 / P1 91 / P2 334 逐条 | 查缺陷 |
| B | [附录 B：复现命令、自检与术语表](#附录-b-复现命令自检与术语表) | 命令、关键数字自检、术语 | 复核 |

---

## 0 执行摘要

**200 字结论。** 我们用约两个月把一份课程作业做成了一套可运行、可配置、可审计的实验室安全分析研究原型：支持用户自配模型、多源融合、视频/监控流独立分析入口、证据链、预算门与人工复核（单图走完整主链；视频/流是独立旁路，不走主链、不进分析记录），并用 28 路并行审计扫了约 7.38 万行代码。工程终态修完 5 个 P0、91 个 P1 ID（87 个独立问题）、6 个 UX P1，全量回归 3736 passed。但四条硬线没有一条能按独立口径宣称达标：**没有独立、干净、人工 gold 的测试集**，bbox 主口径是 in-sample AP50 .3984，风险 6.45% 的 Wilson 上限 20.72%。所以结论是**研究原型、完成度自评约 62%、NO-GO**；这既肯定工程与探索，也不把探索说成验收。

**10 个必须记住的数字（每个都带口径）。**

| # | 事实 | 数字与口径 |
|---:|---|---|
| 1 | 项目起点与跨度 | 首条项目人类指令 **10-25 20:09:39**（不是 10-24 会话创建）→ 12-22 00:20:44；19 个有主线活动的日期、5 个有人主会话、主线人类指令 **635 条**（去重；原始 655） |
| 2 | 开发会话账本 | **881 个相关会话**（12 主 + 869 子）、assistant 消息 59,748 条（59,736 条带 usage）、**totalTokens 15,037,564,742** = input 322,424,091 + cacheRead 14,666,997,382 + output 48,143,269；cacheRead **97.54%** |
| 3 | 审计与修复 | 28 路、约 **73,800 行**快照；原始 **430 条**（P0 5 / P1 91 / P2 334，P1 含 4 组重复）；终态 P0 **5/5**、P1 **91/91 个 ID（87/87 独立）**、UX P1 **6/6** 已修；P2 334 只有少量顺带修 |
| 4 | 回归与提交 | **3736 passed / 2 skipped / 2 xfailed**（125.78s）；分支 `1221night`、HEAD `2edce92`（00:39:18，未 push）；过程里程碑 1356 → 3585 → 3736 |
| 5 | bbox 主口径 | 56 张 / GT v2 852 框：**AP50 .3984**（TP 446/852，preds 1424）；GT 是 AI 共识、非人工 gold；56 张已多轮调参，in-sample；离 90% 差 50.2pp；旧 GT 439 的 .4674 与 +3px 的 .4852 已退役 |
| 6 | pilot15 探索上界 | 15 图 / 71 框含 Kimi 最佳 **.8451**（TP 63/71）；同集约 **74,637 次搜索**；pilot15 配方直搬 56 张仅 .3980；无 Kimi 旧默认 .7918 |
| 7 | 风险口径 | r785 回溯 union+zoom 漏 **2/31 = 6.45%**，Wilson 95% CI **[1.79%, 20.72%]**；FP 13/40 = 32.5%；risk71 真模型 16.13% / 复跑 22.58%（FP 62.5% / 67.5%）；全部非独立验收 |
| 8 | 吞吐 | 视频 8 并发 24 帧 **1.042 FPS**；监控流 w24 90 帧 in-stream **1.000 FPS**，含尾 .817、p95 14.86s、max 27.10s；平均贴线、尾部无余量，未连真 RTSP 长测 |
| 9 | 模型横评 | Kimi 单模 **.4044**（旧 GT v1 统一 prompt，88.75s/请求）；DS latest **.1628**（显式 0–1000 措辞 .2360）；Qwen3.8-Omni .3049；GLM-4V-Flash bbox .0000；本地 qwen3-vl:8b GT v2 **.0782** |
| 10 | 多源融合 | 8 源池、≤4 源 WBF + 逐源门控：pilot15 .7918→**.8451**；clean52 .6192→**.6954**；56 GT v2 .3654→**.3984**；旧 GT .4169→**.4674**；dense4 **.2712 < .3077**（反向）；6 源并集覆盖 563/852 = **66.08%**（不是 AP） |

**三件真正做成的事。** ① **把不确定的模型输出关进确定性的安全边界**：默认主链只有一个 VLM 调用阶段，事实候选→规则→证据只可降/驳→三态判定；无证据、门冲突、分析失败一律转人审；告警去抖、预算门、版本化反馈、原子回滚都在。② **把多模型/多源做成可复现的研究资产**：用户自配模型档案、用途路由、连通测试、成本护栏；8 源融合与统一横评给出了“有互补性，但非普适”的证据（dense4 反向是重要负结果）。③ **把“测不准”本身做成诊断成果**：GT v2、覆盖 oracle、20–40px 召回 37.9%、risk CI 上限 20.7%——把失败定位到“极小目标 + 有效分辨率 + 候选源能力”，而不是“再投票”。

**五个研究亮点（均为 in-sample，不是验收）。** 多源融合运行时与互补性证据；真实可用的用户自配多模型接入层；统一横评下的角色适配发现；确定性安全边界 + 可回滚反馈；把测不准量化成诊断。完整数字与条件见第 5 章。

**直说 NO-GO。** 四条硬线（bbox ≥90%、端到端风险漏报 <10%、监控流 ≥1FPS、证据链可追溯可回滚）**没有任何一条能按独立、干净口径 claim 达标**：没有独立测试集，GT v2 是 AI 共识，r785 是回溯集，线上真实反馈 n=0，证据链 EA-08/09 仍 xfail。修复让工程更可信，没有让准确率达标。下一步不是继续在同一批图上刷分，而是冻结配方、建未用池与人工双标 gold、预注册后做一次带置信区间的独立验收。

**不能说的五句话**： “准确率 84.51%/85%”“达到验收/四条硬线达标”“独立测试 AP50 .3984”“漏报 6.45% 已低于 10%”“oracle 66.08% 是准确率/上限”。可以说的是：“在 56 张 GT v2 上 in-sample AP50 .3984，非 gold、非验收；研究原型，自评约 62%，NO-GO。”

---

## 1 全流程编年史与弯路

> 口径：本章以 `RETRO_CHAT_DIGEST_r896.md` 校正后的聊天时间线为主（只计 `source.kind == "user"` 的人类消息；同日同文去重），并吸收编年草稿 A 的早期 git/报告证据。时间截点 2026-12-22 00:40，Asia/Shanghai。

### 1.1 三个日期不要混

- **10-16**：git 里最早的 v0.2，代码前史。
- **10-24 19:22**：旧微信主会话**创建**时间；它当时在聊 DSH 工作区/插件，没有项目指令。
- **10-25 20:09:39**：**第一条项目人类指令**（“先下下来……这个工具是这门课的作业”）。项目真正起点以此为准。
- 10-26 → 11-28 **34 天完全没有主线指令**。项目是脉冲式开发：10-25 一次、11-29 重开、12-10 起连打、12-18 后每日冲刺。

### 1.2 一张总表：五幕与转折

| 时间 | 用户要什么 | 做了什么 / 关键动作 | 最重的弯路或转折 | 当时状态 |
|---|---|---|---|---|
| 10-16～10-25 | 接课程作业，“让系统别自欺” | 读课程 PDF、下载仓库；公开数据 + GLM-4V、84 样本三组对比；10-25 当天完成开题报告 13 页与答辩 PPT 14 页、自测 60 项 | mock 置信 0.42 过 0.35 阈值被标 `confirmed`；基础对照组恒 0 分；AVIF 静默失败 41.9%；`web_` 前缀致 18/43 预测未进指标；重复帧把误报加成 1.0；GT 护目镜标错 | 修 `simulated`、恢复对照、重算指标；仍无真实端到端评估 |
| 11-29 | “先保证基础功能”，给半天重启 | 修 10 处硬伤；试剂按名称/别名的长期记忆、两层相容性、准实时 `stream_monitor.py`、人工纠错 | 真实运行时自主工具调用 **0 次**；自进化让 F1 .50→.40、误报 .14→.42；当天又承认“**之前那个 9.3% 是运气好的一次**”（同配置 9.3/20.9/7.0–16.3） | 102 tests 左右；第一次现场承认指标有水分 |
| 12-03～12-04 | 轻量模型有用吗；钉下“误报漏报 <10%”；分支纪律 | YOLO/护目镜头部裁剪；经验包跨模型横评；建 `CCYX`/`upstream-study`，不动 main | 经验包“+4~7pp”是假增益：59% 收益来自 3 张图、功效 1.5%；阶梯后只剩 +0.5 张（1.2pp），噪声内；“9.3% 运气好”后**撤回明显受益措辞** | 结论：经验包证据不足；YOLO 当一级筛被自己否掉 |
| 12-07～12-08 | 用 teamwork/本地模型“再优化一轮” | Gemini 代理/API 配置；Mirage + ONNX YOLO 流水线 52 用例；历史导入新会话 | 12-07 当天 134 条人类消息里主线只有 13 条（混杂聊）——不要把“全部人类消息”当项目热度 | 还只是零星 teamwork，未成制度 |
| 12-10～12-15 | 识别几乎全部仪器 + 少量试剂；多模型协作；“准确率 90 以上、漏报 10 以下” | 目标扩到仪器全谱；**试剂只凭标签 OCR+登记表，绝不靠瓶色形状猜**；CALD+CTG2.0+HeinSight 12,498 张 37 类、GPU 训练；讨论专家路由 | **mAP@50 91.61% 被当成“都识别对”**：YOLO 物体漏检约 11.53%，端到端风险漏报 25.0%；同天 val 才 .4503；GPU 显存爆/掉驱动 | 训练有进展，端到端仍差很远；专家路由停在思路 |
| 12-16 | “训练集不干净，会不会前面没效果？” | 逐图人工裁决；要求每轮让 Kimi/DS/MiniMax/GLM 评审 | 助手承认“你的担心是对的”：风险部分高估，**0 漏报、0 误报、F1 .844 不能当最终成绩**；很多评测图是海报/非实验室/标签冲突 | 指标可信度转折 1：从“多少分”转问“数据集是谁、干不干净” |
| 12-17 | PPE 口径松动；“图片哪里来的”；继续加强 | 未戴护目镜改警告，GUI 加“是否高危实验”；继续逐图校正 | 风险分级不只是技术，也要场景合理性；PPE 不能被 AI 默认豁免 | 进入“场景合理 + 来源追问”阶段 |
| 12-18 | “这个准确率是认真的吗？”；swarm 群聊制度化；1218noon；合并队友 | 01:43「就像 xqc 那样 swarm it！」起，`team_chat`、`[接活]`、`[完成]`、可接活清单、广播重注入成制度；09:46 报 **blind_v1 漏 42.1%**；合并队友核心导致 **123 项测试失败**，改为只留新模块走闸门；`1218noon` 打包 | 旧 blind_v1 的 11 个 TP 约 **9 个来自 focused 直出 confirmed**，安全修复后旧召回不能继承；第一次 A/B 跑成 mock，明确“不把 0 分当性能结论”并重跑 | 全量 813→850 passed；**首次直接质疑准确率** |
| 12-19 | “离无人值守还差几步”；总攻并授权夜间 swarm | 17:57 回答：只是“能跑通、有护栏、可回滚的研究原型”，**不能当无人值守安全员**；18:03 “do it”，18:07 super mega swarm 8/8；04:48 夜间授权；20:50 问 token 总量 | round651 的 roles/second opinion/trigger shadow/canary **默认 off、未接 pipeline**；blind_v2 未冻结；快眼 RFC 9.2–9.4 FPS 但 R≈49%，热源最高 2/10 | 1356 passed；制度量化（team_claim_audit） |
| 12-20 | “真的比 1218noon 好吗？”“准确率不可靠，要不要拿测试集？” | 20:36 起追问；清旧弱数据 722.9MB + lab-yolo 178GB 旧池（逻辑删 161.35GB；旧池实际释放约 119.1GB，加旧弱集约 0.7GB 后合计约 119.8GB）；**主路改 VLM**：5 路 Kimi 盲评 r785 71 张；开 fresh60 scout | 首个 Kimi 盲评**漏 21/31=67.7%**（auto 13/23），比想象差；DS V2 当晚 12/31=38.7%；fresh60/60b 后来无 gold 且被用；**早期主表漏了整天**，这一天是“看穿指标→转代码审计”的因果桥 | 四条硬线锁死；72h 冲刺开始；仍无 gold |
| 12-21 00:00–15:10 | “多路结合怎么准确率反而不高？”；试 1→4 个方法 | r813/r817/r836/r837；Kimi 授权入融合；GT v2 修尺；SoM/网格/qwen 探索 | **84.51% 只是 pilot15 同集搜索上界**；直搬 56 只有 .3980；oracle 66.08% 不是 AP；qwen 12 张 .3032 → 56 张 .0782；+3px .4852→.3032 | 多个“活的数字”被打回；仍有融合研究信号 |
| 12-21 15:07–18:06 | 把识别→风险链路问清；“实用性和人性有哪些缺漏”；多 Key/多模型/视频/流/思考过程/测试连接/隐私/反馈微调 | 17:15 起续需求到 18:06；**17:58:01 才是“多 API key、按任务用途选模型”的真实原文**；17:58:58 隐私要求；18:01 反馈微调可行性 | 17:37 起逐行翻代码；17:58 A 报首轮代码审计 P0=1/P1=4；承认“统筹调度目前只是半成品、没接在线主流程” | 需求大爆发；为次日总攻定价 |
| 12-21 20:05–21:57 | “都做完了吗”；复扫；连续崩后继续 | 21:08 renderer OOM（旧会话 294MB/98,318 行/1,709 轮）；21:13 新会话接手（`df5eb9e6`）；21:57 最终改向 | 21:56 汇报：risk71 真模型 16.13%、qwen 56/56 .0782、整体 **62% / NO-GO**；**21:57 用户说“准确率先不追求了……逐行逐行代码地查”** | 从“刷数字”转“查代码质量与人性化” |
| 12-21 21:57–23:56 | 找 bug、反人性、该有却没有的功能；继续修；提交新分支 | 22:00 起派工，终态 **28 路 = 第一波 22 + 第三波补漏 6**（22:00 的 15 路只是初始派工快照）；覆盖约 **73,800 行**；430 条；22:48 又崩、归档后补完；23:25 两个 commit 在 `1218noon`；23:56:27 从 HEAD 建 `1221night` | 任意本机 JSON 可读、crop 复检清空已确认 PPE、test 写入 experience、别名子串、VLM 自报试剂；预算/通知/角色“只存不读”；4 组 P1 重复 | 第一轮全量 3585 passed；P0 5/5；仍 39 个 P1 未修 |
| 23:50–00:40 | “都修完先汇报，然后提交到新分支 1221night” | 第二轮修完 39 个 P1；**00:39:18 commit `2edce92`**；00:38 全量 **3736 passed** | 00:36 的快照还写“未 commit”，已被 00:39 取代；此前“1221night 23:20–23:30 建分支”不成立 | 终态：P1 91/91、UX 6/6、3736 passed |
| 00:07–00:46 | 复盘：“事无巨细、留弯路、如实、不要隐私、图出进步” | 4 条专题（tokens/models/process/chatlog）+ A–N 多路草稿 + 图 + 本终稿 | 多路草稿互相校正日期/口径；chatlog 纠正“10-24 起点、12-18 17:55 大需求、1221night 时点、第二轮未 commit”；补回 12-20 | 本文件即这一轮的产物 |

### 1.3 五幕一句话

1. **交作业（10-25）**：先把“仓库现状 vs 作业要求”看清，发现 mock/对照组/口径问题。
2. **补功能（11-29～12-04）**：视频准实时、试剂记忆、相容性、人工纠错；随后被 KPI 化（误报/漏报 <10%）。
3. **追指标（12-04～12-17）**：从“涨了”到“9.3% 是运气”“训练集不干净”“F1 .844 不能当成绩”。
4. **看穿指标（12-16～12-21 08:25）**：从“这个准确率认真吗”“真的比 1218noon 好吗”到“要不要拿测试集”；agent 多次主动泼冷水（blind_v1 42.1%、pilot15 只有探索值）。
5. **逐行查代码与复盘（12-21 21:57～12-22 00:40）**：不追准确率，28 路审计、两轮修复、3736 passed、写 NO-GO 与独立验收方案。

### 1.4 被校正的旧说法（采用 `RETRO_CHAT_DIGEST` 校正版）

| 旧/易错说法 | 校正后的事实 |
|---|---|
| 项目从 10-24 开始 | 10-24 只是旧会话创建；**首条项目指令 10-25 20:09:39**。10-24 的 5 条人类消息是 DSH 工作区/微信等，不算项目 |
| 12-18 17:55 有“多 API key/多模型/按任务用途”大需求 | 聊天里**没有**；真实原文是 **12-21 17:58:01**。12-18 17:45–18:10 只有 18:09:58、18:13:46 两条无关/催办消息；“17:55”是子任务 prompt 的标签串了日期 |
| `RETRO_PROCESS` 主表从 12-19 直接跳到 12-21 | 漏了 **12-20 整天**：94 条人类消息、主线 83（去重 82），含“真的比之前好吗”“要测试集”、清 178GB、主路改 VLM；已补回 |
| 1221night 是 23:20–23:30 建立的里程碑 | `d8d31e7` 23:25:28、`3a7df0d` 23:25:53 当时在 **`1218noon`** 上；`1221night` **23:56:27** 才从 HEAD 创建（用户 23:55:53 后 34 秒）。第二轮 `2edce92` 于 00:39:18 落在 `1221night` |
| 第二轮修复未 commit / 未全量 | 00:39 前的中间快照如此，但 **00:39:18 已提交 `2edce92`**，00:38 全量 3736 passed 已落盘；写作后仍有约 2017 条 dirty（多为复盘材料与未跟踪文件），工作区不 clean |
| 12-19 只是“多 Agent 协同、盲测 v2 准备” | 还漏了 17:55 能力说明→18:03 无人值守→18:07 super mega swarm→04:48 夜间授权这条“为什么继续”的主线 |
| 12-07 项目很热（134 条人类消息） | 134 是**相关主会话全部人类消息**（含 Gemini/代理/壁纸等杂聊）；lab-safety 主线只有 **13 条** |
| “12-21 17:24 续需求” | 这一轮实际 **17:15:10** 开始（UX 人性化），到 18:06 收；20:05 后还有复扫 |
| “9.3% 是 12-04 的” | 9.3%/“运气好”发生在 **11-29**；12-04 的强叙事是经验包 +4~7pp（后被否） |
| “12-16 才知道准确率水” | 12-16 是“训练集不干净”；12-18 09:46 已直问“准确率是认真的吗”；12-20/21 才追成体系 |

### 1.5 聊天量：哪些日子的数字能说明什么

- 5 个“有人的主会话”、**1,027 条原始人类消息 → 去重 961 条**（含同一兼聊会话里的非项目话题）；人工判读的 lab-safety 主线 **655 原始 → 635 去重**。口径：`source.kind == "user"`、同日同文去重、人工剔除无关话题；边界上少 1–2 条属正常。
- 19 个有主线活动的日期。峰值：**12-21 主线 123 条（2 个主会话）> 12-11 99 > 12-20 82 > 12-18 77 > 12-19 67**；最炸的一天是 12-21，不是 12-18。
- 当天有主线指令的主会话数最多为 2（12-08、12-10、12-11、12-21）。RETRO_TOKENS 的另 7 个“主会话”是 12-21 凌晨起的定时/常驻会话，没有人类指令，不计入聊天统计。
- 不要把这里的 961/635 与第 8 章的 15.04B tokens 相加或互校：前者是人类消息，后者是 assistant usage 的 token。

---

## 2 系统端到端流程与硬门

> 主体来自系统草稿 B（逐段读 `app/server.py`、`src/pipeline.py`、`src/mainpath_wiring_r884.py`、`src/dispatcher_llm_r884.py` 等源码后的描述），并与 PROCESS §3 对齐。所有“默认/可选/未接”均按终态 `2edce92`。**默认主链只有一个 VLM 调用阶段**。

### 2.1 先给六句话

1. **不是三个 LLM Agent 投票。** 默认只有一次感知 VLM 调用（`agents.perception.use_llm=true` + `combined_precheck=true`）；风险分析、证据复核、仲裁都是确定性代码（`analysis.use_llm=false`、`review.use_llm=false`）。可选 LLM 分析只能补 `recommendation`，复核只能降/驳。当前策略 `configs/strategy_current.json` = `v0.9-rules-fast`，`evaluation_status=pending_api_evaluation`。
2. **`/api/analyze` 的顺序**：校验 → 预算门 → `PIPELINE_POOL.analyze` → PPE 豁免 → coverage gate → `wire_analysis`（失败兜底 / 判官三态 / routing / 防抖 / webhook）→ usage→cost → 落盘 JSON/MD → 哈希账本 → `import_report` 进 events。
3. **“自动候选”永远不是“已确认”。** `auto_candidate` 不改 status、不写 confirmed；告警记录状态是 `pending_human_confirmation`、`shadow_only=true`。只有人工复核才改事件为 confirmed/rejected/resolved。
4. **默认 `human_review_enabled=true`**；关掉后 human 帧变 `record_only`（只记录、不入队、不告警、不升 auto），复核队列为空。
5. **视频 `/api/video/analyze` 与监控流 `/api/stream/*` 不在主链里**：不走 r884 判官/防抖/events/ledger/PDF，只存在内存 job + `runs/video_r892`、`runs/stream_r892`；所以视频不进“分析记录”。
6. **闭环**：人审（confirm/reject/change-types/note/resolve/undo）→ 反馈 case + 策略草案（可同步 experience）→ 开发集闸门 `dev_metrics.accepted=true` + 确认人 → `/api/promote`；`/api/rollback` 只回退曾经生效的版本，未生效草案走“撤回”。

### 2.2 端到端一张图

```text
浏览器 ui/index.html（12 个 tab：场景分析/分析过程/监控流/分析报告/分析记录/事件复核/
  试剂登记/模型评测/框选纠错/纠错反馈/策略版本/模型设置）
        │ HTTP（Flask create_app）
        ▼
/api/analyze（单图=1 帧）    /api/video/analyze（1FPS，独立分支）
/api/events* /api/feedback /api/promote /api/rollback /api/preferences
/api/profiles /api/settings /api/cost/summary /api/benchmark/* /api/report*
/api/stream/*（probe/snapshot/start/stop，独立分支）  /api/fusion_sources /api/twin
        │
        ▼ 预算前门（start_execution + check_budget → 402）
SafetyAnalysisPipeline.analyze（src/pipeline.py）
  1 _resolve_inputs：图片 1 帧；旧 /api/analyze 收视频时均匀抽 max_video_frames=4
  2 _recognize_frame_items（4 路并行）：YOLO 物品 / OCR 标签 / VLM 物品 / 化学相（可选）
      → fuse_lab_items 几何融合，保留多实例
  3 _analyze_frame（每帧）：
      PerceptionAgent(combined_precheck) → facts(items/relations/spills/obstructions/
          ppe_checks/reagent_checks/zones…)，工具 crop/OCR 按需回填
      → risk_rules.evaluate_risk（7 类视觉风险候选，severity/confidence）
      → RiskAnalysisAgent（默认不调模型，只走规则）
      → EvidenceReviewAgent（默认确定性；可选 LLM 只降/驳）
      → arbitrate_findings（规则 vs 复核 → 最终 status + 仲裁审计）
      → evidence_rules.apply_rules（默认只开 R1/R2，只降不升）
      → 可选：ppe_zoom / SAFETY_RECHECK / SAFETY_FOCUSED_DS_REVIEW
  4 _temporal_fuse 跨帧；可选 sensor_fusion.fuse_events(visual, sensor)
  5 AnalysisReport → _save_report：<sample_id>_report.json + .md
        ▼ 回到 server 的后处理
  ① PPE 豁免  ② coverage gate  ③ wire_analysis：
      analysis_failed 伪 finding → judge_and_annotate → frame_decision
      → 关人审时 human→record_only → AlertDebouncer（仅 auto_candidate）
      → alert_triggered 且 notify_enabled → AsyncNotifier → webhook（仅摘要）
  ④ usage→cost 台账（无 usage = null，不编 0）
  ⑤ 最终 JSON 落盘、重渲染 Markdown、append_run_evidence 哈希链
  ⑥ event_store.import_report → events.sqlite3
        ▼
人工复核 → 状态 + 反馈 case + 策略草案 → /api/promote（需闸门 + 确认人）
        → /api/rollback（仅曾生效版本）
```

**离线研究侧（不进在线主链）**：`bbox_fusion.fuse_sources`（8 源 WBF，只被 scripts/评测调用）、`bbox_methods_r871`（GT v2、SoM/网格）、`e2e_union_zoom_r834`（风险 union+zoom 回溯）、`mainpath_orchestrator_r788` + `alert_escalation`（回放/升级状态机）、`autonomous_risk_shadow`、`abstention_confidence_gate`、`facts_v2_guard → fact_candidate_gateway → facts_v2_rule_adapter`、`extended_hazard_policy`。它们有单测，但 `/api/analyze` 并不直接调用。**在线只跑一条 VLM 主路 + 确定性规则/判官；“bbox 的 AP/oracle/union+zoom/多路融合”不是当前 `/api/analyze` 的效果。**

### 2.3 逐段细节

**（1）进入 `/api/analyze`。** `multipart/form-data`，`file` 必填；后缀 ∈ 图片（jpg/jpeg/png/webp/bmp/gif/tif/tiff）∪ 视频（mp4/mov/avi/mkv/webm）；`MAX_CONTENT_LENGTH=64MB`。其他字段：`scenario`（默认 `chemistry_lab`）、`mock`、`high_risk_experiment`（仅 true/1/yes/on 算 high；缺省 unknown → PPE 缺失被豁免）、`observed_at`、`sensor_events`（≤1000 条）、`camera_id`（≤120 字符；缺省 = 每次上传独立 scope）、消融开关 `no_rules/no_memory/no_review/no_agent_tools`。`normalize_sample_stem` 把空格/括号/# 归一为 `_`、限 80 字符；原文件名存 `original_filename`。**预算前门**：非 mock 时先 `start_execution()` + `_ct01_gate`；预算/单价未知 → HTTP 402 `budget_exhausted`，尚未调任何模型；逐顶层请求 gate 成功后记 usage（depth 防重复）。异常映射：池超时/容量 → 503、`ValueError` → 400、`BudgetExhausted` → 402、其他 → 500（堆栈只进日志）。

**（2）预处理。** `_resolve_inputs` 图片 1 帧；`_recognize_frame_items` 非 mock 且词表存在时，4 线程并行 YOLO / OCR / VLM 物品 / 化学相（HeinSight 可用才生效），`fuse_lab_items` 几何融合。缺词表/权重返回空 + note，不中断。物品事实两处用：注入感知提示词、`registry.set_object_results` 给工具；试剂登记表生成 `inventory_block` 注入提示。**OCR 置信有下限（0.7）；VLM 自报试剂名一律 `vlm_unconfirmed`；化学相只作描述线索，不当试剂名。**

**（3）事实层。** `PerceptionAgent._run_combined` 一次结构化调用产出 items/relations/spills/obstructions/ppe_checks/reagent_checks/zones/scene_description 等；`_facts_from_result` 归一别名；非法 confidence/check_type 归 0/invalid 并记 `validation_error`。工具（`ToolRegistry`，`max_tool_rounds=1`）：事实缺失/置信不足、疑障碍/易燃/试剂标签时追加预检；结果 `_merge_facts_after_tool` 按身份合并，**不能清掉已 confirmed 的旧结论**（A-01 修）。多图工具复核走 `DispatcherLLM._direct_multi_image`（整图+裁剪图，取策略允许的第一个候选，不降级）。**离线事实门**（不在 `/api/analyze`）：`facts_v2_guard`、`fact_candidate_gateway`、`facts_v2_rule_adapter`、`extended_hazard_policy`。

**（4）规则 → 复核 → 仲裁 → 证据规则。** `RiskAnalysisAgent.run` 默认 use_rules/use_memory/use_risk_rules 为真；`analysis.use_llm=false` 时不调模型，只返回规则候选；若开 LLM 仅补 recommendation。`EvidenceReviewAgent` 默认启用确定性复核；阈值 `review.min_confidence=0.45`、`min_evidence_len=8`；模型复核只能 downgrade/reject。`arbitrate_findings` 产出最终 status + `arbitration{input, review_opinion, selected_source, reason}`；无法裁定保持 uncertain。`evidence_rules.apply_rules` 默认 R1（规范加热）/R2（水渍/反光弱迹象）降 uncertain 并写 `post_arbitration_audit`；R3–R5 需显式列出；**rejected 不会被降级复活**。可选、默认关：`SAFETY_RECHECK`、`SAFETY_PPE_ZOOM`、`SAFETY_FOCUSED_DS_REVIEW`。跨帧 `_temporal_fuse` 按签名/场景差聚类、按不同画面数算持续性（重复帧不能算持续证据）。传感器需显式 `sensor_events`（请求或 `reports/sensor_events.json`）；无事件默认不融合；有则生成 `observed_facts/inferred_risks`。

**（5）服务端后处理（决定最终结论的一层）。**
1. **PPE 豁免** `apply_ppe_exemption_to_findings`：只有 `high_risk_experiment=true` 才保留 `ppe_missing`；否则删除该 finding、重算 summary、写 `ppe_exemption_policy`/`ppe_exempted_findings`。**AI 不能自己把实验标成 high。**
2. **coverage gate**：`reagent_management` covered；`flammable_near_heat/spill_or_obstruction/packaging_damage` covered_weak（仍可 auto）；`ppe_missing` policy_waived；**`food_or_drink`/`container_bulging` 是 coverage_gap**（`auto_decision_allowed=false`、`needs_human_review=true`、写 `coverage_gap_findings`）；未知类型同样强人审。不删 finding。
3. **`wire_analysis`**：非 mock 且 `analysis_errors` 非空 → 追加 `analysis_failed` 伪 finding（high、uncertain、confidence 0、needs_human_review=true、auto_decision_allowed=false，幂等）。`judge_and_annotate`：rejected→suppressed；analysis_failed→human；其余拼 claim → 一次 `judge_risks`（纯规则）+ 在线门 `_gate_reasons`（coverage_gap / needs_human_review / status≠confirmed / auto_decision_allowed≠true / uncertain / warning）→ 每条写 `frame_decision/decision_reasons/judge_decision/judge_reasons`，**强制 `auto_confirm=false, confirmed=false`**。顶层任一 human→human_review_required；否则任一 auto→auto_candidate；否则 no_candidate。**mock 全部 human**（`mock_simulated_output_not_confirmable`）。关人审：human→`record_only`，`needs_human_review=false`，写 `mainpath.human_review_gate`，`pending_review=0`。`payload["routing"]` 与每条 finding 的 compact routing 同步。
4. **AlertDebouncer**：仅 `decision==auto_candidate` 且非 mock；默认阈值 2 帧（偏好 `alert_debounce_frames` 1–10；`high_risk_immediate=true` 时 auto 且 high 只需 1 帧）；非 auto 重置该 camera 的 streak；达到阈值写 `reports/alerts_r884/alerts.jsonl` 一条 `alert_id=ALERT-<hash>`，状态 `pending_human_confirmation`、`shadow_only=true`。
5. **通知**：仅 `alert_triggered && prefs.notify_enabled=true` 才提交 `AsyncNotifier`（daemon 线程、队列 100、默认 3s 超时、不跟重定向）；结果回写 alerts 并追加 `notifications.jsonl`；webhook URL 不回显/不落日志；默认 `notify_enabled=false`。
6. **usage→cost**：读 `payload.config.dispatch.usage_log` → `CostTracker.record` → `reports/cost_ledger_r885.jsonl`；拿不到 usage → `est_cost_usd=null`，不记 0；未知单价只记 token、`cost_complete=false`。
7. **落盘**：`reports/sessions/<stamp>_<sample>/<sample>_report.json` 原子写，随后用最终 payload 重渲染 MD（豁免/coverage/判官后的 JSON 与 MD 一致）；`capture_hash` 写 `content_hash` 给防抖。
8. **哈希账本**：`review_ledger.evidence_store`（`reports/review_ledger/ledger.jsonl`）追加 `record_type=analysis_run_r884`；失败不阻断报告（`payload.evidence_ledger={ok:false,error}`）。
9. **事件库**：`import_report` → `reports/events.sqlite3`；event_id = `evt_` + uuid5(report_id+finding 身份)；已复核事件不被覆盖。
10. **响应**：`ok=true` 后加 `report_id`、`report_dir`、`event_count`；`pending_review` 按 `human_review_enabled` 计数。

**响应契约（节选）**：`ok, report_id, report_dir, sample_id, mode, findings[], analysis_errors[], analysis_failed, simulated, llm_unconfigured, decision, frame_decision, decision_reasons, routing{model_used, configured_model, calls, attempts_total, fallback_used, fallback, failed_calls, candidate_order, routing_log}, mainpath{schema, decision, reasons, counts, judge, human_review_gate, human_review_enabled, preferences, debounce_scope, alert, alert_candidate_after_debounce, alert_triggered_this_frame, confirmed:false, auto_confirm:false, shadow_alert_only:true}, usage, est_cost_usd, cost, evidence_ledger, pending_review, summary{…}, ppe_exemption_policy, ppe_exempted_findings, coverage_gap_findings, high_risk_experiment, experiment_risk_level, traces[], lab_items, incompatibility, config{…}`。

### 2.4 硬门总表（每一道防什么错误）

| 硬门 | 防什么 |
|---|---|
| 后缀白名单 + 64MB 上限 | 上传非图/视频/超限文件；不让解析器吃任意文件 |
| observed_at/sensor_events/camera_id 长度、类型、控制符校验 | 控制字符注入、畸形传感器数据、超长 key |
| 一次请求一次 `start_execution` + 前门/逐调用 gate；未知单价 fail-closed | 预算已尽/价格未知仍调模型；**残余**：并发可 overshoot ≤ workers−1 |
| `SAFETY_MODEL_DISPATCH=1` 默认；`=0` 才旧单模型直连 | 调度回滚路径；不让失败静默成空 findings |
| 候选顺序 + 去重 + 无 key 剔除（非本机） | 同端点重复调用；把无 key 配置当候选 |
| `local_only` 必须 `kind=local` 且 host 精确 loopback/unspecified | 云模型/伪装 127.x 的公网域名收到图片 |
| 非法 dispatch policy 抛错 | 静默回退 auto（云端优先） |
| 多图直连取 `candidates().selected[0]` | 整图+裁剪绕过 local_only/api_only |
| VLM confidence 必须有限数值 0–1；check_type 白名单 | NaN/字符串/100 越过阈值；非法预检当已核实 |
| 工具回填按身份合并，不清空原 facts（A-01） | crop 复检把已确认风险“查没了” |
| rejected 不可被复核/证据规则降级复活 | 已判误报被 uncertain 拉回队列 |
| 规则 severity 白名单、否定句 / 严重度排序修（RULES-01/02） | 非法字符串；“无明火”被当火源 |
| 仲裁以规则为权威；可选 LLM 只推荐；复核只降/驳 | 模型改写规则 status/等级/证据链 |
| coverage_gap/unmapped → 不可 auto + 强人审 | 无标注覆盖的类型被自动判风险 |
| PPE 豁免只在用户显式 high=true 时保留 | 不勾选就静默豁免 PPE |
| analysis_failed 伪 finding（非 mock + errors） | 模型 429/超时/解析失败显示“未发现风险” |
| 判官三态 + 在线门；auto 需 allowed & confirmed & 非人审 | 规则置信/状态没坐实就自动 |
| auto_confirm=false / confirmed=false 恒写 | 把路由标签当确认结论 |
| mock 全部 human；llm_unconfigured 明示 | 没 key 的演示被当真实结论 |
| 关人审 → record_only；不自动升 auto；队列空 | 关复核被理解成自动同意 |
| 防抖：只 auto、camera scope、独立新帧、同 report 幂等、同内容哈希不重计、risk_types 连续 | 同帧/缓存/合并帧被算成连续 2 帧 |
| 上传缺省 camera_id → upload:<report_id> 独立 scope | 两张无关上传被当同一摄像头 |
| 通知只在 alert_triggered && opt-in；摘要白名单、不跟重定向 | 偷发通知/泄露证据、图片、凭据 |
| state.json 原子写 + 进程内共享锁；损坏 state → 空状态不炸主链 | 并发丢 streak |
| 记录/报告 ID 只许 session roots 内，默认 allow_path=False（S4-01） | 任意读本机 JSON（含 key 配置） |
| 监控流只准公网/显式 allowlist；HTTP 路由禁本地文件；URL 打码 | SSRF/内网探测/任意本地视频外读与密码入日志 |
| 视频/流帧路径必须在 runs 下（resolve + relative_to） | 路径穿越读任意文件 |
| 人审动作白名单 + reviewer 必填 + note ≤500 + 改类型在白名单 | 非法动作/匿名确认/脏 risk_type |
| 已复核事件身份不可被重新导入改写；重复 import 幂等 | 重跑覆盖人工结论 |
| verify 默认不自动治坏尾；rollback 先读全再原子替换（SH-02/03） | 篡改/坏尾被 verify 改回 ok；回滚一半不一致 |
| 晋升需 reviewer、版本号正则、`dev_metrics.accepted is True` | 没闸门结论或没确认人的草案悄悄生效 |
| 回滚先校验再还原，失败恢复原规则 bytes；未生效草案走撤回 | 失败回滚也改旧；把草案当历史版回滚 |
| 反馈调优独立 opt-in；preview 只读，draft 不自动应用 | 拿 accuracy opt-in 当外部模型同意；自动改提示词 |
| 经验集 check_no_leakage 覆盖 record_correction 写入口 | 人工纠错 test 图把标签写进 experience |
| prompt 模板同名不静默覆盖；模板库不自动切换主提示词 | 丢用户提示词；以为改模板就改了在线提示 |
| 模型档案 Key 不回显/不入日志/report；换 base_url 须重输 Key；.bak 不含 Key；Windows ACL 收紧 | 密钥泄漏/旧 Key 带去新端点 |
| `/api/evidence/verify` 脱敏；`/api/alerts` 只读 | 响应泄漏本机绝对路径 |

### 2.5 四套状态机

**（1）finding：status 与 frame_decision 两套并存。**

```text
规则/复核产出 status：confirmed | uncertain | warning | rejected | simulated
   │ （PPE 豁免可能删掉 ppe_missing；coverage 可把 auto_decision_allowed 置 false）
   ▼
judge_and_annotate（不改 status）
   rejected → suppressed
   analysis_failed → human_review_required
   judge auto + 在线门全过 → auto_candidate（auto_confirm=false, confirmed=false）
   其它/门不过 → human_review_required
   不在 CORE7 → human_review_required
   无任何 live → no_candidate
   mock → human_review_required（mock_not_judged）
   关人审 → human→record_only（不升 auto）
```

顶层 decision：任一 human→human；否则任一 auto→auto；否则 no_candidate / record_only。`pending_review` 与队列取决于 reason code，而不是 status 有没有变成 confirmed。

**（2）事件/人工复核（events.sqlite3）。** `import_report` 初始 status 来自 finding；`confirm` → confirmed；`reject` → rejected；`change-types` → confirmed（改 risk_type）；`note` 只加审计不改状态；`resolve` → resolved（不产生自进化 case）；`undo` 恢复 before 并复原镜像/影子队列。每次非 note 动作写 `event_reviews` + `human_review_actions`（before/after，可撤销）→ `record_review_case` → `propose_strategy_version` 草案 → 可选 experience 记录 → 哈希链镜像。`review_queue`：`reviewer='' AND status NOT IN ('rejected','resolved')`；`/api/events/review-queue` 再按 reason 过滤。重导入不覆盖已复核事件。

**（3）告警候选（AlertDebouncer，请求级防抖）。**

```text
camera 状态：{streak, alert_active, active_alert_id, last_report_id, last_decision, last_ts,
             high_risk_immediate, last_frame_hash, streak_risk_types}
auto_candidate && 独立新帧 && 非同 report：
  types 与前序不相交 → streak=1；否则 streak+1（并集）
  required = 1 if high_risk_immediate && high_risk else alert_debounce_frames（默认 2）
  streak >= required → alert_active=True；上一帧 False → triggered=True → 写 ALERT
持续 auto 不重复触发；非 auto：streak=0，alert_active=False
```

状态字符串 `reset`/`accumulating`/`alert_candidate`；告警记录 `pending_human_confirmation`。同一 report_id、`independent=false`（缓存/neardup 合并）、同 content_hash 且 prev_streak>0 → 返回 `_unchanged`。**粒度**：一次 `/api/analyze` 请求 = 1 帧；旧 `/api/analyze` 收视频只算 1 个决策；`/api/video/analyze`、`/api/stream` 完全不经过它。逐 track × 逐帧回放、ack/reminder/reopen 的 `mainpath_orchestrator_r788`/`alert_escalation` 是离线原型。

**（4）策略版本/回滚。** 反馈 → case → `versions/strategy_vX.Y.json` 草案（`pending_human_confirmation`，无 dev_metrics 即缺闸门）→ 闸门 `dev_metrics.accepted=true` → `/api/promote`（reviewer 必填）→ 更新 `strategy_current.json`、规则库、版本快照；旧 active → superseded；同一时刻只有一个 active。`/api/rollback` 到曾生效版本：先校验 → 还原 rules 快照 → promote(baseline whitelist)；失败把 rules 写回原 bytes。对未生效草案：撤回（withdrawn）并撤 case。`force=True` 只留痕豁免，不代表已批准。

### 2.6 模型配置、路由与预算

- **三条配置面**：旧单模型（`.env` + `configs/llm_config.json`，`/api/settings*`）；多模型档案（`configs/llm_profiles.json`，`/api/profiles*`，`tasks`=recognition/risk/orchestrator，orchestrator 默认 false）；注册表（`configs/model_registry.json`）。旧 `llm_config.json` 首次迁移到档案。
- **候选顺序**：① 当前 settings 模型（有 key 或本机端点才进）；② `profiles_for("risk")`（enabled + 勾 risk + 有 key/本机），按用户保存顺序；③ registry（enabled 且有 key）。按 `(base_url 归一, model)` 去重保留最靠前。默认 `SAFETY_MODEL_DISPATCH=1`（DispatcherLLM）；`=0` 走旧单模型直连（回滚开关）。
- **policy**：`auto`（默认，云→本地兜底）、`local_only`（只本机且精确 loopback）、`api_only`、`local_first`；非法值抛 ValueError。`ATTEMPTS` 默认 2：429/超时换候选，不原地重试；全失败 `LLMCallError(fallback="human_review")` → `analysis_errors` → `analysis_failed` → 人审。无任何候选 → `MockLLM`，`mode=mock/simulated=true/llm_unconfigured=true`，不生成 analysis_failed（按 mock，仍不可自动确认）。候选/排除/原因写 `routing`；`calls` 按本次增量计（LLM-01 修：`routing_summary(consume=True)` 清零，避免 Pool 复用串账）。
- **角色**（MR-01）：`strategy.agents.roles` 默认不存在 → 零调用；配 `enabled=true` 的 `review.secondary` 才真调（`SecondaryReviewRuntime`，shadow only，写 `report.config.model_roles`，**不回写 findings**，applied=false，独立性需自报/审计），并计一次 model_calls。`perception.primary` 未接。**不是多角色自动接管主链。**
- **预算**：偏好 `max_cost_usd_per_execution` 默认 0.5（0–100）；`alert_debounce_frames=2`、`high_risk_immediate=false`、`workers_default=8`、`retention_days=1`、`human_review_enabled=true`、`notify_enabled=false`、`accuracy_optin=false`、`feedback_tuning_optin=false`。`CostTracker.check_budget`：spent≥budget → exceeded；未知单价 → unknown、can_proceed=false（fail-closed）；`est_cost_usd` 是 `configs/model_prices_r885.json` 的估算，不是账单。analyze 每条真实 usage → `usage_log` → 台账；benchmark 也走预算门。**残余**：并发 overshoot ≤ workers−1、未知价首个请求后才 fail-closed、不覆盖 video/stream/pilot、旧直连无逐次计量。
- **本地/隐私**：支持 OpenAI 兼容、Anthropic Messages（协议单测，无真实 Key 现场验证）、本机 Ollama/LM Studio 等。没有自动下载本地模型。`accuracy_optin=false` 时 `/api/accuracy/estimate` 返回 disabled；真实库 n=0 → 线上准确率 null。

### 2.7 视频与监控流：独立分支，别混进主链

**视频 `/api/video/analyze`**：multipart → 存 `runs/video_r892/<job_id>/input.<ext>` → `probe_video`（坏文件 400）；`fps` 1–5（默认 1）、`workers` 1–16（默认 8）、`max_frames` 1–600（默认 120）、`mock`；返回 202 job_id。后台 daemon：`build_vision_llm(settings)` 或 `MockLLM`；`analyze_video` 采样 → 线程池逐帧 → 时间线（按 1 秒聚合）→ `_summarize`（measured_fps、sampling cover）；轮询 `/api/video/jobs/<id>`、帧 `/frame/<index>`（限制 `runs/video_r892` 下）。**边界**：mock_selfcheck 标注；**不写 reports/sessions（不进分析记录/PDF）；不走判官/防抖/events/账本/预算门；无 HTTP 取消、无总超时；不热重载本地模型**。旧 `/api/analyze` 收视频只有 `max_video_frames=4`、整份 1 个决策——两条路不是一回事。

**监控流 `/api/stream/*`**：`templates`（厂商/协议，无凭据）→ `probe` → `snapshot` → `start`（202；`max_frames` 1–60 默认 12，`workers=1`，`grab_frames` 先抓 N 帧再逐帧分析，timeline 实时追加）；`jobs/<id>`、`stop`（**仅分析阶段逐帧检查 stop；采集阶段要等采集结束**）、`frame/<index>`。**安全政策（VID-01）**：`describe_stream` 默认 `allow_local=False`；拒绝本地文件、loopback、link-local、元数据、私网；必须 `SAFETY_STREAM_ALLOWED_HOSTS` 显式放行；明文 URL 不入 job/日志/响应（只存 masked_url）；`StreamSource.__repr__` 不含密码；错误文本脱敏。**运行形态**：job 在进程内 dict（重启丢）；帧落 `runs/stream_r892`；不走主链；`meets_1fps` 是整段墙钟均速，不等于逐帧实时。**真实 RTSP/海康/大华未现场测**；只用本机 HTTP 视频走通 probe/snapshot/采集。更早的 `streaming.py` paced 队列/JobRuntime 超时取消未接在线路由（r896 只修其 bug）。

### 2.8 必须分清的几组概念

- **五类 vs 七类**：`docs/AGENT_ARCHITECTURE.md` 仍写“原有五类视觉风险”，但 `risk_registry.VISUAL_RISK_TYPES`、`strategy_current.risk_types`、`CORE7` 实际是 **7 类**（含 `packaging_damage`、`container_bulging`）。这是**文档口径滞后**，不是代码缺；引用以 7 类为准。`CORE7` 与 coverage_gap 有重叠（food_or_drink/container_bulging），在线顺序是 PPE(server) → coverage(server) → 判官(wire)，coverage_gap 会被 `_gate_reasons` 强制人审。
- **oracle/union/auto/AP**：oracle 是“任意源有没有 IoU≥.5 的框”的并集覆盖（不排序、不扣 FP）——**不是 AP**；union+zoom 是离线回溯；离线 auto 层（10/10）是“走完门控路由的子集精度”，不是 bbox AP；在线 `auto_candidate` 同名的三态不自动确认。**bbox fusion 只作配置管理和离线研究，`fuse_sources` 推理不在线。** `sensor_fusion` 是在线的，但需显式给事件，传感器类型不在 CORE7 → 人审。`twin` 仅 `/api/twin` 演示，非物理仿真、不参与判定。
- **默认/可选/未接三态（节选）**：默认在线有 感知 VLM 一次、确定性复核/仲裁、R1/R2、PPE 豁免（显式 high）、判官三态/失败兜底/防抖/账本、profiles risk 候选、预算门、视频 1FPS 引擎、监控流框架、记录/PDF、模型评测页。可选：analysis/review LLM、R3–R5、ppe_zoom/SAFETY_RECHECK、传感器事件、webhook（需偏好）、feedback_tuning（独立 opt-in）、accuracy 自评（opt-in）、local_only。未接/残余：多路 bbox 融合在线、`facts_v2_guard` 等影子门在线、`streaming.py` 队列在线、MainpathOrchestrator 逐 track、告警升级、RiskLedger/IncidentService（零生产调用）、`model_policy` 偏好（无消费者）、保留天数自动清理（只有手动脚本）、`/api/benchmark/models`（404，模型选项来自 datasets 的 model_options）。
- **API 归属速查**：分析/报告 `/api/analyze`、`/api/latest`、`/api/report/<sample_id>`、`/api/analysis_records*`、`/api/status`；视频/流 `/api/video/*`、`/api/stream/*`；事件/复核 `/api/events*`、`/api/evidence/verify`、`/api/alerts`；反馈/版本 `/api/feedback`、`/api/versions`、`/api/promote|rollback`、`/api/feedback-tuning/*`、`/api/yolo/corrections*`；模型/设置 `/api/settings*`、`/api/profiles*`、`/api/preferences*`、`/api/cost/summary`、`/api/accuracy/estimate`、`/api/prompt_templates*`；评测 `/api/benchmark/datasets|plan|run|jobs/<id>`；试剂/融合/推演 `/api/inventory`、`/api/fusion_sources*`、`/api/twin`。

### 2.9 失败时用户会看到什么

| 失败点 | 行为 |
|---|---|
| 坏后缀/超限/无文件 | 400，中文错误，不写报告 |
| 预算已超/未知价 | 402 或中途 `BudgetExhausted` → `analysis_failed`、`analysis_errors` 追加 `budget_exhausted:`；不算无风险 |
| 模型全失败（429/超时/连不上/解析失败） | `analysis_failed` 伪 finding → human_review_required → 入队；标题“分析未完成：模型调用失败，不能当作『未发现风险』” |
| 无 key | MockLLM；mode=mock、simulated=true、llm_unconfigured=true；全部 human；mock 大横幅；`mainpath.judge.called=false` |
| 判官抛异常 | judge_raw 变 human + judge_error，不崩 |
| 防抖/通知写失败 | `mainpath.alert.error` 或 notification status；分析结果仍返回 |
| events/账本写失败 | `payload.event_error`/`evidence_ledger={ok:false,error}`；报告仍在 |
| 服务内部异常 | 500 internal，堆栈只进本地日志，中文“分析失败：内部错误…” |
| 视频坏文件 | 400 中文“无法读取视频…” |
| 流 URL 被拒 | 400（probe 可能 200+ok:false），打码 URL，提示加白名单 |
| 非法复核/晋升 | 400/404 中文原因（非 accepted、确认人缺失等） |

---

## 3 数据资产与标签来源

> 以数据台账草稿 I 为主（逐项列 23 条，去重约 **13 个图池 + 2 个经验/知识库语料**）。同一批图的派生切分不算新数据：clean52 + dense4 = 56；pilot15 是 r785 的 15 张 bbox 子集；benchmark56 / benchmark_risk 是打包副本。**能同时满足“独立、未参与调参、人工金标”三者的测试集：0 个。**

### 3.1 资产总台账

| 资产 | 规模 | 标签怎么来 | gold？ | 独立/调参污染 | 许可/发布 | 对应分数与正确口径 |
|---|---|---|---|---|---|---|
| **84 样本 web 标注集** | 84 图（dev 41 / test 43）；6 类单标签；normal 48；49 合成 + 35 实拍；易混淆 20 | 课程数据集作者自标，v1 可用 | 有标注，非外部独立金标 | test 设计上留出，但被多轮评测/经验包消融反复使用，**不是盲测** | Pexels License + 文生图；无对外包 | 43 张 test：Macro F1 .3276、Micro .3871、条件召回 .3333、样本漏报 .6667（12/18）、正常 FPR .2000（5/25）；轻量先验 test acc .395、macro-F1 .218（多数类 .581） |
| **risk r785 / risk71** | 71 图 = 31 阳性（yes 4 + partial 27）+ 40 阴；类型支撑：reagent 18、spill 6、packaging 5、flammable 3 | 42 条 AI 三模型共识 + 29 条用户逐条裁决 | 否：`human_double_annotated=false`、`acceptance_ready=false` | **回溯设计集**，参与过 prompt/zoom 设计；holdout 血统，禁止再调参 | 56 明确开放 + 15 待核实；整组许可侧 NO | gated zoom 2/31=6.45%，Wilson [1.79, 20.72]%；FP 13/40=32.5%；auto 层 10/10、auto FP 0/40；any-tile FP 15/40=37.5% |
| **benchmark_risk_r785 包** | 71 图 / 75 文件 / 8,755,991 B | 同上，原字节打包 | 否（not gold） | 同上；in-app risk71 即此包 | 15 条待核实；缺署名/许可链接 | 只作评测与回归，不是新数据 |
| **blind_v1** | 19 图全正例：reagent 14、flammable 5 | 来源通报逐图整理；无人工双标记录 | 否 | 冻结后只跑一次，**已消费** | 未见开放许可 | TP11/FP5/FN8；漏报 42.11%；Macro F1 .7333；但 11 个 TP 约 9 个来自 focused 直出 confirmed → 旧召回不可继承 |
| **blind_v2** | 177 唯一图 → 147 候选（yes 125/partial 21/no 1 初筛） | 第一自动标 + 第二自动标 + Kimi 第三方 105 条；**人工裁决 0 行** | 否：`is_gold=false`、`blind_metric_eligible=false` | 未冻结、未运行；第二标注锁定前看过第一轮统计 | 147 全 `pending_permission`，`freeze_eligible=false` | 临时 yes 89/partial 36/no 22；三分类一致 42/147=28.6%，二分类 79/147=53.7%；**不报准确率** |
| **normal30** | 30 张正常图 | 用户确认正常 | 用户确认 | 非盲 dev；做过探针/调参 | 未见单独许可 | 探针 FPR 13.33%（4/30）；非验收 |
| **real_ehs_curated / A3 计数** | 45 张真实 EHS dev 图；A3 45 图计数：容器 GT 240、热源 GT 10（37 数值行，7 行≈） | 用户微信单标场景计数 | 用户确认的**计数**，非 bbox 金标 | 非盲 dev；参与过路线判断 | 公开通报，许可未敞口 | 只算计数 TP=min(pred,gt)，不是 IoU/mAP；旧 GT 241 作废 |
| **real_ehs_upc_2025** | 21 张真实 EHS 参考图 | 细标签未见 | 未见 | 非独立；用于 blind_v2 去重参照 | 未见独立许可清单 | 无独立分数 |
| **外部公开池 471** | 471 图：346 正常 / 84 事故弱标 / 41 非实验室剔除；346 中 247 进先验训练、99 留出 | 关键词/分类初筛 + 抽查；事故类弱标未确认 | 否 | 仅先验训练与 FP 压力测试；不并入 84 | Wikimedia Commons：PD / CC BY / CC BY-SA 逐张记录 | 99 留出正常图先验误报 0.000；40 张完整流水线 FPR 0/40；84 事故抽查多非实验室，不能当危险正例 |
| **pilot15 bbox GT** | 15 图 / 94 框（container 71 + heat 23） | Kimi 预标 + Lead 叠图 + **用户确认**（“bbox 可以”） | 用户确认过子集，但已用于挑融合权重 → 只能探索 | **in-sample**：同集约 74,637 次搜索 | 见 r832（r785 子集） | 含 Kimi 最佳 .8451（TP 63/71，preds 252）；无 Kimi .7918 / 搜索上界 .7951；LOO 去 Kimi .7224；直搬 56 .3980；只算 container AP |
| **r786 旧 GT v1** | 56 图 / 443 框 = container 439 + heat 4；uncertain 40 | Kimi AI 预标，`AI_preannotation_pending_user_confirmation` | 否：not_gold、human_confirmed=false | in-sample；约 24.5k 次搜索调参 | 41 confirmed-open + 15 pending | 旧尺最佳 .4674（TP 255/439）；+3px .4852；Kimi-only .3157；v3 .3366；**已作废** |
| **GT v2（权威 56 主口径）** | 56 图 / 856 框 = container **852** + heat 4；4 张 dense 重标：293 81→163、245 39→280、095 24→109、risk_164 11→16；52 张逐字节未变 | AI 多模型共识：HR 基座 + 非 HR ≥2 家族共识补 23 框 + 删 14 旧框；旧对象保留 141/155；无人工验收 | 否：human_confirmed=false、not_gold=true | **in-sample**；4 张按审计挑出；票源 Kimi/DeepSeek/MiniMax 与被评模型共享 | 许可不变：41 open + 15 pending | 含 Kimi 最佳 **.3984**（TP 446/852，preds 1424）；无 Kimi 重搜 .3654、r817 .3390；Kimi-only .2732；v3-only .2167；+3px .3032；oracle 563/852=66.08%；dense4 .2712 |
| **clean52** | 52 图 / 284 container GT | GT v2 去掉 4 张 dense；52 张 GT 未变 | 否（继承 AI GT） | in-sample | 同上 | 含 Kimi .6954（225/284）；no-Kimi 重搜 .6192；不是独立集 |
| **dense4** | 4 图 / **568 container GT**（旧 155）；95.8% 框 ≤40px | GT v2 的 4 张 dense，AI 共识重标 | 否 | in-sample；按审计挑出 | 同上 | 含 Kimi .2712（221/568）；no-Kimi .3077（260/568）反超；yolo-world .3071；gdino .2950；qwen3-vl:8b .0042；旧 GT .0596 |
| **benchmark56 包** | 56 图 / 60 文件 / 6,080,103 B；`benchmark.json` 仍装旧尺 443 框 | 复制 r786 旧 GT，不是 GT v2 | 否 | 应用内默认先读它 → 跑的是旧尺 | licenses 15 条待核实有误；`external_release_ready=false` | 应用内 AP50 仍是旧尺（439 container）；r898 尚未切 GT v2 sidecar；UI 已标“过时”并写 GT v2 .3984 |
| **fresh60** | 60 图；DS 600 框、Kimi 647 框；container 52 / heat 8 | **无 gold**；模型预标 | 否 | **已被用**（看结果、调 gate、改外扩） | CC BY-SA 30 / CC BY 22 / CC0 5 / PD 3 | 仅互证 DS↔Kimi .4434/.4339；+4px 单向 .4917/.3666；union 阳性 29/60、Kimi 15/60；不是准确率 |
| **fresh60b** | 60 图；container 52 / heat 8 | **无 gold**；union 40/60 是模型预测 | 否 | 已被用：12:17 预注册、12:25 改 gate v3 | CC BY-SA 32 / CC BY 11 / PD 10 / CC0 7；60/60 无 EXIF | union 阳性 40/60（reagent 22、heat 2、spill 14、packaging 35）；gated zoom 新增 0；**无 gold → 无召回/FP** |
| **ChemEq25 v3 clean** | 4,517 图（train 3,179 / val 893 / test 445）；6,878 框；25 类化学器材 | 原数据集 bbox 标注，本项目清洗转框 | 数据集标注，非本项目人工 | **是**（独立 test；跨 split SHA 重复 0；dHash≤5 近重复 49，剔除后 396） | CC BY 4.0（derived） | test **mAP@50 .9859**、.50–.95 .6856；nodup 396 图 .9863；**只是器材检测，不是风险识别**；真实 EHS 探针容器 R 2.49%、热源 0/10 |
| **lab-yolo 旧训练池** | 清理前 178.04GB（逻辑）；删 161.35GB；实际释放约 119.1GB；保留约 16.8GB | 弱标/数据增强（非 GT） | 否 | 仅辅助预训练；不入 test；旧模型在 pilot 上 .03–.16 | — | 旧标签弱、不作 GT；保留 raw/v12/v13/权重 |
| **experience 数据集** | experience.json 1、prompt 1、sft_dev.jsonl 41、eval_test.jsonl 43、corrections.jsonl 55（25 个 sample_id） | dev 41 + memory/cases 55 条纠错（reviewer 全为 `auto_dev_loop`）+ 规则 8 + 登记 5 + 相容性 8 类对/6 具名对；16 教训、23 硬负、5 正锚 | 否：非真人复核 | 经验只从 dev 提炼（有防泄漏检查）；但 test43 被多轮实验反复评测 | 项目内部 | 4 模型 × 8 变体：zero .855 → ontology .890 → full .901；full 相对 ontology +.012（0.5 张）**噪声内**；McNemar 全 p>0.05 |
| **knowledge 知识库** | labels 84、inventory 5、risk_rules 8、risk_types 6、class_stats、vision_model | 同 84 标注 + 登记表/规则快照 | 同 84（作者自标） | 快照，非独立 | 内部 | 轻量先验 test acc .395、macro-F1 .218 < 多数类 .581；`usable_as_standalone_detector=false`，只作检索信号 |

补充：84 样本类别分布 dev normal 23 / ppe 6 / spill 3 / flammable 3 / food 3 / reagent 3；test normal 25 / ppe 5 / spill 4 / flammable 3 / food 3 / reagent 3；单标签，多条风险取最高级一条。另有 3 段 12 秒 dev 拼接短视频，不计入 84 个独立样本。

### 3.2 数据债务：按严重度

- **D1（最重）没有独立、未调参、人工金标的测试集。** 56/52/pilot15 全 in-sample；fresh60/60b 无 gold 且已用；r785 是回溯；blind_v1 已冻结 FAIL 且已消费；blind_v2 未冻结非金标；线上反馈 n=0。
- **D2 GT v2 是 AI 共识，不是修好，更不是 gold。** 无人工验收；4 张 dense 是按审计挑出、非随机；HR 基座是 Kimi 高分辨率流程（单源占比高）；票源与被评模型同族 → 重评不是独立评测；仍有 40 条 uncertain。旧 52 张逐字节不变，4 张 155→568 container，总数 439→852。
- **D3 旧 GT 已废，但应用内还在跑旧尺。** r818：major 4 / minor 3 / ok 1；旧 GT 漏 413 个 dense 容器且框偏松/错位。`data/benchmark56/benchmark.json` 仍 443 框，`model_benchmark_r878.py` 实测返回 439 container；UI 只在文案层标“已过时”并写 GT v2 .3984，没切 sidecar/hash（r898 仍）。
- **D4 许可不能对外发布。** benchmark56 的 `licenses.json` 待核实列 LabShield 3、漏 CDC/ATSDR 3；canonical 15 = EPA 10 + CDC 3 + No restrictions 2；修正表截至 r898 22:35 未合入；两包缺署名/许可链接；`external_release_ready=false`、pending 15。fresh60b 32 张 ShareAlike 须保留署名；blind_v2 147 张全 pending；blind_v1 未见开放许可。
- **D5 fresh60b 无 gold、已用、还被用来调 gate。** union 40/60 不是召回；采集中写 UNTOUCHED 但 12:17 预注册、12:25 改 gate v3；**没有真正未触碰的 60 张验收集**。
- **D6 blind_v1 召回来源不干净。** 11 TP 约 9 来自 focused 直出 confirmed（后改 uncertain，重放推断 TP 会掉到 2、弃权约 73.7%）；8 个 FN 归因：VLM 感知漏 4、规则身份门误杀 2、错类 1、冲突 1；19 条标签来自来源通报，无人工双标；已消费，只能当失败画像。
- **D7 blind_v2 “盲”已破。** 147 候选初筛 125/21/1，第二轮临时 89/36/22，另一版 96/25/26；人工 0；三分类一致率 28.6%、105 条分歧、25 硬分歧；第二标注锁前看过第一轮统计；全 pending；从未在该集运行模型。**不得引任何一版当盲测。**
- **D8 经验包来源全是 dev、审稿人是自动回路。** 55 条纠错覆盖 25 个 sample_id，reviewer 全 `auto_dev_loop`；增益 +.012（0.5 张，2 正 2 平）在噪声内；最佳变体 .919 是 32 次比较的选择偏差；旧“+4~7pp”主要来自“告诉了六类风险是什么”。
- **D9 84 样本：合成占 58%、单标签、test 已被反复用、两套标签冲突。** v2 有 9 行 `risk_type=ppe_missing` 但 severity=normal、证据写“防护到位”，且依赖文件不存在；v2 不可用，eval_test 与 v1 匹 43/43、与 v2 只 39/43。
- **D10 旧评测口径的坑已修，别引旧数字。** 旧 miss_rate 分母混正常图且排除失败；修订后失败仍入分母：N=43、成功 40、失败 3；样本漏报 12/18=66.7%、条件召回 6/18=33.3%、正常 FPR 5/25=20.0%、Macro F1 .3276、Micro .3871。旧 .3476/.4138/25% 作废。**全部 sample-level，无事件级。**
- **D11 重复计数风险。** benchmark56＝r786 打包；benchmark_risk＝r785 打包；clean52+dense4=56；pilot15=r785 的 bbox 子集；A3 45 图是 curated 标注视图；外部 471 里的 84 事故弱标不是 84 样本。报“图池 n”，不要加总。
- **D12 隐私与清理。** fresh60b 曾有 EXIF 含邮箱/手机号/人名（r860 发现），r863 段级无损剥 EXIF（60/60 无；20/60 字节改、像素一致）；artist 是许可署名义务不能删；公开分支仍有 3 张带 GPS EXIF 旧图；178GB 清理是用户授权、逻辑删旧池，留下 raw/v12/v13，实际释放约 119.1GB；删掉的弱标不可回灌当 GT。
- **D13 小样本与口径混用制造“活数字”。** r785 阳性 31（1 张=3.2pp）；每类支撑 3–18（flammable 3 仅探索）；dense 20–40px 召回 37.9%、<20px 27.0%；qwen 12 张 .3032→34/56 .2289→56/56 .0782；旧 GT 的 .4674 与 GT v2 不可并排。
- **D14 GT v2 许可没升级。** GT v2 只改 4 张 dense 的框，不改图片/许可（41 open + 15 pending）；旧 r806 的叠图对应旧 r786 439 框，不能当 GT v2 的确认；要用户确认需基于 v2 四张重标 overlay。
- **D15 没有真人反馈闭环数据。** accuracy estimator 真实库 n=0（event_reviews 0、human_review_actions 0、events 7 全 simulated）→ 线上准确率只能 null；opt-in 默认关。**所有“真实使用数据”叙事目前没有数据支撑。**

### 3.3 对外只能这样写

能写：“在 56 张、AI 共识修补的 GT v2（852 个 container）上，含 Kimi 最佳融合 AP50 .3984（TP 446/852），是 in-sample 诊断，不是 gold、不是验收；oracle 并集覆盖 66.08%，不是 AP。风险侧在 r785 回溯集上 gated zoom 漏报 2/31=6.45%，Wilson 95% CI 上限 20.72%，不能 claim <10%。ChemEq25 25 类器材独立 test mAP@50 .9859，不代表风险识别。”

不能写：“准确率 84.51%”“漏报 <10% 达标”“GT 已修复/已验收”“84 张独立测试”“blind_v2 盲测结果”“全部开放可发布”。

---

## 4 准确率真相与独立测试集

> 这是全报告最重要的一章。**结论先行：现在没有任何一个“独立、未参与调参、未看过、有人工金标”的 test。** 56 / 52 / pilot15 全是 in-sample；fresh60/60b 无 gold 且已用；r785 是回溯；线上 n=0。所以下面所有数字只能叫诊断 / 探索 / 回溯，不能叫准确率，更不能叫验收。

### 4.1 数字台账（数字、分母、条件、能说什么）

| 指标 | 数字与分母 | 条件/来源 | 能报什么 | 不能报什么 |
|---|---|---|---|---|
| pilot15 含 Kimi 最佳 | **.8451**，TP 63/71，preds 252 | r836；同集约 74,637 次搜索；Kimi 预标 + 用户确认 | in-sample 探索上界 | “准确率 84.51%”“接近达标” |
| pilot15 无 Kimi | **.7918**（默认）/ .7951（搜索上界），TP 61/71，preds 904 | r816；逐源调参；bootstrap 95% CI [.6086, .9578] | 对照锚点；说明乐观程度 | 独立成绩；把 .7951 与 .7918 差（P=.884）当真实提升 |
| pilot15 LOO 去 Kimi | **.7224**（TP 56，preds 229） | r836；固定最优配方只删 Kimi，不重调 | 固定配方下 Kimi 是最大单源贡献 | “无 Kimi 只能 .7224”（无 Kimi 可达 .7918） |
| pilot15 直搬 56 | **.3980**，TP 244，preds 1501 | r837；配方不调参搬 56 | 同集过拟合，换集掉 44.7pp | 任何泛化声称 |
| 56 张旧 GT v1 含 Kimi | **.4674**，TP 255/439，preds 1424 | r837；约 24.5k 次同集搜索 | 只作历史旧尺 | 与 .3984 并列、说“提升/退步” |
| 56 张旧 GT +3px | **.4852 → GT v2 .3032**（TP 341） | r844 / r871 | “+3px 是旧松框红利”的教训 | 任何对外收益；不应启用 |
| 56 张 GT v2 含 Kimi 最佳 | **.3984**，TP 446/852，preds 1424 | r871；AI 共识 GT、in-sample | 当前唯一主口径诊断值 | “准确率 39.84%”“验收” |
| 56 张 GT v2 无 Kimi 重搜 | **.3654**，TP 487，preds 3156 | r871；同预算 no-Kimi 重搜 | 同行对照 +3.30pp | Kimi 净因果效应（换配方了） |
| 56 张 GT v2 无 Kimi r817 | .3390，TP 490，preds 3531 | r871 | 历史锚点 | 与 .3654 混写 |
| clean52 含 Kimi / 无 Kimi 重搜 | **.6954**（225/284）/ **.6192** | r871；GT v2 去掉 dense4 | 子集诊断 | 独立成绩；替代 .3984 |
| dense4 含 Kimi / 无 Kimi 重搜 | **.2712**（221/568）/ **.3077** | r871；95.8% GT ≤40px | 无 Kimi 在 dense4 反超 | “加 Kimi 一定更好” |
| oracle 覆盖 GT v2（6 方法并集） | **66.08%**，563/852；旧尺 74.26%（326/439）；全 10 源 73.9%（630/852） | r871/r887；任意源 IoU≥.5 即算覆盖，**不排序、不扣 FP** | 并有覆盖上限，离 90 仍远 | “oracle AP”“多投票可到 66%” |
| Kimi 单模 bbox56 | **.4044**，TP 220/439，preds 845 | r865；旧 GT v1 + 统一 prompt + temp=1 单次；88.75s/req，p95 239.26s | 横评最强单模，但非验收；不能在线 | 与 GT v2 .3984 并列；与 r837 Kimi-only .3157 混用 |
| DS latest bbox56 | **.1628**（TP 102/439，preds 493）/ **.2360**（TP 132/439，preds 780，显式归一化措辞） | r865；旧 GT v1；两套 prompt | 措辞小增益仍远不达标 | 把 .2360 当“模型升级” |
| qwen3-vl:8b 56 张 | GT v2 **.0782**（TP 115/852，preds 368）；旧 GT .1486；dense4 .0042；clean52 .2316 | r895；56/56 全量，parse 98.21% | 只适合离线低质量兜底，不建议投入 | “12 张 .3032 有希望” |
| qwen3-vl:8b 12 张 | .3032，TP 44/109，preds 74 | r865；2 张 dense 主导 | 历史过程值 | 与 56 张并列 |
| risk r785 union+zoom | **2/31=6.45%**，Wilson 95% CI [1.79, 20.72]%；gated repr 2/31 | r900；回溯，无独立 gold | 点估计过线但统计不达标 | “风险漏报 6.45% 达标” |
| risk r785 其他 | union 3/31=9.68%；v3.1 4/31=12.9%；v2 12/31=38.7% | r834/r872 | 回溯对照 | 验收 |
| auto 层 | **10/10**，auto FP **0/40**；候选触达 29/31=93.5%；静默漏 2/31 | r834/r900；只 10 张走 auto | auto 子集精度 | “系统总体准确率 100%” |
| 阴性自动 FP 整体 | **13/40=32.5%**（Wilson [20.1,48.0]）；any-tile 15/40=37.5% | r834/r900 | 分层报 FP | 把 auto FP 0/40 当总体 FP |
| per-type（gated r834） | reagent 18/18（P62.1%，FP11）；spill 6/6（P42.9%，FP8）；packaging 3/5（R60%）；heat 3/3（n=3） | r834 | 小支持数分层 | heat/packaging“达标” |
| risk71 真模型（GLM-4V-Flash） | 主跑 **5/31=16.13%**，FP 25/40=62.50%；API 复跑 **7/31=22.58%**，FP 27/40=67.50%；parse 71/71；p50 4.348s，p95 16.491s | r895；r785 回溯；同模型同 prompt 两次漂 ±2 | 开发探针，A/B 都报 | 只取较小的 16.13%；跨 prompt 比 |
| calibration 修复前 | 失败/空报告当 100% 置信 → ECE=0、Brier=0 | W3-EV-03 | 旧 ECE=0 是 bug 产物 | 任何“完美校准” |
| calibration 修复后 smoke | iter_v13 ECE .4002/Brier .3462；final ECE .3952/Brier .4227 | FIX_W3_EVAL | 校准诊断 | 准确率 |
| 应用内 benchmark | 默认旧 GT v1；UI 已标过时并写 GT v2 .3984；r892 8 张 glm AP0 | r886/r892 | 带尺子名的 UI 数字 | 直接叫“准确率” |

### 4.2 为什么不能当验收：五点机理

1. **同集搜索过拟合。** pilot15 .8451 来自 74,637 次评测选最大；56 的 .4674 来自约 24.5k 次；risk 的 prompt/zoom/阈值都在 r785 上定。同一批图上选参再报分，必然乐观。pilot15 配方直搬 56 只剩 .3980 是直接实验证据。
2. **GT 不是 gold，还可能同源循环。** GT v2 的 HR 基座与共识票来自 Kimi/DeepSeek/MiniMax，与被评的 Kimi-only、v3-only、best 共享家族；4 张 dense 图按审计挑出而非随机；risk 的 42 条 AI 共识 + 29 条用户裁决没有人工双标。
3. **样本量撑不起置信区间。** risk n=31：Wilson 95% 上限 20.7%；n=31 即使 0 漏报，二项近似上界仍约 11.0%。bbox 的 4 张 dense 图占 568/852 个 GT，是“框不到”不是“排序差”。20–40px 召回 37.9%（174/459）、<20px 27.0%。
4. **口径混用。** 旧 GT v1 / GT v2 / pilot15 三把尺，prompt 与采样、n 不同；heat 只有 4 框且不全、不进 AP；per-type heat n=3 仅探索；sample 级不是事件级（无 track_id，不能叫事件漏报率）。
5. **没有未用池、没有人工复核、许可未清。** fresh60/60b 无 gold 且已用；accuracy estimator 真实 n=0；benchmark56 许可 15 条待回源、`external_release_ready=false`；仓库转 private 未见完成确认。

**要真正说“达标”最低需要**：新未用池（模型没见过、调参没用过）→ 预注册指标与阈值 → 独立人工双标 gold（至少独立人审抽样）→ 冻结配方后不再看 test → 报点估计 + CI + 分层（bbox 的 dense 小框、risk 的 per-type/auto 层）→ 风险样本约百例级把 Wilson 上限压到 <10%。拿到这些之前，继续在同一批 56/71 上调参只是过拟合。

### 4.3 “当时错说法 → 现在正确说法”

| 当时流传 | 错在哪 | 现在应说 |
|---|---|---|
| “含 Kimi 多路融合 84.51%，离 90 就差 5 个点” | 15 图/71 框、同集 74,637 次搜索上界；直搬 56 只 .3980；GT 是 Kimi 预标 | “pilot15 in-sample 探索上界 .8451，不是准确率，不能验收” |
| “修完 GT 后从 .4674 掉到 .3984，方法退步了” | GT 从 439 变 852；旧 GT 漏 413 容器且框偏松 | “旧尺退役；新尺 .3984；旧值被高估” |
| “oracle 66.08%，说明多投票/融合能到 66%” | 全源并集覆盖，不排序不扣 FP；33.9% GT 无任何源覆盖 | “并集覆盖上限 66.08%，不是 AP，不是模型成绩” |
| “加 Kimi 后 56 张从 .3654 抬到 .3984，Kimi 有效 +3.3pp” | 两者都在 56 上调过参；含 Kimi 是新搜索，无 Kimi 虽同预算重搜但配方不同 | “同集对照 +3.30pp，有研究价值，不能当独立提升” |
| “无 Kimi 56 张只有 .3654” | 无 Kimi 更早锚点 .4169（旧尺）/.3390（GT v2）；还有 .4290（旧尺同预算） | “按尺子和配方逐行报，不能只报一个最低值” |
| “qwen3-vl:8b 12 张 .3032，本地有希望” | 12 张由 2 张 dense 主导；56 全量 GT v2 .0782 | “56/56 终评 .0782，不建议投入” |
| “风险漏报 6.45%，已 <10% 达标” | 2/31，Wilson 上限 20.7%；回溯；无独立 gold；一张 3.2pp | “点估计过线，CI 上限 20.7%，不能 claim <10%” |
| “auto 10/10、auto FP 0/40，系统很准” | auto 只 10 张；整体阴性自动 FP 13/40=32.5%；静默漏 2/31 | “auto 子集精度，不是总体正确率” |
| “risk71 第一次 16.13% 比复跑 22.58% 好” | 同模型同 prompt 同 workers，只是 run-to-run 抖动 | “两次都报：5/31 与 7/31；不挑较小值” |
| “calibration ECE=0，完美校准” | 修复前失败/空报告当 100% 置信；分层目录读成 0 份 | “旧 ECE=0 是 bug 产物；修复后 .39/.40 也只是诊断” |
| “应用内评测 AP50 46.74%，是项目准确率” | 默认读旧 GT v1；+3px 旧红利；同集调参 | “要带尺子名：旧 GT .4674 vs GT v2 .3984，均 in-sample” |
| “GLM 风险 38.7% 漏 / 80% FP 是最新成绩” | 那是 r865 prompt v3.1；r895 默认 prompt 得 16.13%/62.5%，prompt 不同不可比 | “同模型不同 prompt；r895 是回溯探针” |
| “Kimi 单模 .4044，准确率四成” | 旧 GT v1 + 统一 prompt + temp=1；与 GT v2 .3984 不同尺 | “最强单模，仅诊断；不能在线” |
| “1 FPS 达标＝实时” | in-stream 1.000 但含尾 .817、p95 14.86s、max 27.10s | “流内平均贴线，含尾不达标，告警可能是 15–27 秒前画面” |

### 4.4 模型的角色要分开：开发助手 / 被评测 / 评测标签票源

- **开发助手**能逐任务点名归因的有：**CommandCode `deepseek/deepseek-v4.1-flash`**（r896 全部 28 路审计与后续修复的派工）与 **Kimi Code 通道**（12-18 前后独立评审 / 子 Agent，具体 model id 未逐条记录）。
- **同快照日志**里与项目相关的开发会话实际出现 **8 provider / 22 组合**（第 8 章全表）；`stepfun step-5`、`deepseek-account deepseek-flash` 的 token 与 commandcode 那条相当甚至更多。日志只证 usage，不能逐模型证用途，所以不能说 15.04B 都是 deepseek-v4.1-flash 花的。
- **被评测/试过的 VLM/LLM 至少 12 个**：Kimi Code k3.1-pro、DeepSeek V4.1 Flash latest/fast、DeepSeek 旧 v3 4-pass、Qwen3.8-Omni-Flash、nemotron-3.5-super-vl、deepseek-v4-flash-vision-exp、MiniMax m3.1-flash、glm-4v-flash、qwen2.5vl:3b、qwen3-vl:8b、gemini-3.5-flash-lite；另有 3 个只做文本裁判（Qwen3.8-Flash、DeepSeek-V4.1-Flash、GLM-5.4），MiniMax-M4/StepFun step-5 因 402 未入列；gpt-4o-mini、claude-sonnet-4-5、qwen3-vl-flash、qwen-vl-max 预设/接线但**未见真跑**，不能引用成绩。
- **同一模型有双重/三重角色**：`deepseek/deepseek-v4.1-flash` 既是开发助手，又是 bbox56/risk71 被评测模型；`k3.1-pro` 既是 bbox 被评模型，又给 blind_v2 当复核票；glm-4v-flash 既是当前默认视觉模型，又是失败基线。数模型要按“角色 × 时段”，不重复算、不混用成绩。
- **oracle 不是模型**；`configs/model_prices` 别名、`model_zoo` 适配器注册名（grounding_dino、sam2、rf_detr、qwen3_vl、anomalib、supervision、trackers）都不是“用过的助手模型”；`configs/model_zoo.json` 7 个适配器全部 disabled；qwen3_vl 只复用用户现有 LLM 配置。

---

## 5 研究成果：多路融合与 Kimi / DS 接入

> 这一章讲“值得肯定”的部分，但每条数字都带条件。**可以讲的是研究信号、可复现运行时与可审计架构；不能讲的是“已证明准确率提升/已验收”。** 素材：草稿 C §2、草稿 E（Kimi 外部评审视角）、草稿 A §4、RETRO_MODELS。

### 5.1 研究资产盘点：真的有东西

- **多源融合运行时**：`src/bbox_fusion.py` 的 WBF / union-nms 与 `compute_ap50`（类无关 container，conf 降序贪心匹配 IoU≥.5，all-point AP50，无 conf 截断）；`configs/fusion_sources.json` 记录权重、逐源 conf 阈值、iou、conf_type、count_norm、启用顺序。**8 个候选源、≤4 源约束**；后来加入 `kimi_vlm`、`vlm_v3` 并补齐 56 票；前台有“我的视觉模型”用户自配源与权重。
- **用户自配多模型接入层**：`src/model_profiles_r888.py` 多档案 = API Key + 端点/模型 + `recognition / risk / orchestrator` 三类用途；多 Key 可增删改、用途可多选；旧 `llm_config.json` 首次迁移；公开视图 / 候选 / 日志 / 备份全链路不回显 Key。支持 OpenAI 兼容、Anthropic Messages（协议单测）与 Ollama/LM Studio/vLLM 本地接口。**这是“用户自己的 key、自己的模型也能接”的真实资产。**
- **调度与治理**：`model_dispatcher_r880`（候选顺序、去重、失败换候选、routing_log、usage）、`model_roles`（只 secondary shadow）、`dispatcher_llm_r884`、`cost_tracker_r885`（预算门、估算成本）。r896 修了 roles 未接运行时（MR-01）、同 Process 复用串 usage（LLM-01/PIPE-03）、预算字段无消费者（CT-01）等。
- **统一横评**：`vlm_bench_r865` 用同一 prompt、同一旧 GT v1、56 张（gemini 12 张）跑至少 12 个模型；`risk_bench` 跑风险回溯；`local_big` 跑本地 qwen 56/56；`CODE_AUDIT` 等。模型“角色适配”比“谁最强”的排行更有意义。
- **可解释的证据边界**：事实候选 → 规则 → 证据只可降/驳 → 三态判定；无证据/门冲突/分析失败转人审；哈希链账本、版本化反馈与原子回滚、反馈默认不自动生效。默认主链只有一个 VLM 调用阶段，其余是确定性代码——这是与“上传图片问大模型”的本质区别。

### 5.2 融合/接入数字逐条核对（含条件）

| # | 比较 | 数字 | 来源 | 条件 | 能说 | 不能说 |
|---|---|---|---|---|---|---|
| F1 | pilot15 无 Kimi 旧默认 → 含 Kimi 新最佳 | .7918 → **.8451**（+5.33pp）；TP 61→63；preds 904→252（−72.1%） | r836 | 同 15 图/71 框；8 源池 ≤4 源；74,637 次评测；含重新调参，不只是一票 | 同集新搜索最佳比旧默认高 5.33pp | Kimi 净增益 5.33pp（增益含换配方） |
| F2 | 固定最优配方 LOO 去 Kimi | .8451 → **.7224**（−12.27pp，TP 63→56） | r836 | 不重调，只删源 | 固定配方下 Kimi 是最大单源贡献 | “无 Kimi 只能 .7224”（无 Kimi 可达 .7918/.7951） |
| F3 | pilot15 无 Kimi 搜索上界 | **.7951**（TP 61，preds 904） | r816/r813 | 同一 15 图；GDINO 权重 1.5；bootstrap CI [.6086,.9578] | in-sample 上界；阈值敏感（OWL .19→.20 掉 .93pp） | “独立 79.51%” |
| F4 | 严格全局统一门控 best | .7579 | r816 | 所有源 conf_thr=0，≤4 源 | 逐源调参带来约 3.4pp 乐观 | 最终方案 |
| F5 | 56 张旧 GT v1：无 Kimi 锚点 → 含 Kimi best | .4169 → **.4674**（+5.05pp）；同预算无 Kimi .4290 → .4674（+3.84pp） | r837 | 旧 GT 439；56 已调参；配对差 CI [0.97, 8.26]pp（仅 vs .4290） | 同集对照有增量、方向一致 | 独立提升；因果净效应 |
| F6 | 56 张旧 GT v1 Kimi-only | **.3157**（TP 218/439，preds 864） | r837 | 旧 prompt、旧 GT | 单模基线之一 | 与 r865 的 .4044 并列（prompt/采样不同） |
| F7 | 56 张 GT v2：无 Kimi 重搜 → 含 Kimi best | .3654 → **.3984**（+3.30pp） | r871 | GT v2 852；都为同集搜索配方 | “换 GT v2 后方向仍在，幅度收窄” | “提升 3.3pp 已证明” |
| F8 | clean52 | 无 Kimi 重搜 **.6192** → 含 Kimi **.6954**（+7.62pp） | r871 | GT v2 去掉 dense4；52 张 GT 未变 | 子集对照方向 | 独立成绩；.6954 是“准确率” |
| F9 | dense4 | 含 Kimi **.2712**（221/568）< 无 Kimi 重搜 **.3077**（260/568） | r871 | GT v2，4 张 dense，95.8% GT ≤40px | “dense 上 no-Kimi 反超”的设计事实 | “Kimi 在任何子集都提升” |
| F10 | pilot15 配方直搬 56 | **.3980**（TP 244，preds 1501）< 无 Kimi .4169 | r837 | 旧 GT | “同集配方迁移会掉”的泛化教训 | “pilot15 可外推” |
| F11 | 56 GT v2 无 Kimi 锚点 | r817 **.3390**；同预算重搜 **.3654** | r871 | 两套不同无 Kimi 配方 | 两行都报 | 只取 .3390 说“无 Kimi 很差” |
| F12 | 单模型横评（统一 prompt，旧 GT v1） | Kimi **.4044**；Qwen3.8-Omni .3049；nemotron .2391；DS-vision .2202；DS latest .1628（归一化 .2360）；qwen2.5vl .0117；GLM-4V-Flash **.0000** | r865 | 旧 GT、56 张（gemini 12 张）；Kimi temp=1 单次 | “单模最好也只有 .4044，远低于 90%” | 与 GT v2 融合数字并列排序 |
| F13 | oracle 覆盖 | GT v2 6 方法 **.6608**；旧尺 .7426；全 10 源 .739；Kimi+v3 仅 .478 | r871/r887 | 并集覆盖、不排序、不扣 FP | “多投票上限卡在覆盖，不是排序” | “oracle AP” |
| F14 | 风险横评（r785 回溯） | GLM 38.71%/80%（r865 prompt v3.1）；DS latest 12.9%/22.5%；qwen3b 12.9%/97.5%；r895 GLM 默认 prompt 16.13%/62.5% | r865/r895 | 都 r785 回溯；prompt 版本不同 | 回溯探索 | 跨 prompt 排行；验收 |

**读法。** F1/F5/F7 是同一故事的三把尺：加 Kimi / 换配方有意义，但幅度随尺子变化（+5.33pp → +5.05pp → +3.30pp），“重新调参”“换 GT”“换子集”始终混在一起。最诚实的一句是：**Kimi 是一个有贡献的离线融合源；当前没有证据把它写成“准确率提升”的因果结论。** 但也不要反过来否定：LOO −12.27pp、多尺方向一致、WBF 对无 Kimi 的可观增益，是实打实的研究信号。

### 5.3 Kimi / DS 是怎么进来的

- **Kimi**：12-18 前后 Kimi Code 通道已验证（vision 输入 105/105 可用），承担独立评审与子 Agent；12-19 20:07 用户说“Kimi k3.1 的识别图像能力挺厉害，可以交给它复核”；12-20 20:37 主路改大模型后，首个 Kimi 盲评保守漏报 **21/31=67.7%**（auto 13/23=56.5%）；12-21 07:37 用户明确“允许用 Kimi，但只能用 Kimi Code（用于识图融合）”；07:40 正式进入多路融合。Kimi 单模 bbox .4044 最强，但 88.75s/请求，**1 FPS 线性外推需约 89 并发**，不适合在线逐帧主路，只适合离线候选源/复核源/融合票源。
- **DS**：12-14 18:46 用户说“glm5.4 固然好但是贵，试试看 ds”；12-20 21:39 DS VLM v2 盲评漏 **12/31=38.7%**，比 Kimi v1 的 67.7% 好；DS 同时是被评测模型（bbox 最高 .1628/.2360）、融合源之一（`deepseek_vlm`）、r896 开发子 Agent。它便宜、快，是“可用主路候选”，但 bbox 仍未达标。
- **角色适配发现**：Kimi 强但慢，适合离线复核/融合；DS 在视频吞吐上更有工程价值；Qwen3.8-Omni 居中但慢；GLM-4V-Flash 的 bbox 为 0、风险漏报高，只留连接测试/演示；本地 qwen3-vl:8b 56 张 .0782 不建议继续投。**“强模型 ≠ 能上线”。**

### 5.4 可以报什么、不可以报什么

**可以报**：
- “我们搭了 8 源、≤4 源、WBF + 逐源门控的多路融合运行时，以及多模型档案/用途路由/成本护栏”——有代码、有测试、有页面。
- “在 pilot15 上，无 Kimi 旧默认 .7918，含 Kimi 新最佳 .8451（in-sample 探索上界）；LOO 去 Kimi 掉到 .7224。”
- “换 56 张旧 GT、再到 GT v2，含 Kimi best 的 in-sample AP50 为 .4674 → .3984；无 Kimi 同预算重搜 .4290 → .3654；方向一致但幅度收窄。”
- “GT v2 下 oracle 覆盖 66.08%，说明只在当前已有来源之间继续加票、融合或重排，不足以达到 90%；需要更准的新来源、人工框或小目标方法。dense4 无 Kimi 反超，说明收益是结构性的而不是普适的。”
- “单模横评 Kimi .4044 最强，但仍不到硬线的一半，且 88.75s/req 不能在线。”
- “用户自配多模型/Key、连通测试、按用途路由、预算门和失败回人审的接入层是真实做出来的资产。”

**不可以报**：
- “准确率 84.51%/85%”“加 Kimi 准确率提升 5.33pp”“已证明 Kimi 有效”“56 张 .3984 是验收成绩”“oracle 66% 可达到”“按这套配方换新图也差不多”。

**探索价值也要如实肯定。** 它第一次把“单模型不行 → 多源融合”量化成可复现实验：哪些源互补（Kimi LOO −12.27pp）、现有源覆盖诊断在哪（oracle 66.08%）、换尺后掉多少（GT v2）、调参收益为何不能迁移（.3980）。这些“否定结果”是研究资产，逼出了 GT v2 与后来的逐行审计。

### 5.5 Kimi 外部评审视角的要点（草稿 E）

- 真正做成的是“可运行、可配置、可观测、带人工复核与失败兜底、有版本与回滚意识的多模态实验室风险分析研究原型”，不是经过独立验证的高准确率检测器，不是无人值守安全员，也不是新视觉算法。
- 三层评价：**工程层**完成度较高且有实质增量；**算法层**有多源融合的有价值实验，但未形成泛化结论；**科学验收层不成立**。`约 62%` 是项目自评，不是外部可复现测量值。
- 审稿人最可能问：GT 有 AI 参与是否循环验证？融合提升是否来自数万次同集搜索？是不是只是调用多个商业 API？oracle 很低是否没研究价值？测试全绿、P0/P1 清零为何还 NO-GO？——回答都指向：承认边界，把贡献放在证据约束、失败关闭、人审路由、隐私/预算边界、可回滚反馈与系统审计方法上，并用新实验证明，而不是押在 84.51% 上。
- 建议的主 claim：“我们实现并系统审计了一个证据约束、失败保守、可人工复核、支持多模型替换和版本回滚的实验室风险分析原型；其价值在于把不确定 VLM 输出接入可审查的安全工作流，而不是宣称替代人工安全员。”探索性副 claim：“在内部同集实验中，异构 VLM 候选融合提高了容器 AP50，但增益随场景变化，密集小目标仍是主要瓶颈；需冻结配方后在独立人工标注数据上验证。”
- 必须补的实验：预注册→未用新图→人工双标 gold→真消融（base/Kimi only/DS only/base+Kimi/…，AP/召回/FP/路由/延迟/成本全报）→配对 bootstrap/Wilson/McNemar→端到端部署与失败实验→保留失败案例专章（见 12.3）。

---

## 6 踩坑全集与死路

> 6.1 是 C 稿重写后的 **60 条**（C1–C60），一条不漏；6.2 是 P2 里最该记住的；6.3 是 G 稿的死路/负结果。带 ID 的都能回 `CODE_AUDIT_r896_MASTER.md`；`已修` 只指有 FIX 报告 + 相关回归。

### 6.1 坑全集（C1–C60）

**数据/口径类（C1–C12）**

| # | 现象 → 根因 | 教训 / 现在怎么防 |
|---|---|---|
| C1 | pilot15 .8451 被当能力；直搬 56 只 .3980——同一批图选权重/阈值/iou 再报分（74,637 次） | 搜参集 ≠ 测试集；只写 in-sample 上界；数字带“谁选过参” |
| C2 | 旧 GT .4674→GT v2 .3984 被读成“退步”；+3px .4852→.3032——旧 GT 漏 413 框、框松 | GT 一变全部重算换尺；旧尺退役、+3px 关闭；GT v2 唯一主尺 |
| C3 | W3-EXP-01(P0)：纠错 test 图可把 id/标签写进 experience——`check_no_leakage` 只在 build() 调 | 防泄漏要拦所有入口；`record_correction` 已加检查；canary 证明会抛 |
| C4 | “经验增益 +4~7pp”实为 59% 收益来自 3 张图、功效 1.5%、阶梯后 +1.2pp 噪声 | 对照只变一个变量；小 n 显著不等于显著；8 变体阶梯作诚实基线 |
| C5 | qwen 12 张 .3032→56 张 GT v2 .0782——2 张 dense 主导、旧 GT 不同尺 | 只报同尺、完整 n；过程值不对外 |
| C6 | risk 6.45%、auto 10/10、heat 3/3 被说成达标——CI 上限 20.7%、auto 仅 10 张、heat n=3 | 点估计过线≠过线；先报层再报 n；带 CI |
| C7 | oracle 74.26%/66.08% 被当“多投票可达”——并集覆盖不排序不扣 FP | 覆盖上限不是 AP、不是模型能力 |
| C8 | GT 是 AI 共识非 gold；benchmark56 许可漏 3 张、15 待回源、`external_release_ready=false` | GT 要 provenance；数据卡写谁标、可否发布 |
| C9 | accuracy estimator 真实库 n=0、events 7 全 simulated | 本地估算≠验收；必带“本地估算、非独立验收”；漏报不可估 |
| C10 | 多帧当多事件、sample 当 event——无 track_id；EVALUATION_PROTOCOL 固定 sample 级 | 指标名与评测单元绑定；无事件级证据不写事件漏报率 |
| C11 | fresh60 一致性当准确率；fresh60b union 40/60 当召回——无 gold | 一致性只说明都看到了相似东西；不当验收 |
| C12 | 应用内 benchmark 仍旧 GT v1——基准包先于 GT v2 落盘 | 数据和显示同版本；UI 已标旧值过时并写 GT v2；sidecar 切换仍建议 |

**评测脚本/统计类（C13–C25）**

| # | 现象 → 根因 | 教训 / 现在怎么防 |
|---|---|---|
| C13 | S4-02：benchmark usage 被写死 None、tokens 恒 0；台账把估算当已测 | 估算不得冒充实测；已修，risk71 并列 A 91,214 真 usage / B 0 |
| C14 | CT-01：预算字段无消费者，设了照跑；plan 也不拦 | 只存不读=假开关；已修：check_budget、未知价 fail-closed、402、逐请求 gate；残余并发 overshoot≤w−1、旧直连无逐次计量 |
| C15 | W3-EV-03：失败/空报告当 100% 置信 → ECE=0、Brier=0 | 缺数据不是满分；已修：analysis_errors→None + failed_samples 单列 |
| C16 | W3-EV-01/02：只读顶层→分层报告 0 份；以“有报告”为总体 | 分母必须是 label 总体；递归 + sample_id + 重复 ID 显式失败；已修 |
| C17 | W3-EV-05/06/07：置信门丢光候选却可能返 clean；guard 说 human 但 frame 仍可 false；集合不一致不报 | 多门共享 cross-check；不一致 fail-closed；已修 |
| C18 | W3-EV-04：YOLO 失败当 0 物体且 ok=True；W3-EXP-03：miss_rate 不把失败算漏报 | 工具错误冒泡 ok=False；失败在 recall 里是 miss；已修 |
| C19 | W3-EV-08/09/10：κ 宣称一致但 CI 重叠、`or True` 空校验；rejected 错别字仍污染 FPR | 配对 Δκ CI；非法抛 ValueError；rejected 先单列；已修 |
| C20 | benchmark 延迟/并发建议只用成功样本 | 计时要有分母；P1 未修；引用 r878 推荐并发须带边界 |
| C21 | W3-EXP-02：报告写死 43/25 与结论；W3-EXP-04：消融 full 只留 8/16 条 | 报告数字从结果算；分组要 hash/条数校验；已修 |
| C22 | 同模型同 prompt、temp 0，risk71 两次 5/31 vs 7/31、25/40 vs 27/40 | 单次不是真值；A/B 并列不择优；要分布需多次 |
| C23 | 加审计字段后 record_hash 0/90 与旧存盘不同，被当回归失败 | 字段变→hash 变是预期；旧报告保留、新副本另存 |
| C24 | qwen parse 98.21% 仍 AP .0782；GLM bbox parse 44.64% | parse 与 AP 分开写；格式能力不是定位能力 |
| C25 | MB-02 合法空框判 parse 失败；MB-01 坐标 900–1000 误判归一化；MB-06 取第一个示例块；MB-04 丢带 error 的 usage | 评测脚本也要被审；均 P2 未修；MB-01/02/06 会直接影响 AP/parse |

**代码/事实/并发/安全类（C26–C43）**

| # | 现象 → 根因 | 教训 / 现在怎么防 |
|---|---|---|
| C26 | S4-01(P0)：`record_id` 当路径，绝对路径分支可读任意本机 .json | ID 与路径分离；allow_path=False + session roots containment；已修 7 回归 |
| C27 | A-01(P0)：crop 复检重建 facts，清空已 confirmed 的 ppe_missing 0.8 | 补证据是 merge，按身份保留旧字段；`_merge_facts_after_tool` 已修，14 回归 |
| C28 | W3-LAB-01(P0)：无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇；反向“水”命中双氧水 | 中文整名 + 限定词/白名单 + 负例；已修；06/03/04 二轮已修 |
| C29 | W3-LAB-02(P0)：VLM 自报名 + 任意含“瓶” + 库存命中 = confirmed 并伪造 label_text | VLM 自报不是 OCR 标签；`vlm_unconfirmed` 一律；已修 |
| C30 | RULES-01 严重度 max() 选反，high 被 medium 盖；RULES-02 “无明火”被当热源 | 排序显式 + 单测；否定窗口；已修 |
| C31 | A-05/POLICY-01/02：41 个可调参数 26 个 gate 没读；`risk` 被映射 suppressed | 新字段 grep 消费者；枚举唯一入口；已修（+56 回归） |
| C32 | LLM-03/MD-01/PF-01/02：多图直连绕 local_only；只看 kind=local 不校验 host；`127.` 前缀冒充回环；远程 http 明文 | URL 解析后 host 精确 + scheme；已修 |
| C33 | VID-01：监控流接受任意 URL/本地路径（SSRF + 任意本地视频）；URL 凭据进 repr/日志 | allowlist、本地 path 限根、日志打码；已修（+VID-02/04/06） |
| C34 | UI1-01：高危默认不勾→静默豁免 PPE；结果从不回显 | 安全默认保守；豁免必须显示；已修：默认勾选 + warning + 明细 |
| C35 | S3-02：登记表 40 并发只留 30；S3-05 YOLO 台账 30 线程只剩 2；W3-SH-13 账本跨实例无锁 | 共享 JSON 要锁 + 原子写或换库；S3-02 已修；S3-05/W3-SH-13 仍 P2 |
| C36 | LLM-01/PIPE-03：同 Process 复用累积 usage/routing，第二次串第一次 | 按 run 归零/拷贝；已修 |
| C37 | ST-01/RT-01..03：VLM 挂死占槽、stop 阻塞、drain 无限等；adapter 不校验 schema | 所有并发路径要 timeout/cancel/槽回收；已修 84 passed |
| C38 | 防抖三坑：默认 camera 跨上传共用；r893 锁补丁没落主线；缓存/合并帧重复计 streak | 锁跨实例、共享 state、独立新帧定义；r895 修（upload scope + 6 回归）；父 agent 必须主线复跑 |
| C39 | W3-SH-03 verify 默认 recover_tail 先删坏尾；SH-02 rollback 先截 ledger；ORCH-01 只回滚 ledger | 验链只读、修复 opt-in；读全→备份→原子 replace；已修；r900 evidence-audit 原自跑 19 passed / 3 xfailed（EA-08×2、EA-09、EA-10）；EA-10 后续已修，EA-08/09 未收口，修复后同口径复跑待补 |
| C40 | A-02/SO-01/W3-MISC-03 rejected 被复核/降级/apply_rules 复活；S3-01 回滚旧版被当草案撤回 | rejected 单向终态；两阶段提交；UI 读回真实；已修 |
| C41 | W3-SH-01 深度 6 先 str(dict) 漏 secret；EV-01 任一 false 即无危害；EV-04 裸对象判 ok | 脱敏覆盖任意深度；全看到 false 才 suppressed；已修 |
| C42 | EV-09：adapter 只映射 items+reagent_checks，ppe/flammable/packaging/container 永远 no_rule_candidate | 不支持要显式 `adapter_unsupported_risk_type`；二轮已修 25 回归 |
| C43 | RULES-03 OCR 已读标签、label_precheck missing 仍 confirmed；RULES-05 矛盾判 rejected；W3-LAB-09 任意护目镜框豁免；10 OCR 0.11 仍确认 | 安全结论在矛盾时不能偏向“安全”；09/10 二轮已修；03/05 多 P2 未修 |

**工程/流程/UX 类（C44–C60）**

| # | 现象 → 根因 | 教训 / 现在怎么防 |
|---|---|---|
| C44 | 长会话 OOM：294MB/98,318 行/1,709 轮 | 先落 HANDOFF 再开新会话；历史保留 |
| C45 | 文档数字不同步（D01–D09 旧 GT/oracle/passed…）；到 r895 才 9/9 | 数字要有唯一来源/口径负责人；README 标历史 |
| C46 | r893 报告说锁已在副本验证，主线仍实例锁，r895 才发现 | 子 agent 报告≠已合入；父 agent 主线 grep+重跑 |
| C47 | 只跑相关测试 43/115/231/821，没有每轮回全量 | 里程碑必须全量；终态 3736 passed |
| C48 | 整仓 pytest 误收集第三方测试；设 PYTHONIOENCODING=utf-8 反而 video CLI gbk 解码失败 | 固定 `.venv\Scripts\python.exe -m pytest tests -q --tb=short`；不设该环境变量 |
| C49 | “全量观察 3704 passed / 4 failed”被当可交付：3 条 CT-01 未修 + 1 GBK flake | 失败先归因分组；修完重跑；大部分绿≠交付 |
| C50 | 多 agent 同时改 server.py/ui，存在覆盖 | 同一文件同一时间一个 owner；写范围表 |
| C51 | 28 路无上下文导致 4 组 P1 重复（PT-01=S2-01、A-05=POLICY-01、A-06=POLICY-02、PIPE-03=LLM-01） | lead 先去重再派修；87 个独立问题 |
| C52 | swarm 噪音：500 条中 240 接活/221 完成/39 其它（约 92% 播报）；89 条审计合规 26/不合规 12 | 完成=报告+测试+清单；lead 读文件不听“成功” |
| C53 | 子 agent 回执署名 user（2 条）；无父上下文先干 | member 必须真实子 agent；prompt 就是交接文档 |
| C54 | UX-02：首屏 5 层提醒占满，1440×900 看不到上传区；专家模式一样 | 未配置只留 1 个主 CTA；已配置折叠；已修，余量仅 3.4px |
| C55 | UX-01：390/360 顶栏塌陷、横向滚动 | 窄屏删信息而非硬挤；测 scrollWidth；已修，手机 order 只改视觉 |
| C56 | UX-03：两套模型/Key 入口打架，推荐按钮落旧单模型 | 一条主路径 + 显示生效模型与来源；已修，关系仍收敛 |
| C57 | UX-04 点记录回页首；UX-05 mock 0 次/失败/3 次同屏；UX-06 判定与 guard 矛盾 | 跳转后可见才算打开；mock/未启用/真失败/空输出分说；一个状态一个真相；已修 |
| C58 | UI4-01 失败还标已完成；UI4-02 有风险帧数写成需复核；UI4-03 轮询失败丢 job 句柄 | 错误优先；label 与字段一一对应；付费动作幂等；已修 |
| C59 | UI3-01 被拒文件旧图还在；UI3-03 260ms 抢跑；UI3-04 坏 bbox 仍提交旧框 | 失效即清 state；await 不靠猜时间；校验失败阻止提交；已修 |
| C60 | UX-07 花费 6 位小数；UX-08 评测完还“运行中”；UX-09/10/11/12/13/14 等 8 条 UX P2 | 信息层级也是安全；**P2 8 条未单独修；UX-07/12 仅部分缓解** |

### 6.2 重要 P2：P2 不是“全是打磨”

P2 334 条只有少量随批顺手修（PIPE-04/05/06、VID-02/04/06、S4-03、S3-03、PREFS-03/06/07 等）。以下是最该记住的（多为未修，逐条核验未做）：

| P2 ID | 坑 → 为什么危险 | 状态 |
|---|---|---|
| MB-01 | 像素框最大分量 900–1000 被误判 0–1000 归一化，整图框重缩放 → 改 AP/TP/排序 | 未修 |
| MB-02 | 合法空框 `{"boxes":[]}` 判 parse 失败 → parse_rate 被拉低 | 未修 |
| MB-03 | 跨源 302 仍转发 `Authorization: Bearer` → Key 可能被带到第三方 | 未修 |
| MB-05 | pilot 图在全量里重跑一次，顶层 token 只算全量 → 多付一次调用 | 未修 |
| MB-07 | 同一次评测两个 cost_estimate 差 2.67 倍 → 不知信哪个 | 未修 |
| MB-08 | 并发/滞后建议只用成功请求 latency → 失败越慢越乐观 | 未修 |
| MB-09 | pilot 校准后的全量预估在花完全量钱之后才生成，无中途确认 | 未修 |
| CT-02 | 有未知单价调用时 exceeded 永远 False → 未知价天然绕预算门 | 未修 |
| CT-03 | JSONL 一行 token 非整数，`summary("all")` 整体崩、成本面板 500 | 未修 |
| S3-05 | YOLO 纠错台账 30 线程并发只剩 2 条 → 人工证据无声丢失 | 未修 |
| S3-09 | `/api/evidence/verify` 错误 detail 带本机绝对路径 | 未修 |
| VID-08 | PDF 默认只列 8 条发现、6 条建议，截断无提示 | 未修 |
| VID-10 | native_fps=0 时把帧序号当秒 → 时间线/事件时长虚假 | 未修 |
| VID-16 | PDF 接受报告里任意绝对路径图片并嵌入 → 读本机任意图片 | 未修 |
| VID-18 | 帧目录默认共用并 cleanup，同名/并发互删互覆盖 | 未修 |
| W3-BR-03 | CorrectionRecord 缺 id 时多条共享空 ID，approve('') 静默改第一条 | 未修 |
| W3-BR-05 | `CaseMemory.retrieve(limit=0)` 返回全部匹配（`matched[-0:]` 反转） | 未修 |
| W3-BR-09/10 | independence_note 换字段即“独立”；稀疏元数据也 independent=True | 未修 |
| W3-BR-12 | summary.high_risk 把 rejected/simulated 的高 severity 也计入 | 未修 |
| W3-BR-14/15 | 大整数 OverflowError / 非 UTF-8 sidecar 逃出契约 | 未修 |
| W3-SH-07 | 0 报告时 Brier/ECE 变 NaN，CLI 仍 exit 0 写非标准 JSON | 未修 |
| W3-SH-08 | 保存的 thresholds 上线预测完全没用，恒用 0.9/0.85 | 未修 |
| W3-SH-10 | labels 缺失的报告当“全正常”负样本 | 未修 |
| W3-SH-13 | shadow ledger `_lock` 只是实例级 RLock，跨实例无文件锁 | 未修 |
| W3-SH-17 | 模型阈值在训练集按 F1 选，无验证集，又在 test 报 → 系统性乐观 | 未修 |
| W3-MISC-05 | “通风橱1，无异常”被“无”字命中 → unknown，融合无法按区匹配 | 未修 |
| W3-MISC-10 | apply_rules 非幂等：重复追加不确定并重复计数 | 未修 |
| W3-MISC-15 | EMPTY_STORE 浅拷贝共享 items；删表后 upsert 污染全局 | 未修 |
| W3-MISC-20 | prompt_block(limit=12)：第 13 条起登记了也不进提示词 | 未修 |
| EV-02 | 候选里 null 占位压掉 context 已给事实 | 未修 |
| EV-05 | confidence 裸 float()，NaN/Inf 进排序/round，guard 仍 ok | 未修 |
| EV-11 | active_evidence token 预算重复计 prompt → 提前超预算 | 未修 |
| EV-14 | 语义依据门把必要条件当充分条件（ppe 只要 category=person） | 未修 |
| PREFS-05 | 排队等并发名额仍占全球许可 | 未修 |
| PREFS-06 | preferences 读改写无锁，并发保存丢字段 | 未修 |
| PREFS-08 | 事件 resolve 后还能 confirm/reject，旧处置清不掉 | 未修 |
| PREFS-10 | IncidentService 与 RiskLedger 零生产调用，只在 tests | 未修 |
| PREFS-11 | RiskLedger check_same_thread=True，put 无锁无事务 | 未修 |
| RULES-03 | OCR 已读到标签，label_precheck 说 missing 仍 confirmed | 未修 |
| RULES-05 | 自相矛盾事实判 rejected 而非 uncertain → 矛盾时偏向“安全” | 未修 |
| RULES-10 | ppe_checks 与 ppe_precheck.people 同一人评两遍，位置编号错 | 未修 |
| POLICY-03 | 用户确认的 7 类风险口径 profile 没有产品入口、不进默认 pipeline | 未修 |
| POLICY-04 | save_policy/CLI --out 直接 write_text 非原子覆盖 | 未修 |
| S3-03 | `/api/alerts?limit=200` 实际最多 50；limit=0 返回 1 条 | 未修（或随批） |
| W3-SH-12 | 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required | 未修 |
| UI3-15 | 分析无超时/取消；UI2-09 无“清除已保存 API Key”入口 | 未修 |

**小结**：MB-01/02、MB-03、S3-05、W3-SH-13、W3-BR-09、W3-SH-10/17、RULES-05、PREFS-08/10/11、CT-02 等会直接让数字虚高、凭据外泄或人工证据丢失。不能拿“P0/P1 全修”当“系统没明显坑”。

### 6.3 死路与负结果（G 稿）

**（1）检测巧招：单试全不行。** 统一底坐 56 张旧 GT 439 框，.4674；GT v2 852 框下同一融合 .3984。

| 路线 | 实测 | 为什么不行 / 去向 |
|---|---|---|
| tile 3×3 | tile-only .1773/TP187 < v3 .3366；best+tile 事后 .4819（+1.45pp）；clean52 仅 +.50pp；5 源重搜 .4627 <.4674 | precision 差、格子幻觉、增益集中在 4 张坏 GT dense；不进默认，只作 GT v2 票源 |
| 高分辨率 3×/5× tile | 2 图/35 GT：AP .0789→.1466；20–40px recall 1/10→4/10；risk_164 .1273→.0636；18 tile 15 分钟 | 只救一种尺寸桶、不能规模化（56 张推演约 504 VLM/7 小时）；紧框后来当 GT v2 重标基座 |
| SAM/SAM2.1 精修 | SAM-B tight .4180、SAM2.1 tight .4504 < .4674；最佳 SAM 规则 .4753/.4785；无 SAM +2/+3px 对照 .4764/.4838，CI 跨 0 | mask 削掉瓶口/瓶盖余量；不接主流程，只可作重排/过滤特征（未证） |
| crop-refine | 直接替换 .3912（−7.62pp）；唯一正“外扩包络 +2px” .4891 对纯外扩 .4852 仅 +.39pt；clean52 反降 .76pt | VLM 把框收更紧；收益仍是“框大一点”；停 |
| SoM 候选编号挑改 | 56 张 .1934/TP137；12 张 .2076 vs 基线 .4355；top-40 硬召回 54.2%、完美 oracle .5386；keep precision 20.9% | 截断先输 + 挑选/修改再输；模型像判“像不像瓶子”；不再继续 |
| grid 坐标网格 | inline .1816、边距 .0720 < 同措辞 control .2360；改成显式“0–1000 归一化”后 .1517→.2360（+8.3pp，CI 不跨 0） | 网格是干扰；留下唯一东西是坐标措辞 |
| 外扩 +3px | 旧 .4674→.4852；pilot15 最优 +1（.8543），+3 .8258；clean52 .6954→.6956；fresh60 DS→Kimi +4 .4917 但反向 .3666；GT v2 .3984→.3032 | 旧 GT 松框红利不是能力；默认关（post_expand_px=0） |
| prompt v4 / 整图 2× / WBF3 | .0771 / .0790 / .0988；再外扩 .1209；pilot12 看似 .0324→.0692，全量只 +.0019 | prompt 写细产生成排空框；不采用，终止“再写一版 prompt” |
| 4-pass / agent 多裁 v3 | 旧 prompt 4-pass v3 .3366/TP180；GT v2 只剩 .2167 | 多轮裁剪有提升但口径不同、贵、仍低；只作多源之一 |

**（2）模型与融合。** GLM-4V-Flash bbox .0000、r865 风险 38.7%/80%、video .605 FPS；改默认 prompt 后 5/31、25/40，仍不能主判。Qwen2.5-VL:3B .0117、风险 FP 97.5%。Qwen3-VL:8B 12 张 .3032→56/56 GT v2 .0782、dense4 .0042、32m04s → 不建议投入。Qwen3.8-Omni .3049、18.8–20.5s/图；DeepSeek latest .1628（归一化 .2360）、vision-exp .2822；Kimi .4044 最强但 88.75s/req、p95 239s、56 张 43.5min、隐藏 reasoning 约 22.5 万 tokens；Gemini-3.5-Flash-Lite 12 张 .2001 容错/严格 .0279。**多源 WBF/权重搜索是 in-sample 上界**；oracle 66.08% 证伪“再融合一轮”——1/3 GT 没有任何源框到；多投票/重排/换权重无解；需更准的源/人工框/改目标。

**（3）数据与评测死路。** 旧 GT 439 当基准；+3px 当改进；pilot15 当能力；经验包“+4~7pp”；旧训练集/旧弱标签还能用（清 119.8GB：旧弱集约 0.7GB + 旧池实际约 119.1GB；旧 chemeq25 弱标在 pilot 仅 .03–.16）；应用内 benchmark 文档数字沿用；fresh60/60b 一致性当独立验证。**没有独立 test 是当时 bbox 与 risk 的共同卡点。**

**（4）自进化、第二意见、主动取证、OCR。** 早期“无门”把 macro F1 .500 拉到 .397 仍生效；auto_evolve 曾跳过漏报；闸门同配置两次 dev F1 .581 vs .613、test .361 vs .473、默认 margin=0；被拒草案不记失败样本 id；`approved_by=unspecified` 曾绕过。A4 独立视觉第二意见：normal30 仍 22/30 出候选（reagent 22/ppe 4/spill 2），clean v2 4/4→2/4，按预注册 stop；guard 回放 22→22；高置信语义 FP。A2 facts-only：2/2 执行、changed=False、tokens 1,596、无真实 finding 改变。A1-D crop→OCR：44 crop 仅 1/44 可读且 VLM 原已标，0 新事实、43/44 无字、55s。反馈调优真实输入 0（人审记录 0），30 条标签行全来自 `auto_dev_loop`；accuracy estimator 真实 n=0；mock 0.42 过 0.35 曾标 confirmed。

**（5）风险策略。** r785 回溯 71 张：漏报 v2 12/31=38.7% → v3.1 4/31=12.9% → union 3/31=9.68% → gated zoom 2/31=6.45%；但 Wilson 上限 20.72%、n=31 一张 3.2pp、union→gated 仅 1 个 discordant（McNemar p=1.0）、FP 13/40=32.5%；auto 只 10 张。**不能写“风险达标”。** risk71 真模型 A 16.13%/62.5%、B 22.58%/67.5%，不择优。

**（6）视频/流性能。** 上传视频 8 并发 24 帧 1.042 FPS；12 并发 60 帧 1.674；GLM 0.605；w24 90 帧 in-stream 1.000、p95 14.86s、max 27.10s、含尾 .817；w32 1.041/.875；w16 60 帧 .980/.873；在飞只 6–9、w24/w32 有 15–23 个空 worker → 多开不加吞吐。压图 1024→768→512：prompt token 仅 −6.7%/−9.5%，延迟无一致下降（512 最慢）、判定分布变；黑帧+近重复门控 VLM 90→36（−60%）、off-peak 成本 −49%，但变化帧 answered 均值 10.50s、p95 15.09s，比不开慢；r834 7 次 trigger 全在 neardup_coalesce，r835 三摄 180 帧 14 次里 13 次缓存；`evidence_reused` 修复后 14→1；“workers ÷ 平均延迟”比实测高 1.1–4.5×；Kimi 1FPS 约需 89 并发。**平均够用、尾部不行；买的是调用量/成本，不是低延迟。**

**（7）OCR 与试剂。** A1-D 13 tests 全过≠有收益；真实 OCR A3 整图 10 张试剂关键词 0/10；别名子串；VLM 自报 + 含“瓶”+库存 = confirmed；OCR 0.11 仍确认；护目镜任意框豁免；库存/词表封闭；blind_v1 是最大漏报池（reagent 7 TP/0 FP/7 FN）。

**（8）架构重构与多轮 UI 没换来 Go。** ChemEq25 域内 test mAP50 .9859 但真实 EHS 容器 R≈2.49%、热源 0/10；YOLO-World 后验 R 26.67%，s→m→l 26.67→29.46→35.27，热源 ≤2/10；COCO proxy s@640 R49.17% P99.16%、@960 57.08%；V2 多模型框池 R63.75% 但 only 1.11 FPS；COCO-s 切块最高 R78.75% 但 P68.48%、全链 2.66–2.78 FPS、掉 71–72%；蒸馏学生 F1 .698 < 基线 .711；热源专项全停。UI：r892 45/45 真浏览器通过但走 mock；真 GLM 评测 n=8 AP0；多模型档案 r892 尚未接在线 analyze 调度；UX 复审 61 张：P0=0、P1=6、P2=8；61 张有多组同哈希重复帧；旧测试 6 条断言被同步改写。

**（9）不是所有失败都白费。** 修 GT 得到 GT v2 852 框与 dense4 .0596→.2712 的诊断；高分辨率紧框成为 GT v2 重标基座；oracle 66.08% 逼团队停“再融合”；grid 留了“0–1000 归一化”措辞杠杆；SAM/crop 负结果关掉 +3px 假收益；经验阶梯把“经验包有效”改为证据不足；自进化噪声证据促成漏报/绝对目标约束；风险 CI 阻止一次假达标外宣；门控发现缓存帧当独立证据的 bug（14→1）；430 条审计变成可检索缺陷名录。**负结果不是附录遮羞布，而是适用边界的主要证据。**

---

## 7 Swarm / teamwork 发现

> 来源：草稿 D、PROCESS §5、`team_claim_audit.md`、`swarm_round651_summary.md`、`swarm_gui_review.md`、`LEAD_SESSION_r902_LOG.md`、`CODE_AUDIT_r896_MASTER.md`，以及本机 profile 的 `team-chat.json` 只读统计（**profile 级当前 500 条滑动窗口，不等于项目全部历史**）。

### 7.0 从 xQc 直播得到启发的 swarm：从灵感到工程化

据用户本次补充，项目 swarm 的直接灵感来自 xQc 直播；当时聊天可核验的原话是 2026-12-18 01:43:22「你可以发出大量子代理来一起做事，DS和KIMI都可以，就像xqc那样swarm it！」（对外稿可省去粗口）。借入的是“大量子代理并行协作”的思路，不是引入某个框架。随后用户与团队才把 `team_chat`、接活/完成、文件 owner、proof/handoff、lead 去重和全量复验逐步工程化——这些是项目自己的制度，不能全部归给 xQc。

12-19 20:31 用户又问「XQC-swarm这个仓库如何？」；评估记录只支持它是约 3.8KB 的提示词技能包，不是框架、无 license——只作原则/术语参考，没有作为代码依赖。这条“仓库参考”与 12-18 的直播启发相隔一天，三层要分开：① 直播/用户启发（大量子代理并行）；② 本项目自己的制度化（team_chat、接活/完成、独占写范围、去重、父验收、全量回归）；③ XQC-SWARM 仓库的次日参考（原则，不是框架依赖）。

效率上，从 12-18 多线并行到 12-21 约 **65 分钟**完成 28 路审计回报（22:00–23:05；中间经历补漏与崩溃恢复），同时推进 qwen/risk71/UX/防抖/cacheguard 多条副线，支持“开发效率与产出吞吐大幅提升”的定性观察。没有同任务单 Agent A/B，不能给效率倍数或严格净因果收益；swarm 也带来重复发现、广播噪声和大量 cacheRead（见 7.4 节与第 8 章）。

### 7.1 从零星 teamwork 到硬制度

| 时段 | 触发 | 组织方式 | 结果与制度 |
|---|---|---|---|
| 12-08、12-11 | 早期“用 teamwork 优化” | 少量子 agent | 还不是硬制度；没有 `[接活]` 硬门 |
| 12-18 01:43 起 | **「就像 xqc 那样 swarm it！」**（用户原话）；“群聊，两个 Kimi 两个 DS 两个你”“任何进展都要在群聊说出来”“接活要说别重复”“做完发可接活清单” | `team_chat` + `[接活]` + `[完成]` + 可接活清单 + 广播 + 子代理上下文重注入成为制度 | 用户亲手定的规则；同日 GUI 审查（4 条，无功能阻塞）、移动端 390×844 无横向溢出、blind_v2 147 条 ID/SHA 一致但 freeze_eligible 全 false——都是诊断 |
| 12-19 round651 | “无人值守”总攻，“super mega swarm”8/8 | 10 多条并行任务（roles、second opinion、trigger shadow、canary、storage pilot、架构备选、提示词提案、失败数据计划…） | 首次统一回归 **1356 passed**；13:52 `team_claim_audit` 从 round652 起审计协议；新增模块默认 off、未接 pipeline |
| 12-21 21:13–21:57 | 第 3 次 OOM 后新会话从 `HANDOFF_r901` 接手 | UX 61 张复扫、qwen 续跑、debounce 修复、docs 清理；加派 risk71 真跑、offline cacheguard | 每条线报告 + pytest；lead 复跑 6 passed / 6 passed；21:57 用户改向 |
| 12-21 22:00–23:25 | 逐行查 bug/反人性/缺功能 | 第一波 22 路 → 补漏 6 路 = **28 路**；只读，各写自己的 `code_audit_r896_<key>.md/.json`；22:48 崩一次后补完第三波 | 覆盖约 **73,800 行**；430 条；P0 5 / P1 91（4 重复→87）/ P2 334 |
| 23:30–00:39 | “继续修把”“都修完提交 1221night” | 第二轮按 owner 独占重派剩余 39 个 P1；修完归口 lead 全量 | **3736 passed**；`2edce92`（00:39:18，105 files，+11538/−543）；91/91、UX 6/6；P2 多数未修 |
| 00:20–00:46 | “事无巨细包括弯路” | 4 条专题 + A–N 多路草稿 + 图 + 本终稿；各自文件、不 commit；冲突显式留痕 | 这份复盘本身就是 swarm 的最后一次演练 |

**为什么会被逼出来**：① 任务面宽（server 5,946 行、ui 6,098 行、src 近百模块、堆叠的坑），单上下文读+写+修会再 OOM；② 用户明确把“并行、拆小、别重复、发清单”定成规则；③ 21:08 的 OOM 证明“继续把历史全文塞进一个会话”是负资产，**HANDOFF + 新会话**才可持续。chatlog 显示这些规则是用户当天逐条定下的，不是事后追认。

### 7.2 协议与派活：一份能独立开工的 prompt + 四条硬门

**硬门**：① 先 `team_chat read`，然后**自己发 `[接活] 任务名`**（只回 lead 私聊不算）；② 独占写范围，同一可写文件禁止多 Agent 并发写；③ 结束必须发 `[完成]` **且**附可接活清单，缺任一按未交付；④ 回执 `member` 必须真实子 agent 名，不许署名 user/lead。lead 负责验收、复验、汇总；子 agent 不 commit。

**派活 prompt 固定包含**：目标与背景（给已有结论相对路径）；输入与快照（文件、行段、哈希或 commit，不写“同上”）；写范围（只许写哪个报告或哪几个源码文件；只读还是可写）；产出（文件名、必需字段、证据：文件:行、最小复现、pytest 原文）；禁止项（不 commit、不打印 key、不改别人文件与旧数据、不删历史材料、不越范围）；验收（报告 + 测试 + 可接活清单才算完成；局部绿只是局部证据）。**粒度**：`server.py` 按 1–1500 / 1501–3000 / 3001–4500 / 4501–5946 分 4 段；`ui/index.html` 按 1–1525 / 1526–3050 / 3051–4575 / 4576–6098 分 4 段；src 按模块 14 路；第三波 6 路补其余 44 个模块（约 16,602 行）；修复轮再按 owner 独占重派。

**并发、续派、inactive**：子 agent 并发上限 16；28 路实际按 **22 + 6** 两波发。**inactive ≠ 失败**：历史子 agent 没在跑不占名额，成员保留可追溯，可 `send_message` 用同一名字续派（`audit-ui-1` 先做 UX P1，第二轮又接 UI1-01/02、UX-05 UI 侧、`fix-ui-final`）；名字冲突才加后缀，不删旧成员。崩溃后的最小交接：新会话只读 `HANDOFF_r901.md` + 关键报告，不引旧全文；旧会话与中间产物只增不删（用户明确“这个会话的数据先留着、不要删”）。**越界先问**：想改别人 helper 先在接活消息里向 lead 确认，拿到授权才动（`FIX_MODEL` 把 model_profiles 留给 audit-profiles 的 PF-01）。

### 7.3 做成了什么（可查）

- **并行只读审计**：28/28 路回报；覆盖 src/server/ui 约 **73,800 行**快照（src 47+44 模块、server 4 段、ui 4 段）；**tests 未逐行审**，只做相关回归。
- **发现与去重**：430 = P0 5 + P1 91（4 组重复：`PT-01=S2-01`、`A-05=POLICY-01`、`A-06=POLICY-02`、`PIPE-03=LLM-01` → 87 独立）+ P2 334；UX 复审另 14（P1 6 / P2 8）。类型：BUG 287、DESIGN 75、MISSING 37、SECURITY 31。
- **关闭**：P0 5/5；P1 91/91 原始 ID（87/87 独立）；UX P1 6/6；P2 多数未逐条修。
- **每批可回溯**：`code_audit_r896_*.md/.json`、`FIX_*_r896.md`、`fix_*_pytest.txt`、`full_pytest_r896*.txt`；总表逐条列 ID、位置、负责批次、状态。
- **同一晚的并行副线**：UX 61 张截图 → 14 条；qwen 42/56→56/56（.0782，旧 42 条未动）；risk71 真模型（16.13%、62.5%，复跑 22.58%、67.5%）；debounce 3 处修 + 6 新测；cacheguard 90 帧重放 alert 7→0、去重 6→0；docs D01–D09 9/9 改完。
- **父验收实例**：lead 复跑 debounce 6 passed、cacheguard 6 passed；全量 pytest 由 lead 跑；leaf 的“全量观察”只当参考，先归因再重跑。
- **第一轮里程碑**：23:23 全量 3585 passed（135.23s）；`d8d31e7`（828 files）→ `3a7df0d` 在 `1218noon`。
- **第二轮里程碑**：全量 3736 passed（125.78s）；`2edce92`（`1221night`，105 files，+11538/−543）。
- **协议本身被审计**：`team_claim_audit` 取 89 条：合规 26 / 不合规 12；缺接活 0、缺完成 12、缺可接活清单 12；另有 2 条 member 署名 user 的未归属消息。

### 7.4 翻过的车（现象 → 根因 → 现在怎么防）

| # | 弯路 | 发生了什么 | 教训/防法 |
|---:|---|---|---|
| 1 | 只接活不完成、不回清单 | 89 条审计中 12 条不合规、12 缺完成、12 缺清单；`claimed_not_completed` 有多个，后来出现 `*-finish/-retry` 名字 | “完成”写成“报告+测试+清单”；lead 读文件、跑测试，缺一按未交付 |
| 2 | 回执署名假成 user | 2 条未归属消息 | member 必须真实子 agent 名；lead 校验并记入审计 |
| 3 | 重复发现 | 4 组 P1 重复；28 路互不共享上下文 | lead 先按 ID 去重再派修；不把重复当“多路印证” |
| 4 | 广播噪音吃上下文 | 00:42 复读 500 条窗口：238 接活 / 223 完成 / 39 其他（约 92% 是播报），249 个不同 member 名（随窗口滚动变；00:07 时是 240/221/39） | 重要结论落文件；批量读、按需读；报告路径与 ID 优先于刷屏 |
| 5 | 子报告没合入主线 | r893 共享锁补丁只在副本验证，主线没 apply，r895 又从零修 | 父 agent 必须在主线 grep + 重跑；只读审计与修复分波、分 owner |
| 6 | 上下文崩溃 | 旧会话 294MB/98,318 行/1,709 轮 → 21:08 renderer OOM；22:48 又崩；UX 报告没写完（61 张已拍）、qwen 只到 42/56 | HANDOFF 先落盘；中间产物随时写盘；新会话不引旧全文 |
| 7 | 文件冲突 | 多 agent 同改 server.py/ui | 独占改动面（r892 起）+ 明确“本轮不动 ui / 别人在改 server”；write scope 进 prompt |
| 8 | 把局部绿当全量绿 | 43/115/231/821 等相关回归；只有 lead 23:23 跑全量；中间 3704/4、3690/7 | 关门权归 lead；里程碑全量；失败先归因再重跑；固定 `pytest tests`、不设 PYTHONIOENCODING |
| 9 | 父验证缺位 | 子 agent 自己报“全量观察”，当时别人还在改 | 子 agent 观察不是最终；lead 重跑 + 归因 + 补证据 |
| 10 | 范围越界 | usermodel-fix 想改 `model_gateway.add_user_model` 不在写范围，先问授权；risk71 要写主仓 benchmark，改隔离副本 | 越界先问；新证据写临时/隔离副本；“顺手改”是禁项 |
| 11 | 旧结果被悄悄改写 | r892 改 6 条旧测试断言；W3-SH 改 2 条 sensor_fusion 预期；旧文档 9 项拖到 r895；verify 曾默认 recover 再验 | 改旧断言报告列改前/改后语义；旧数据不覆盖；换尺重算标 in-sample；verify 默认只读 |
| 12 | 只读审计被误当修复 / 测试假绿 | 审计只写报告未改源码；有 GUI 测试只做 HTML 子串（删 reset 仍绿）；fixture 错造成假红 | 只读与修复分两波；行为断言、先红；红也分辨产品 bug 还是夹具 |
| 13 | 子 agent 无父上下文 | 28 路能独立开工，是因为 prompt 自包含 | prompt 就是交接文档；每轮带目标/文件/范围/边界/验收/已有结论链接 |
| 14 | 活数字写进文档 | qwen 42→47→53→56 过程值同步到文档 | 不对外写过程值或明确标“过程值” |

### 7.5 最少够用的纪律

**完整 prompt（目标/文件/写范围/禁止项）→ 独占 owner → 先接活 → 新测试先红 → 报告 + pytest 原文 → [完成] + 可接活 → lead 去重 + 主线验证 + 全量。** 这七步缺最后一步，前面做得再多也不算交付。**swarm 的瓶颈不在“开多少 agent”，而在协议、写范围、去重、主线验证、全量回归、父验收。** 并行规模不是成果，经过整合验证的差异才是成果。

---

## 8 模型与 Token 账本

![开发进步与账本](RETRO_PROGRESS_r896.png)

> 图注：四面板为“每日 token / Top3 模型占比 / 审计发现与修复 / 测试里程碑”。**token 为 2026-12-22 00:14:22–25 的本机 DSH 日志快照，不是账单；通过测试不等于验收；P2 334 未逐项清。** 源数据 `RETRO_PROGRESS_data_r896.json`。图 A 的 12-21 写 17,679 条是当日 assistant 消息总数，其中**有 usage 17,678 条**、无 usage 1 条；token 总数 3,563,897,265、204 个活跃会话。

> **图 B 的「其他 19 组合」已经全部拆开**（你点名要的）：第 4–22 名每个 provider/model 的 inputTokens / cacheReadTokens / outputTokens / totalTokens / 占比逐项列出：

![全部 22 个 provider / model 的 token 明细](RETRO_MODEL_TOKENS_ALL22_r896.png)

> 图注：22 个组合按 totalTokens 降序；「有usage消息」合计 59,736 条（全量 assistant 59,748，差 12 条 interrupted 无 usage）。total = input + cacheRead + output；Top3 合计 91.49%，其余 19 组合合计 1,279,980,537（8.51%）已在表中逐项拆开。快照 2026-12-22 00:14:22–25；不是账单、不含 API 评测/CLI 直调；完整数字表也在 §8.2。

> 本章以 `RETRO_TOKENS_r896.md` 为唯一主表。快照：2026-12-22 00:14:22–00:14:25（Asia/Shanghai），最大消息时间 00:14:20。扫描 987 个会话文件 → 关键词 + 会话树筛出 **881 个与 lab-safety 相关的 DSH 会话**（**12 个主会话 + 869 个子智能体**）；去重后 **59,748 条 assistant 消息**，其中 **59,736 条带 usage**。**以下所有数字仅属于这一次快照**，日志仍在追写，不能与别时点相加。

### 8.1 核心汇总

> ⚠ 本章是 2026-12-22 00:14 首次快照；20:57 最新快照（R11–R17 + GUI 实测之后）见 §15.8。

| 指标 | 值 |
|---|---:|
| 扫描的全部会话文件 | 987（10 个有文件的工作区目录；根另有 1 空目录） |
| 匹配（相关）会话数 | **881**（主 12 + 子 869） |
| 有 assistant 消息的相关会话 | 822 |
| 去重后仍贡献 usage 的会话 | 821 |
| 没有任何 assistant 消息的相关会话 | 59（均子智能体） |
| 去重后 assistant 消息（总） | **59,748** |
| 其中有 usage / 无 usage（interrupted） | **59,736** / 12 |
| **inputTokens** | **322,424,091** |
| **cacheReadTokens** | **14,666,997,382** |
| **outputTokens** | **48,143,269** |
| **totalTokens** | **15,037,564,742** |
| cacheRead 占 total | **97.54%** |
| input 占 / output 占 | 2.14% / 0.32% |
| provider 数 / provider-model 组合数 | **8 / 22** |
| 会话创建时间范围 | 2026-10-24 19:22:24 → 2026-12-22 00:09:13 |
| 消息时间范围 | 2026-10-24 19:22:32 → 2026-12-22 00:14:20 |

去重前 881 个相关会话有 59,908 条 assistant 消息；按 message id 去掉 **160 条 `isSeeded` 副本**后为 59,748。12 条无 usage 的消息四值按 0 计入。59,736 条有 usage 的记录全部满足 `totalTokens = inputTokens + cacheReadTokens + outputTokens`（0 条不一致）。

**主口径与“扣起点前”两套数不能混用。** 上表是“整会话相关”口径，包含 10-24 19:22–10-25 01:03 项目起点前的 **81 条**（均为 deepseek-account / deepseek-flash；input 1,073,030 + cacheRead 27,916,800 + output 76,208 = total **29,066,038**，是 DSH 工作区/配置类对话，不是 lab-safety 开发）。若严格按项目起点（10-25 20:09:39）截断，另一套同快照数为：

| 指标 | 整会话相关（主口径） | 截去起点前 81 条 |
|---|---:|---:|
| assistant 消息 | 59,748 | 59,667 |
| 有 usage | 59,736 | 59,655 |
| inputTokens | 322,424,091 | 321,351,061 |
| cacheReadTokens | 14,666,997,382 | 14,639,080,582 |
| outputTokens | 48,143,269 | 48,067,061 |
| **totalTokens** | **15,037,564,742** | **15,008,498,704** |

两套只差这 81 条；引用任一数都要说明口径，**不能相加或互校**。下文各表均为主口径（整会话相关）。

### 8.2 按 provider / model 全表（22 个组合）

条数 = 去重后有 usage 的 assistant 消息条数；四个 token 值取自 `data.usage`；按 totalTokens 降序。12 条无 usage 消息不在下表条数中（commandcode `deepseek/deepseek-v4.1-flash` 8 条、deepseek-account `deepseek-flash` 2 条、stepfun `step-5` 2 条）。

| provider | model | 条数 | inputTokens | cacheReadTokens | outputTokens | totalTokens |
|---|---|---:|---:|---:|---:|---:|
| stepfun | `step-5` | 13,086 | 141,101,247 | 4,909,604,032 | 5,341,858 | 5,056,047,137 |
| commandcode | `deepseek/deepseek-v4.1-flash` | 23,048 | 114,756,161 | 4,545,516,416 | 25,249,155 | 4,685,521,732 |
| deepseek-account | `deepseek-flash` | 17,213 | 32,858,682 | 3,970,837,376 | 12,319,278 | 4,016,015,336 |
| kimicode | `k3.1-pro` | 2,969 | 12,787,056 | 437,988,553 | 1,984,035 | 452,759,644 |
| tongji | `DeepSeek-V4.1-Flash` | 937 | 4,225,557 | 340,806,144 | 486,261 | 345,517,962 |
| commandcode | `deepseek/deepseek-v4.1-flash-fast` | 744 | 2,512,121 | 312,366,464 | 507,472 | 315,386,057 |
| commandcode | `Qwen/Qwen3.8-Flash` | 537 | 2,974,408 | 55,061,760 | 705,899 | 58,742,067 |
| deepseek-account | `deepseek-v4-pro` | 179 | 1,322,684 | 33,672,192 | 186,171 | 35,181,047 |
| zhipu | `glm-5.4` | 298 | 3,250,836 | 14,608,704 | 677,557 | 18,537,097 |
| tongji | `GLM-5.3` | 141 | 639,516 | 11,641,600 | 98,784 | 12,379,900 |
| tongji | `Kimi-K3.1-Pro` | 215 | 2,526,184 | 9,160,704 | 101,682 | 11,788,570 |
| minimax | `MiniMax-M4` | 190 | 1,456,292 | 9,247,164 | 329,450 | 11,032,906 |
| kimicode | `k3.1-pro-highspeed` | 13 | 498,663 | 5,918,523 | 5,045 | 6,422,231 |
| commandcode | `minimax/minimax-m3.1-flash` | 65 | 319,284 | 5,488,192 | 71,555 | 5,879,031 |
| tongji | `GLM-5.3-Flash` | 32 | 320,705 | 2,370,615 | 37,652 | 2,728,972 |
| zhipu | `glm-4.5-flash` | 27 | 185,268 | 1,046,675 | 3,597 | 1,235,540 |
| commandcode | `Qwen/Qwen3.7-Flash` | 16 | 144,342 | 1,055,221 | 7,258 | 1,206,821 |
| tongji | `MiMo-V2.6-Pro` | 13 | 188,838 | 357,104 | 24,756 | 570,698 |
| gemini | `gemini-3.5-flash-lite` | 7 | 188,821 | 163,287 | 219 | 352,327 |
| zhipu | `glm-5.3-flash` | 3 | 44,505 | 86,528 | 1,032 | 132,065 |
| tongji | `MiMo-V2.6-Flash` | 2 | 89,738 | 0 | 4,534 | 94,272 |
| tongji | `MiniMax-M3.1-Flash` | 1 | 33,183 | 128 | 19 | 33,330 |
| **合计** |  | **59,736** | **322,424,091** | **14,666,997,382** | **48,143,269** | **15,037,564,742** |

### 8.3 按 provider 汇总（8 个）

条数含无 usage 消息；token 只来自有 usage 的记录。

| provider | 消息条数 | 有 usage 条数 | inputTokens | cacheReadTokens | outputTokens | totalTokens | 占总 token |
|---|---:|---:|---:|---:|---:|---:|---:|
| commandcode | 24,418 | 24,410 | 120,706,316 | 4,919,488,053 | 26,541,339 | 5,066,735,708 | 33.69% |
| stepfun | 13,088 | 13,086 | 141,101,247 | 4,909,604,032 | 5,341,858 | 5,056,047,137 | 33.62% |
| deepseek-account | 17,394 | 17,392 | 34,181,366 | 4,004,509,568 | 12,505,449 | 4,051,196,383 | 26.94% |
| kimicode | 2,982 | 2,982 | 13,285,719 | 443,907,076 | 1,989,080 | 459,181,875 | 3.05% |
| tongji | 1,341 | 1,341 | 8,023,721 | 364,336,295 | 753,688 | 373,113,704 | 2.48% |
| zhipu | 328 | 328 | 3,480,609 | 15,741,907 | 682,186 | 19,904,702 | 0.13% |
| minimax | 190 | 190 | 1,456,292 | 9,247,164 | 329,450 | 11,032,906 | 0.07% |
| gemini | 7 | 7 | 188,821 | 163,287 | 219 | 352,327 | 0.00% |

**Top 3 provider-model 占 91.49%**：stepfun `step-5` **33.62%**、commandcode `deepseek/deepseek-v4.1-flash` **31.16%**、deepseek-account `deepseek-flash` **26.71%**；其余 19 个组合合计 8.51%。**用量高度集中**：总量由少数组合/会话主导，任何汇总必须同时报集中度。

### 8.4 按天（Asia/Shanghai，按 assistant/message 的 time）

| 日期 | 有 usage 条数 | inputTokens | cacheReadTokens | outputTokens | totalTokens | 活跃会话 |
|---|---:|---:|---:|---:|---:|---:|
| 2026-10-24 | 56 | 615,809 | 17,830,272 | 42,856 | 18,488,937 | 1 |
| 2026-10-25 | 219 | 969,015 | 36,340,864 | 298,065 | 37,607,944 | 4 |
| 2026-11-11 | 79 | 347,513 | 27,199,744 | 95,154 | 27,642,411 | 1 |
| 2026-11-29 | 1,767 | 2,862,690 | 284,026,112 | 1,104,047 | 287,992,849 | 9 |
| 2026-12-03 | 63 | 112,340 | 11,999,616 | 22,328 | 12,134,284 | 1 |
| 2026-12-04 | 553 | 456,300 | 104,295,168 | 231,909 | 104,983,377 | 1 |
| 2026-12-06 | 115 | 3,089,760 | 40,744,832 | 84,818 | 43,919,410 | 1 |
| 2026-12-07 | 1,415 | 4,719,453 | 353,500,262 | 943,089 | 359,162,804 | 10 |
| 2026-12-08 | 68 | 133,229 | 6,614,016 | 50,923 | 6,798,168 | 3 |
| 2026-12-10 | 680 | 17,647,386 | 376,151,936 | 254,412 | 394,053,734 | 3 |
| 2026-12-11 | 6,924 | 42,869,125 | 2,159,682,048 | 3,124,796 | 2,205,675,969 | 50 |
| 2026-12-12 | 377 | 3,721,028 | 129,120,256 | 186,264 | 133,027,548 | 4 |
| 2026-12-13 | 149 | 7,628,248 | 79,940,864 | 35,091 | 87,604,203 | 2 |
| 2026-12-14 | 1,729 | 10,896,292 | 496,904,961 | 953,942 | 508,755,195 | 12 |
| 2026-12-15 | 5,109 | 24,819,806 | 1,242,613,760 | 2,446,130 | 1,269,879,696 | 24 |
| 2026-12-16 | 2,067 | 24,014,756 | 725,302,607 | 1,199,273 | 750,516,636 | 166 |
| 2026-12-17 | 466 | 6,149,543 | 164,283,904 | 165,426 | 170,598,873 | 7 |
| 2026-12-18 | 5,702 | 33,984,675 | 1,907,953,101 | 3,792,414 | 1,945,730,190 | 93 |
| 2026-12-19 | 5,697 | 31,788,970 | 1,516,489,801 | 8,835,529 | 1,557,114,300 | 106 |
| 2026-12-20 | 8,324 | 23,157,292 | 1,393,301,516 | 8,234,316 | 1,424,693,124 | 172 |
| 2026-12-21 | 17,678 | 78,380,230 | 3,469,741,358 | 15,775,677 | 3,563,897,265 | 204 |
| 2026-12-22 | 499 | 4,060,631 | 122,960,384 | 266,810 | 127,287,825 | 38 |
| **合计** | **59,736** | **322,424,091** | **14,666,997,382** | **48,143,269** | **15,037,564,742** | — |

- 活跃会话数 = 当日有消息的去重后会话数（跨天可能重复，**不能相加**）。
- 按 totalTokens 前 5 天：**12-21 3,563,897,265（17,678 条有 usage / 当日共 17,679 条）**、12-11 2,205,675,969（6,924）、12-18 1,945,730,190（5,702）、12-19 1,557,114,300（5,697）、12-20 1,424,693,124（8,324）。
- 12-22 只是 00:14 前的半天不到；10-24 有 18,488,937（含起点前 81 条与杂聊）；**不要把 10-24 的柱当纯项目用量**。共有 **22 个有 token 记录的日期**，其中只有 19 个有 lab-safety 主线人类指令（见第 1 章）。

### 8.5 主会话 vs 子智能体

| 来源 | 有唯一消息的会话数 | assistant 条数 | inputTokens | cacheReadTokens | outputTokens | totalTokens | 占总 token |
|---|---:|---:|---:|---:|---:|---:|---:|
| 主会话 | **12** | 18,034 | 173,139,215 | 8,014,951,187 | 9,808,808 | 8,197,899,210 | **54.52%** |
| 子智能体会话 | **809** | 41,714 | 149,284,876 | 6,652,046,195 | 38,334,461 | 6,839,665,532 | **45.48%** |
| **合计** | **821** | **59,748** | **322,424,091** | **14,666,997,382** | **48,143,269** | **15,037,564,742** | **100%** |

子智能体消息条数占 **69.8%**，但 token 只占 45.48%（单次上下文较小）；主会话 token 占 54.52%。注意这里的“12 个主会话”是 token 口径（含 7 个无人类指令的定时/常驻会话），与第 1 章“5 个有人的主会话”不是一个概念。

### 8.6 集中度：最大单会话与 Top 15

| # | 会话哈希 | 创建日 | 类型 | assistant 条数 | totalTokens | 占总 token |
|---:|---|---|---|---:|---:|---:|
| 1 | `831bf4ce` | 2026-10-24 | 主会话 | 13,117 | 7,168,362,781 | **47.67%** |
| 2 | `0d275c95` | 2026-11-29 | 主会话 | 2,720 | 506,096,590 | 3.37% |
| 3 | `7185e8cc` | 2026-12-18 | 子智能体 | 505 | 195,543,131 | 1.30% |
| 4 | `12f6435a` | 2026-12-18 | 子智能体 | 431 | 187,083,602 | 1.24% |
| 5 | `df5eb9e6` | 2026-12-21 | 主会话 | 409 | 111,480,113 | 0.74% |
| 6 | `5beaf548` | 2026-12-11 | 子智能体 | 300 | 99,889,655 | 0.66% |
| 7 | `f6780d4a` | 2026-12-21 | 子智能体 | 239 | 82,038,090 | 0.55% |
| 8 | `79dacd29` | 2026-12-21 | 主会话 | 226 | 81,350,542 | 0.54% |

- **Top 1**：`831bf4ce` 单个会话 **7,168,362,781 tokens = 47.67%**（13,117 条，input 145,697,674 + cacheRead 7,016,137,363 + output 6,527,744）。它是 **10-24 创建的老主会话，跨了多个阶段（含前期作业/探索/杂聊），不能当纯 r896 项目成本**。
- **Top 15 合计 8,913,170,970 tokens = 59.27%**（消息条数占 33.07%）。会话号只是 sha1 前 8 位，不是原始 session id；会话数不是人数。
- **“15.04B 不是账单”**：只含本机 DSH 会话 assistant usage；**不含项目内 API 评测**（bbox、risk71、qwen、VLM 横评）、**CLI 直调模型**、生图/配音等非聊天模型调用；不同 provider 的价格/积分规则不同，不能拿 token 占比当花费占比。**它是“开发过程中的上下文使用量”，不是“新读了多少资料/写了多少内容”**：cacheRead 97.54% 是重复读取已有上下文（长会话、长报告、长提示反复进窗口）。
- **不能当“纯项目成本”**：最大会话 47.67%、Top3 模型 91.49%、Top15 会话 59.27%——头部主导，均值会误导；不同时点不可相加。相关会话是关键词初筛 + `parentSession` 树补入 + 人工剔除 20 个误命中得来，可能漏掉完全没提关键词又不在相关树下的会话；只读能解压的日志，不覆盖已删/归档/别格式；聊天窗口是 profile 级当前 500 条滑动窗口，不是全项目历史。

### 8.7 开发模型 vs 被评测模型：别把账算混

- 日志中 **22 个 provider-model** 是“开发会话里出现过的模型”，用途多数待核。能按任务点名的开发助手：CommandCode `deepseek/deepseek-v4.1-flash`（r896 全部派工）与 Kimi Code 通道（独立评审/子 Agent，具体 model id 未逐条记）。
- **同一个模型有双重角色**：`deepseek/deepseek-v4.1-flash` 既在日志里、又是 bbox56/risk71 被评测模型；`k3.1-pro` 既是开发助手又是 bbox 模型；`k3.1-pro-highspeed` 是另一个日志模型，不并入 k3.1-pro。评测/应用试过的 VLM/LLM 至少 12 个（见第 4.4 节与 `RETRO_MODELS_r896.md` §2）——这些模型的 API 评测调用 **不在** 15.04B 里。
- 模型“出现”不等于“被指派干过什么”：日志只有 provider/model + usage，没有每条消息的角色/任务；`stepfun step-5`、`deepseek-account deepseek-flash` 等用途待核。`configs/model_prices` 别名、`model_zoo` 注册名、预设 gpt-4o-mini/claude 等都不是“用过的助手模型”。

---

## 9 QA、测试与提交演进

> 以 QA 草稿 J 为主。**每个绿色数字都绑三件事：命令、分支/commit、截点。**

### 9.1 验证里程碑台阶

| 时点 | 节点 | 结果（当时口径） |
|---|---|---|
| 12-18 | 合并队友核心前护栏 | 直接替换核心规则 → **123 项测试失败**，回退到 `1211noon-opt` 只留新模块走闸门；全量 813 passed / 2 xfailed；GUI 修后 850 passed |
| 12-19 凌晨 | round651 收口 | **1356 passed / 2 skipped / 2 xfailed / 3 warnings**，31.5s；含 `test_model_roles` 295、`test_second_opinion_review` 17；新模块默认 off、未接 pipeline |
| 12-21 19:25 | r892 UI 第二波 | 新测 14 passed；指定回归 683 passed / 2 skipped；Edge headless 真浏览器 45/45 |
| 12-21 21:25–21:48 | r895 防抖 + 离线 cacheguard | 各新增 6 条；40 passed / 62 passed；r834 90 帧重放 alerts **7→0**、去重 **6→0**；lead 各复跑 6 passed |
| 12-21 22:20–23:16 | r896 首轮逐批修复 | 相关回归 43 / 821 / 447 / 587 / 231 / 274 / 154 / 435 / 123 / 115 / 230 / 84 等；各批新回归 6–56 条 |
| 12-21 23:23 | 首轮**全量** | **3585 passed, 2 skipped, 2 xfailed in 135.23s**（exit 0）；`d8d31e7`→`3a7df0d`，`1218noon` |
| 12-22 00:38 | 二轮**全量** | **3736 passed, 2 skipped, 2 xfailed, 5 warnings in 125.78s**（exit 0）；`2edce92`，`1221night` |
| 第二轮中段 | 一次中间全量观察 | **3704 passed / 4 failed**（3 条 CT-01 未修 + 1 条 GBK flake）——归因、修完再跑 |

按 passed 净增：1356 → 3585 约 **+2229**，3585 → 3736 约 **+151**。差值含新增回归与按语义改写的旧用例，不能读成“多写了 2229 个测试”。**passed 增长不等于缺陷清零，更不等于能力达标。**

### 9.2 测试策略的演进：先红后绿、相关回归、里程碑全量、父 agent 主线复验

1. **12-19 的 1356 很绿，但新模块默认 off/未接 pipeline**；12-21 白天有“先做引擎后接线”的痕迹（r892 前主链未真接）。这个阶段以模块单测为主，绿只说明模块成立，离用户可达还差一层。
2. **21:57 改向后**：先写新回归 → 未改代码前跑红 → 最小修 → 同批转绿 → 相关回归。成对数字（红→绿原文在 `fix_*_r896_pytest.txt`）：

| 修复批次 | 先红（未改代码） | 后绿 | 相关回归 |
|---|---|---|---|
| FIX_A_AGENTS（A-01~04） | 13 failed（第 14 条修中补） | 14 passed | 821 passed |
| FIX_RULES | 43 failed, 10 passed | 56 passed | 447 passed |
| FIX_LLM | 12 failed, 4 passed | 16 passed | 231 passed |
| FIX_W3_EVAL | 15 failed | 16 passed | 473 passed |
| FIX_W3_LAB_P0 | 11 failed, 8 passed | 20/20 passed | 334 passed |
| FIX_W3_SHADOW | 10 failed, 1 passed | 13 例全过 | 154 passed |
| FIX_CT01 | 9 failed | 9 passed | 297 passed |
| FIX_FB09_BACKEND / UI_ROUND2 / UI_FINAL / UX_P1 | 7 / 7 / 8 / 8 failed | 7 / 7 / 8 / 8 passed | 315 / 426 / 440 / — |

3. **红要来自产品 bug，不是坏 fixture。** FIX_W3_MISC 第一次先红 15 failed/8 passed，其中一条是 fixture 没给“乙醇”登记别名“酒精”；改 fixture 后干净红 **14 failed/9 passed**，修后 23 条新回归、290 相关全过。报告必须写清红是谁造成的。
4. **旧断言可改，但要说明语义变化。** FIX_MODEL fail-closed 后旧 dispatcher 测试 1 failed/47 passed，原因是旧 helper 没给 base_url，补 loopback 默认值后通过；FIX_EV09 把旧用例 `ppe_missing` 改为受支持的 `reagent_management`；W3-SH 把“只许 1 条 fusion finding”拆成 gas 与独立 visual 两条。都是按新语义重写，不是砍断言。
5. **断言要触达行为。** `swarm_gui_review` 记录过“删掉 reset 调用测试仍绿”的假保护；DEBOUNCE 用“把共享锁临时换回每实例新锁”的反证法确认测试敏感度：8 线程退化为 4/4 轮 streak=1、alerts=0，恢复后 8/8 过。
6. **相关回归 → 里程碑全量。** 每批只跑相关（84–821）是为并行与速度；23:23 与 00:38 两次全量不能省。**tests 未逐行审**，只做相关回归；测试通过是回归结论，不是代码正确的证明。
7. **环境固定。** 整仓 `pytest` 会误收第三方测试（`ul_lga_pkg`，ultralytics 版本缺 `IS_PYTHON_3_13`，collection 阶段 AttributeError）；必须 `.venv\Scripts\python.exe -m pytest tests -q --tb=short`。**不要设 `PYTHONIOENCODING=utf-8`**：会让 `test_video_analyzer_r876::test_cli_mock_end_to_end` 的 GBK 子进程解码失败；两次全量都在不设该变量下跑。截至截点仓库**没有 `.github`/CI**，命令只活在报告和 README 里——这是流程债。
8. **子 agent 报告 ≠ 合入。** 最硬的例子：r893 报告说共享锁“副本 0/12 丢”，主线 `AlertDebouncer` 仍是实例锁，r895 重查才发现。lead 验收固定步骤：主线 grep 证据 → 复跑新回归 → 自己跑全量 → 才写进 commit；lead 复跑 debounce/cacheguard 各 6 passed 是范例。子 agent 的“全量观察 3704/4”只是未修完时的观察。
9. **成本视角**：验证本身不贵（一次全量约 125–135 秒），但 28 路审计 + 逐批修复 + 两轮全量的上下文消耗巨大（881 会话、15.04B tokens 快照，其中 cacheRead 97.54%）；主要花在把审计结论读进去、写成报告、再被父 agent 复核，而不是跑测试。

### 9.3 提交与分支的真相

| commit | 时间（CST） | 内容 | 体量 |
|---|---|---|---|
| `9ad232a` | 12-21 14:20:12 | r865–r869：VLM bench、prompt presets、gateway/fusion、review-loop、clean-room | 245 files，+45669/−195 |
| `d8d31e7` | 12-21 23:25:28 | r896 第一轮：逐行审计 + P0/P1 修复；“tests 3585 passed”写入提交信息 | **828 files，+376917/−208505** |
| `3a7df0d` | 12-21 23:25:53 | 补总表 + 会话日志 | 2 files，+11/−1 |
| `2edce92` | **12-22 00:39:18** | r896 round2：修完剩余 P1；“91/91 IDs, 87/87 unique; tests 3736 passed” | **105 files，+11538/−543** |

**读准分支。** `1221night` 是 **12-21 23:56:27** 才从 `3a7df0d` 创建并从 `1218noon` 切过去的（用户 23:55:53 之后）；所以 `d8d31e7`、`3a7df0d` 在 `1218noon` 上，`1221night` 只比它多 `2edce92` 一个提交。**截至截点未 push**；git status 仍有约 2017 条 dirty（复盘材料/未跟踪文件等，工作区不 clean），但第二轮修复已 commit。提交未带 3GB 模型/数据与凭据；`2edce92` 的 105 文件全是代码、测试、文档与 qa 记录。**写状态要带时间**——00:36 的“未 commit”是当时真实截点，但终态已被 00:39 取代。

**数据不删、旧证据不覆盖。** 用户 21:13 说“这个会话的数据先留着，不要删，之后做总结的时候要用”。所有历史报告/截图/旧会话都保留；OOM 的旧会话 294MB/98,318 行/1,709 轮是归档不是删除。重放/重跑写新副本：r895 另存 `paced_gated_r834_r895.py`，旧 gate 不动；qwen 续跑 42→56 存 `.bak_r895.json`，写新文件不覆盖旧结果；旧 GT/旧分数退役但保留，换 GT v2 后重算并标新尺；HANDOFF/LEAD_SESSION 只追加。**唯一的删除是 12-20 用户授权的旧弱数据清理**（722.9MB 旧弱集 + lab-yolo 178GB→16.8GB；逻辑删 161.35GB、旧池实际释放约 119.1GB，加旧弱集约 0.7GB 后合计约 119.8GB；commit `96385f8`）。r901 之后保持只增不删。

### 9.4 还欠的质量债

| 债 | 现状 | 为什么不能忽略 |
|---|---|---|
| **P2 334 未清** | 只有少量随批顺手修；UX P2 8 条无独立 FIX，UX-07/12 仅部分缓解 | 模板库不进流水线、告警升级/ack 未接、分析/视频无取消超时入口、无清除 API Key 入口、事件无分页、RiskLedger/IncidentService 零生产调用、model_policy 偏好无消费者——都是“用户以为有”的缺口 |
| **2 skipped + 2 xfailed 两次都在** | 3585 与 3736 同样 2+2 | r900 evidence-audit 原自跑 19 passed / 3 xfailed；EA-10 后续已修，EA-08/09 未收口，修复后同口径复跑未见落盘、待补；全量那 2 个 xfailed 是另外的旧项；不是“零欠账” |
| **测试本身没被审计** | tests 未逐行审；只做相关回归 | 有旧断言按新语义改写、有只做子串断言的假保护；缺 test lint/覆盖门槛，也没有 CI |
| **没有独立验收测试集** | 56/52/pilot15 in-sample；GT v2 AI 共识；fresh 无 gold 已用；r785 回溯；线上 n=0 | 绿色只证明不回归，四条硬线仍未按独立口径达标，约 62%、NO-GO |
| **真实 E2E 未测** | 未连真 RTSP 摄像头；webhook 只在 mock 本地服务验过；FB-09 UI 用 Node 桩、未起 Flask 真往返；PIPE-01 只可选 camera_id；视频结果不进记录；MR-01 只 review.secondary shadow；accuracy 真实 n=0；未重启线上服务复验；Edge 45/45 是 headless 自动化的真浏览器检查，不是带真模型用户 E2E | “接通了”仍可能只是测试内接通；接线类修复要补 E2E 才算闭环 |
| **P1 修复的边界** | CT-01 并发 overshoot ≤ workers−1、未知价首请求后才 fail-closed；PF-03 明文保留；UI1-02 只文案+手动命令；UX-05 旧报告/PDF 未回填；MR-01 独立性 false | 不能说“全部修完=全部解决” |

建议：① 把固定测试命令写进 CI/文档；② 建 `tests_acceptance/` 独立目录 + 新未用池 + 预注册 + 人工金标，与回归测试分开报数；③ 按严重度清 P2、逐条解 xfail，对测试本身做“先红是否真红”抽查；④ 为 RTSP、webhook、重启后服务、真模型全流程各补一条可重复真实 E2E；⑤ 最终报告固定写“passed/skipped/xfailed/命令/时间/commit”。

---

## 10 UX 与反人性设计

> 以 UX 草稿 K 为主。**最大进步不是“修好看”，而是按用户状态机修**；最大欠账是修复后没复拍、可访问性与三个“文案缓解而非真正接通”。

### 10.1 用户走一遍：8 个节点的反人性点

| 节点 | 修前最难受的点 | 修后 | 仍硌人 |
|---|---|---|---|
| 首屏 | 1440×900 先看到本地权重黄条→三步开始→NO-GO→演示模式→推荐大模型 5 层，**上传区在首屏外**（UX-02）；360×800 仍看不到 | 三步默认折叠可展开；权重条 `<details>`；引导移到结果后；上传区 1440 可见（按钮底 896.6px）、390/360 可见 | 1440×900 仅 **3.4px** 余量；测量是 `file://` 注入状态，不是真服务全流程 |
| 上传 | 选到不支持/0 字节/≥64MB 只弹错，`state.file` 仍是上一张（UI3-01）；测试连接 260ms 抢跑（UI3-03）；坏 bbox 仍提交旧框（UI3-04） | 三个拒绝分支先 `resetFileSelection()`；先 `await loadSettings()`；非法 bbox 后 `state.bbox=null` | 上传旁仍不说素材会发往哪个云端（UI1-03）；camera_id 收在折叠 details |
| 结果 | `analysis_failed=true` 时蓝条“分析已完成”与红条“分析未完成”同屏（UI4-01）；视频把“有风险帧数”填“需要复核”（UI4-02）；高危默认不勾、PPE 缺失静默移除（UI1-01）；无风险同句说三遍；相容性中风险与图像同级却不计数 | 失败只显示“分析未完成”；视频“需要复核”改 `—`；高危默认勾选、豁免须主动取消并在摘要/报告头/明细回显；用户 MD 下载前注入警告 | 服务端 PDF 与旧报告不回显豁免；无风险套话/登记表同级徽标仍在 |
| 思考/分析过程 | mock 同屏“未降级·尝试 0 次” / “模型调用失败，已回退” / “模型调用 3 次”（UX-05）；最终“需人工复核”旁直接印 guard“auto_decision_allowed 是”（UX-06） | agents 分 `skipped_not_enabled`/`failed_exception`/`invalid_json`；思考块与时间线共用冲突归一，mock 写“模拟调用 N 次（未真实调用）”；guard 标“闸门前原始，仅供排查”并追加“不生效…” | 旧 PDF、服务端旧报告不回填；旧 mock 报告靠前端归一 |
| 记录 | 桌面“打开”回页首，截图与初始首页同哈希（UX-04）；“保留天数”说下轮生效但只有手工脚本消费（UI1-02）；无删除入口 | 打开滚到结果并聚焦标题；保留天数文案改“仅清理脚本参数，需手动运行”，提供复制 dry-run/--apply 命令 | 仍不会自动删；无网页删除；记录固定 50 条、无分页；视频/流不进记录 |
| 评测 | 跑完仍写“评测运行中”，仅小字“已跑 8/8…（完成）”（UX-08）；默认基准仍是旧 GT；基准配置读取失败仍可开跑（UI4-15）；花费汇总失败被吞（UI4-14） | **本轮未修** | 运行中+完成同屏仍能出现；评测入口旧基准/失败可用性风险仍在 |
| 设置 | 旧“模型设置→API Key”和新的“多模型/API Key 管理”并存，首页“用推荐模型”落旧表单；空 Key 报错叫你“去模型设置”而你已在；新档案校验红条离框约 150px；接入指引只讲旧 `llm_config.json` | 推荐按钮走新档案表单；旧单模型收进“高级兼容”`<details>`；多模型卡顶部显示生效模型与来源；调度说明折叠 | 旧表单/旧函数仍在 DOM；自指报错未改；预设不自动填名称；指引仍是旧口径 |
| 事件复核 | 值班总览“需关注告警”拿筛选后最多 200 条计数，可为 0 而全库有告警（UI2-01）；默认“只看待复核”与状态筛选 AND 叠加；点“处理待复核”不清旧筛选（UI1-07） | 另发无筛选 `limit=100000` 请求，独立序号防旧响应写回；失败保留旧值并标“可能过期” | 仍是前端近似，超 10 万条会截断；筛选互斥/入口清筛选、事件分页未修 |

**最贵的三类反人性**：① **结论与证据对不上**（摘要 1 条下面 2 张卡；报告“已完成”进度“未完成”；一个说可自动一个说需人工）；② **操作没有可见结果**（打开记录在页首；被拒文件拿旧图跑；测试连接测旧配置）；③ **该说的不说**（默认豁免不回显；保留天数假承诺；上传前不知道发给谁）。它们伤的是判断、动作与知情，比字号颜色更该先修。

### 10.2 61 张截图复扫怎么做的，14 条怎么落

**背景。** 61 张 PNG 摄于 20:33:14–20:42:31（51 张 1440×900、9 张 390×844、1 张 360×800）。第一次 294MB 长会话 OOM，截图已拍、报告没写完；21:15–21:50 重派补写 `UX_REAUDIT_r894.md` 与 JSON。**不是重新实测。**

**做法。** ① 读图能力逐张打开 61 张（13 批），记实际画面与异常，不凭文件名推断；同哈希重复帧也逐张核对（如 21=22=23、33=34、37=38、28=01_home_first），所以结果卡下半段等没有截图证据的地方不下结论。② 候选问题必须同时满足“截图有现象”+“对照当日 ui/server/agents 同一路径仍会触发”才判“仍存在”；只有截图对不上代码的列“待验证”，不计数。③ 不起服务、不新拍、不跑浏览器或 pytest；全部是“截图 + 当前源码”静态复核。④ 不凑 P0：没有流程走不通/误导安全决定/数据隐私泄露的截图证据，P0=0。⑤ 局限：全是无 Key 的 mock；没做屏幕阅读器、键盘走查、真实触屏；不评价真 Key/付费评测/真 RTSP 的 UX。

**14 条映射。**

| ID | 级 | 一句话 | 现状 |
|---|---|---|---|
| UX-01 | P1 | 390/360 顶栏竖排、药丸被裁、横向滚动 | 已修：≤640 隐藏 page-name、min-width:0、94px 短药丸；390/360 切 12 tab 无横向溢出 |
| UX-02 | P1 | 首屏 5 层提醒占满，看不到上传区 | 已修：三步折叠/权重 details/引导后移；Headless 实测 |
| UX-03 | P1 | 两套模型/Key 入口，推荐按钮只到旧单模型 | 已修：新档案主路径、旧表单折叠、显示生效来源 |
| UX-04 | P1 | 打开记录桌面回页首 | 已修（UI4-17）：滚到结果并聚焦标题 |
| UX-05 | P1 | mock 的“0 次/失败/3 次”矛盾 | 已修：根因 + UI 侧（UI4-18） |
| UX-06 | P1 | 最终判定与原始 guard 并排矛盾 | 已修（UI4-19）：标“闸门前原始”“不生效” |
| UX-07 | P2 | 花费药丸永远 6 位小数 | 部分缓解：移动端短文案；桌面仍 toFixed(6) |
| UX-08 | P2 | 评测完成仍写“运行中” | 未修 |
| UX-09 | P2 | 新档案预设不填名称、校验红条在卡顶 | 未修 |
| UX-10 | P2 | 在模型设置页被叫“去模型设置”，两个 Key 框 | 未修（旧表单折叠只减轻） |
| UX-11 | P2 | 接入指引只讲旧单模型/旧文件 | 未修（预填按钮已改走新档案） |
| UX-12 | P2 | 本地权重黄条每个 tab 都弹 | 部分缓解：默认折叠 details，仍出现在所有页 |
| UX-13 | P2 | “中风险（同柜）”与图像风险同级却不计数 | 未修 |
| UX-14 | P2 | 无风险同一句安全声明重复多遍 | 未修 |

6 个 UX P1 都有 FIX 报告（先红→后绿：8→8、10→10、7→7）。**8 个 UX P2 无独立 FIX；UX-07/12 只是被 P1 修复顺带缓解，根因未除。** 14 条是优先级清单，不是覆盖率；没拍到的地方（结果卡下半段、真实 API 失败页、设置弹窗滚动区）仍是盲区。

### 10.3 评价：方向对、证据链半截

**进步**：优先级来自真实界面证据；修复点在状态机（被拒清旧 state、非法 bbox 置空、轮询失败保留句柄、mock 原因后端分类、豁免 warning+明细）；验收变成先红后绿 + Node/DOM 桩 + 少量 Headless 量 scrollWidth/dropzone；用单主路径收敛设置页。**隐患**：① **验收断层**：61 张全是修前；修后只有 FIX 的 Node/静态断言和 UX-01/02 的 Headless 测量，没有 61 张复拍、没有真 Flask 点击、没有读屏/键盘/触屏复走；② **3.4px 余量**未写成 pytest；③ **视觉顺序≠DOM 顺序**：≤640 用 CSS `order` 后移 duty/ai，读屏/键盘仍先经过它们；④ **保守默认的代价**：高危改默认勾选，安全更稳但不是体验修好（服务端只有 bool，表达不了 unknown/未选择，且不记忆）；⑤ **旧证据不回填**（旧 PDF、旧 MD、旧报告）；⑥ **部分修复被文案化**（UI2-01 前端拉 10 万条近似；UX-05 旧报告靠前端归一）。

**三笔“不是真正接通”的账：**

| 项 | 已做 | 未做/风险 |
|---|---|---|
| UI1-02 保留天数 | 偏好与记录页如实说明；展示 dry-run/--apply 命令可一键复制，不自动执行 | 没有服务端调度、删除 API、网页删除；不运行脚本就什么都不删。从“假承诺”变“诚实的手动操作”，**不是 retention 功能** |
| PIPE-01 camera_id | 运行按钮后加可选会话输入/生成/清除，存 localStorage；空值不发字段（保持每次上传独立 scope） | 默认仍不累计多帧；视频端点不消费；生成是时间+随机不是安全 token；没有真摄像头会话/跨上传链路验收 |
| FB-09 反馈校准 | 独立 opt-in、默认关；只读预览、生成待确认草案，applied=false 不写回；显示“自动回路（非人审）”与“人工复核”来源 | UI 只有 Node/静态桩，没起 Flask 真往返；必须保存偏好后才启用；403/400 只显示裸消息；默认 off、无自动应用 |

**建议下一步顺序**：先做 K-1 复拍与几何回归；同时修 K-2 DOM 顺序/skip link（可访问性不是视觉补丁）；再一起修 UX-08/09/10/11 文案与表单；最后决定是否补 retention 删除 API、服务端 duty count、真 camera 会话——这三项是功能决策，不该继续用前端文案替代。

---

## 11 安全与隐私残余风险

> 以安全草稿 L 为主。**一句话：本轮堵住了最直接的任意 JSON 读、流接口 SSRF、local_only 绕过和账本“验前先改”等口子；但系统仍是单机研究原型，明文凭据、部分路径泄漏、跳转带 Key、Origin 缺口等仍在。修了 P0 不等于取得安全认证。**

### 11.1 威胁模型

**部署假设**：默认监听 `127.0.0.1`，`SAFETY_ALLOWED_HOSTS` 默认只允许 `127.0.0.1,localhost`，以 Host/Origin 白名单代替账号鉴权；无多租户、无账号密码体系。边界按“同一台 Windows 机器上的单用户与本机浏览器”设定，**不是公网服务**，未做等保、个保或安全认证。

| 面 | 现有控制 | 仍须假设 / 已知缺口 |
|---|---|---|
| 上传 | 64MB 上限 + 后缀白名单 + `Path(filename).name` 去目录、sample_id 归一；sensor_events ≤1000 | 大小/后缀不是内容安全；EXIF 剥除不等于不含人脸/工牌；不能证明内容可信 |
| 路径 | S4-01：HTTP 键校验 + 数据层默认拒路径 + `resolve()` 后 `relative_to` 会话根 | 本机 CLI `--report` 仍可按操作者显式路径读任意 JSON；硬链接无法靠路径 containment 防 |
| URL | VID-01 默认拒私网/回环；PF-02 拒远程 http；local_only 严格回环 | DNS 重绑定、302 跨源转发 Key、`/api/settings/test` 裸 urlopen 等 P2 未修；allowlist 主机即允许其所有端口 |
| JSON/文件名 | S4-07 非对象 JSON → 400；同名模板拒绝覆盖；sample_id 单段 | 不是所有路由同校验（S2-12）；模板正文自由文本 |
| prompt/模型输出 | facts guard、证据缺失 fail-closed、status 白名单、规则/人审闸门 | 未做提示词注入专项测试，不声称已防护；需人审不等于语义正确 |
| 存储 Key | PF-03：主文件与 .bak Windows ACL 去继承，仅当前用户/SYSTEM/Administrators；.bak 不含 Key；读时修旧 ACL | **主文件与旧 `llm_config.json` 仍明文（用户接受）**；同用户进程/管理员/备份可读；不可解析旧 .bak 只收 ACL 不清原文 |
| 记录/会话/events | 本地 SQLite；PREFS-02 修 resolved 状态机断点；部分路径隐藏与 _sanitize_note；保留/删除有脚本 | 仍有多处绝对路径回显（S4-04、S3-09、S1-03）、PDF 可嵌任意本机图片（VID-16）、人脸裁剪临时图残留（W3-LAB-18） |
| 审计账本 | verify 默认只读、rollback 预校验、staged replace；哈希链可验断链 | **哈希链无密钥、无外部锚点**：整链重算或删尾仍可过；dispatcher ledger 默认落 QA 目录且未 gitignore，含 text_preview 前 200 字与绝对路径 |
| 模型外发 | local_only 需 kind=local 且严格回环；多图不绕策略；非法 policy 抛错；远程 http 默认拒 | auto/local_first 本就可出网；只证已审视觉/多图路径；跨源 302 会带 Authorization/x-api-key；错误体可能回显 Key（LLM-05/06、MB-03） |
| 并发/回滚 | S3-02/S4-03/S4-02 锁与独立桶；FB-03/ORCH-01/W3-SH-02 校验顺序与回卷；40 并发不丢条 | 主要进程内锁，跨进程写 ledger/库存无互斥；多文件 replace 不是崩溃一致事务；未做断电注入 |
| 证据链完整性 | W3-EXP-01 写前查泄漏；W3-EV-02/03 明确失败/缺标签样本；SH-04/05 只认 confirmed 强证据 | 旧 experience/旧指标未重扫；哈希链只防手改不重算，不是防篡改证明 |

**威胁主体**：同机其他本地账户/进程、用户浏览器中打开的恶意页面、被劫持/恶意的模型端点或代理、恶意 DNS/302、并发请求、操作者误改。**不假设**不可信网络的多用户部署或系统“从不外发”。**所有写接口没有 token**（审计 S2-13），localhost 本身不能被当作授权。

### 11.2 已修 P0/P1：此前风险 → 修后行为 → 边界（节选）

| ID / 级 | 此前风险 | 修后行为（含回归） | 剩余边界 |
|---|---|---|---|
| S4-01 P0 | record_id 当路径，任意本机 .json（含 Key 配置）可读 | HTTP 统一验键（空/>240/斜杠/盘符/NUL/控制字符/../.json → 400）；数据层 allow_path=False 默认 + session root 内；索引投毒也拒；7 回归/43 passed | CLI --report 仍可读；硬链无法防；合法报告正文仍整份返回 |
| W3-EXP-01 P0 | 纠错一条 test 图可把 test 样本 id/标签写进 experience | `record_correction()` 写前对 test 集 id 调 `check_no_leakage()`，命中即抛不落盘；dev 正例仍写；6/54 passed | 未重扫历史 experience；写路径闸门不是数据隔离 |
| W3-LAB-01/02 P0×2 | 中文别名子串误命中；VLM 自报+泛“瓶”+库存=确认并补 label_text | CJK 整名+限定词白名单；“VLM 一律 vlm_unconfirmed”，不反查库存、不用库存名补证据；20 新回归/334 相关 | 仍是枚举整名非化学解析；新库存可经 OCR 标签确认但无人工确认 API；OCR 低置信门另修（0.7） |
| VID-01 P1 | 流 API 任意 URL/本地路径：SSRF + 任意本地视频外读 | 四入口默认 allow_local=False；解析每个地址，拒 loopback/私网/链路本地/保留/组播/未指定；仅公网或显式 allowlist；HTTP 默认拒；10 新测/123 passed | DNS 校验后 cv2 会再解析，TTL=0 重绑定非强防；白名单不按端口；本机 CLI 仍 allow_local=True |
| MD-01 / MD-13 / PF-01 / LLM-03 P1 | local_only 只信 kind；`127.` 前缀/`*.local` 当本机；多图直连绕回 settings 云端 | local_only 必须 kind=local 且 ipaddress 严格回环；无 base_url 的 local 标签、远端 LocalBackend 全排；LocalBackend(None) 归一 127.0.0.1；多图只取策略候选、无候选 fail closed；非法 policy 抛错；25+22 新回归 | auto/local_first 仍可出网；只覆盖已审视觉/多图调度门；本地端点自身转发不在模型内 |
| PF-02 P1 | 远程 http 端点被接受且无警告，Key 与图片明文出网 | 新增/更新拒远程 http；历史档案可读但 usable=False+warning；dispatcher 跳过、build/probe 不发请求；gateway 新增拒；check_health 请求前返回 unreachable | 旧远程 http 档案仍在 store；auto/api_only 下既有 registry 远程 http 的 URL 策略未统一 |
| PF-03 P1 | Key 明文落主文件与 .bak；Windows chmod 不设 ACL | 临时文件写前 icacls 去继承（仅当前用户/SYSTEM/Administrators）；主文件与 .bak 同套；旧可解析 .bak 清 Key；加载时修旧 ACL；6/140 passed | 主文件与旧 llm_config 仍明文（用户接受）；同用户进程/管理员/备份可读；不可解析旧 .bak 只收 ACL 不清原文 |
| LLM-04 P1 | 非法 SAFETY_MODEL_DISPATCH_POLICY 静默回退 auto | 非空非法值 normalize_policy/构造阶段即 ValueError；仅空/缺省 auto；16 新回归 | LLM-10 未修：get_llm() 仍可能把 ValueError 吞成 MockLLM；不送云端但原因不透出 |
| W3-SH-01 P1 | frame_meta 到深度 6 直接 str(容器)，secret/token 绕过黑名单 | 超深度一律固定 `<max-depth>`，不再序列化容器；13 新回归/154 相关 | 只修这一 sanitize；其他日志/事件字段脱敏未全部证明 |
| W3-SH-03 P1 | verify 默认先删损坏尾行再验链，篡改可得 ok:true | verify 默认 recover_tail=False 只读；rollback 禁 recover；确需恢复显式 opt-in；坏尾验 false 且文件字节不变 | 链无密钥/无锚点，删尾或整链重算仍过（MD-11 未修）；跨进程锁（W3-SH-13）未修 |
| W3-SH-02 P1 | rollback 先截 ledger 再读 queue，queue 坏时 ledger 已回卷 | 预读校验 ledger/queue/review events，三份 staged 临时文件后 replace，失败从备份恢复；坏 queue 时四份文件字节不变 | 三文件 replace 非跨文件崩溃一致事务；未做断电注入 |
| S3-02 P1 | 登记表并发读改写无锁、写非原子，40 并发只留 30；损坏 JSON 当空表覆盖 | 模块级按 resolved-path 共用 RLock；mkstemp+flush/fsync+replace；损坏抛 InventoryDataError 且原文件不动；40 并发全留 | 仅进程内 RLock；跨进程锁仍 P2 |
| S4-03 / S4-02 P1 | 共享 CostTracker 并发串桶、ledger 丢行；benchmark usage 恒 None，估算当实测 | 每 analyze/benchmark 独立 tracker；ledger append 锁；`_post` 抓 provider usage、threading.local 隔离；20 新回归/435 相关 | 跨进程同时写同一 ledger 无互斥；无 usage 时仍回退估算（不称已测） |
| FB-03 / ORCH-01 P1 | 回滚先改后校验，失败也污染；rollback_to 只截 ledger，不卷热状态/防抖/人审队列 | FB-03 先校验再还原；ORCH-01 回卷相应状态并保持队列锚点；126 相关 | 各子系统各自回滚，不是统一时间点；未全量故障注入 |
| EV-01 / EV-04 / EV-09 P1 | 任一 hazard=false 就 suppressed 其余未观察；裸对象判强；多类 risk 永远 no_rule_candidate | 全部 hazard 显式 false 才 suppressed，部分 false 落人审；每个 inventory 对象必须有 evidence（guard+gateway 双防线）；不可映射显式 `adapter_unsupported_risk_type` | 4 类风险仍缺 B1e 结构化事实契约；不能称规则链全接通 |
| A-01 P0 | crop 复检重建 facts 清空已 confirmed ppe_missing | 按身份合并 facts、保留旧字段；14 回归 | 只证该合并路径，不能推出所有 Agent 合并无损 |
| W3-SH-04/05 P1 | candidate/warning 当强证据；任一正常传感器事件让 visual-only 风险消失 | 强视觉只认 confirmed；未关联 visual 独立生成 `visual_inferred_risk`（uncertain） | 阈值/校准仍有 P2；“保留”不等于判对，冲突仍应人审 |
| W3-EV-02/03 P1 | calibration 以有报告为总体；失败/空报告当 100% 置信 | labels 为权威总体，缺/失败/标签外分列；失败样本 None 并剔除；重复 ID 显式报错；16 新回归/473 相关 | 无 analysis_errors 的干净空报告仍按旧契约 confidence=1.0；旧指标不重写，别引旧 ECE=0 |
| PT-01 P1 | 同名用户模板静默覆盖旧正文 | 无 template_id 同名拒绝不写盘/不备份；显式 id 才更新；copy 同名拒绝；51 passed | 提示词自由文本，未做注入测试；用户模板落 tracked 文件（S2-13 相关） |

### 11.3 仍未修 / 接受的风险

| 类别 | 事实 | 影响与处置 |
|---|---|---|
| 明文凭据（接受） | llm_profiles.json 主文件、旧 llm_config.json 仍明文；ACL 只本机账户隔离，不是加密 | 用户已接受；不得写“Key 已加密”；拷机/分享前清空并轮换 |
| 跳转带 Key（未修） | LLM-06/LLM-05、MB-03、S2-11：跨源 302 可把 Authorization/x-api-key 带到新 host；错文/适配器旁路可能未擦 Key；`/api/settings/test` 裸 urlopen | 只用可信 HTTPS；不要用会跳转的第三方网关；后续统一 opener/重定向策略、拒绝跨 host 或剥 auth 头 |
| URL 校验缺口（未修） | S1-01：validate_llm_base_url 仅字面量；`localhost.`、十进制 IP、解析到 127 的域名可绕；S4-01 只修记录读 | 属用户自填地址 SSRF 面（P2）；若不符部署假设，停用 settings/test 或另开修复 |
| Origin/CSRF（未修） | S2-13：`Origin: null` 放行，prompt_templates/copy 还允许非 JSON 简单 POST；全部写接口无 token | 浏览器访问本机服务时恶意页面可能跨源触发写入；不要暴露到不可信网络；用完关服务或隔离浏览器 |
| 账本可信度（未修） | MD-11 哈希链无密钥/锚点，删尾/整链重算仍过；MD-12 dispatcher ledger 默认在 QA 目录、未 gitignore，含 text_preview 前 200 字与绝对路径；W3-SH-13 跨进程锁仍缺 | 别当“防篡改证明”；不要提交含正文/路径的 ledger；发布前清理并 ignore |
| 路径/人脸残留（未修） | S4-04 视频/评测 job 响应带绝对路径；S3-09 verify 错误 detail 带路径；S1-03 中文紧邻盘符/UNC 未脱敏；VID-16 PDF 可嵌报告指定的任意绝对路径图片；W3-LAB-18 头部裁剪图留共享固定临时目录 | 共享截图/导出 PDF/临时目录前先清理；不要用不可信报告触发 PDF；人脸裁剪图视为敏感数据 |
| 其他 P2 | PF-08 health 的 endpoint_models 可回显 Key；334 P2 多数未审修 | 逐项风险台账、定 owner；不能把“P1 清零”说成“没有安全问题” |
| 仓库/数据合规 | 仓库仍 public、建议转 private；fresh60b EXIF 已剥 | 公开前转私有或彻底清；剥 EXIF 不解决人脸/工牌/实验信息；拿不到授权不对外放真实素材 |
| 未评估项 | 未做 prompt injection 专项测试；无账号/权限体系；未做公网、多用户、速率滥用、供应链与杀软评估 | 披露里明确“未评估/不适用”，不臆造已防护 |

### 11.4 披露与发布前最低检查

**能说 / 不能说**：
- 能说：“在单机单用户假设下，r896 的 5 个 P0、91 个 P1 ID 已修并带回归；最终 3736 passed / 2 skipped / 2 xfailed，commit 2edce92。” 不能说：“已通过安全认证”“无漏洞”“P0 清零即安全”“达到等保/个保要求”。
- 能说：“local_only 会排除非回环/非 local 后端；多图、非法 policy 与远程 http 的新增入口已收紧。” 不能说：“图片永不出本机”（auto/local_first 仍可出网，且只覆盖已审视觉路径）。
- 能说：“主文件与 .bak 的 Windows ACL 已收紧，.bak 不再含 Key；主文件明文是用户接受的设计。” 不能说：“Key 已加密存储。”
- 能说：“账本能验出链条断点，rollback 失败不会先改文件；verify 默认只读。” 不能说：“账本防篡改/不可抵赖。”

**对外发布/演示前**：① 仓库转 private 或彻底清后公开；扫描历史提交与工作区配置，删除或轮换明文 Key（主文件、旧 llm_config、可能的 .bak），不要只删当前文件；② 清 uploads/sessions/frames/临时裁剪图与含 text_preview/绝对路径的 ledger；演示图去人脸/工牌/门牌；③ 只监听 loopback、SAFETY_ALLOWED_HOSTS 最小化、不暴露局域网/公网；端点只用 HTTPS，local_only 时确认回环；④ 已知 P2 形成残余风险清单（编号、影响、owner、截止），接受要有署名；⑤ 若怀疑 Key 曾随记录/接口/仓库外泄，先吊销/轮换再清文件与排查日志。

**披露措辞**：“内部代码审计 + 自测回归：共审约 7.38 万行快照，5 P0/91 P1 已修，P2 多数未修；修复由同一开发团队完成，未做独立渗透测试、未做公网/多用户评估、未做安全认证。” 测试总数是工程健康证据，不是安全覆盖率；红→绿测试多由修复者自写，不能当独立验收。

---

## 12 路线图与答辩 10 问

> 以路线草稿 M 为主，吸收 E 的外部评审视角。**结论：四条硬线按独立干净口径全部未达标；整体自评 ≈62%，仍 NO-GO。** 自评加权口径（个人/团队判断，非外部测量）：A 独立 bbox 30×30%｜B 端到端漏报 72×20%｜C 1FPS 70×10%｜D 证据/回滚 78×15%｜E 全链路 73×15%｜F 工程 85×10%。

### 12.1 四条硬线逐项现状

| # | 硬线 | 当前最诚实的数字（必须带口径） | 距目标 | 独立验收？ | 结论 |
|---|---|---|---|---|---|
| 1 | 干净独立 test 检测 mAP@50 ≥90% | 56 张、GT v2 852 container（另 4 heat）：**AP50 .3984**（TP 446/852，preds 1424，Kimi 最佳融合；in-sample，AI 共识 GT，非 gold，非验收）；无 Kimi 重搜 .3654；dense4 .2712；20–40px 召回 37.9%、<20px 27.0%；6 源 oracle 覆盖 66.08%（全 10 源 73.9%，不是 AP） | **−50.2pp**；现有 6 源覆盖诊断也差 23.9pp | 否 | 不达标，12/24 前不可达 |
| 2 | 端到端风险漏报 <10% | r785 回溯 gated zoom **2/31=6.45%**，Wilson 95% CI **[1.79%, 20.72%]**；auto 层 10/10（只 10/31 走 auto）、候选触达 29/31=93.5%、静默漏 2/31；auto FP 0/40，gated 阴性自动 FP 13/40=32.5%；标签 = 42 条 AI 三模型共识 + 29 条用户裁决，`human_double_annotated=false` | 点估计过线，**CI 上界超 10.7pp**；n=31 即使 0 漏报上界约 11.0% | 否 | 不可 claim <10% |
| 3 | 监控流 ≥1FPS | w24 90 帧 in-stream **1.000**，含尾 **.817**；p95 **14.86s**、max 27.10s、排空 21.11s；w32 1.041/.875；w16 60 帧 .980/.873；3 摄 gated 1.207 次/s（r835） | 流内平均贴线；含尾 .82–.93 不达；p95 是 14.9 个采样间隔 | 否：循环实验视频、1/3 黑帧；未连真 RTSP、无长时 | 只能“流内平均贴线” |
| 4 | 证据链可追溯、可回滚 | 有 ledger/hash、版本快照、rollback、复核写入链与大量回归；EA-10 后续已修（verify 只读，recover_tail=False）；**EA-08×2（alerts.jsonl 不在 hash 链）与 EA-09（rollback 不回卷在线告警 state）仍 strict xfail**；EA-05/06/07 提案未 apply。r900 evidence-audit 原自跑 **19 passed / 3 xfailed**；修复后同口径复跑未见落盘、待补，且**不在全量 tests 收集内**；全量那 2 个 xfailed 是另外的旧项 | 未收口 | 否 | 工程基础在，硬线未过 |
| 5 | 禁旧泄漏/伪标签冒充 GT；无独立证据不 claim 完成 | 对外主口径已换 GT v2；旧尺 .4674/+3px .4852 退役；自评 62% NO-GO；但应用内评测仍读旧 GT v1 439 框（侧车未接）；benchmark56 许可 15 条待回源、`external_release_ready=false`；仓库转 private 未见确认 | 材料发布与产品口径未就绪 | 否（口径自律项） | 过程合规大半做到，发布/产品口径仍待收口 |

**读表三条纪律**：三把尺子（旧 GT v1 439 已废；GT v2 852 AI 共识非 gold；pilot15 71 框 in-sample）不能混；每个比例带 n、分母、CI、in-sample/回溯；oracle、auto 子集精度都不是总体准确率。

### 12.2 工程上能短期补的（不把硬线变达标）

| 可补项 | 现状 | 最小动作 | 完成定义 |
|---|---|---|---|
| 证据链 EA-08/09 | 改/删 alerts 后 verify 仍 ok；rollback 后 alert state/streak 不回卷 | alerts/state 与 hash 链绑定；rollback_to 级联回卷 alerts/state；EA-08/09 转绿（原 r900 套件 19 passed/3 xfailed，EA-10 后已修） | 同口径复跑 0 xfail、`evidence_audit/` 全绿、留独立复跑原文（全量 2 旧 xfailed 另处置） |
| P2 334 | BUG 224 / DESIGN 62 / MISSING 27 / SECURITY 21；绝大多数未动 | 按“用户可见错误 > 数据正确性 > 安全 > 设计”排；先修 MB-01/02/07、S4-10/S4-16 | 逐条状态表（fixed/accepted/不做及理由）；不写“全部清零” |
| 真 RTSP / 长时流 | 本机源/mediamtx 协议验证过；未连真实品牌摄像头；≤60 帧；先抓帧再分析；视频不进记录 | 接 1 台真 RTSP（含鉴权/编码/断流重连），连续 30–60min；视频结果入记录；补取消/总超时 | 现场日志 + 重连/丢帧/告警时延表 + 可回放录像；只叫“真机实测”仍非独立验收 |
| 真实上传全链路 | 真模型+HTTP 视频有过；缺“真 key→上传→分析→记录→PDF→导出”完整留痕；FB-09 只 Node 桩；旧报告/PDF 不回填 | 起真实服务走全链并留审计日志/录屏 | 端到端一次通过（含 PDF），绑定 commit 与日志 |
| auto 层 | auto 10/10 但只覆盖 10/31；单图 upload scope 后除高风险 immediate 外单图不再触发告警候选（待产品裁决）；门是在 r785 3 个 FP 上打的补丁 | 写清 auto 产品定义与阈值来源；新独立复跑验证路由 | 报清 auto 的 n/分母；新跑一次路由计数并公布 |
| 预算 overshoot | CT-01 已接：preflight 402、逐请求 gate、未知价 fail-closed；残余并发 overshoot ≤ workers−1、未知价首请求后才 fail-closed、不含 video/stream/pilot、旧直连无逐次计量 | 在飞请求按单次保守上界预占，或 workers=1 严格档；覆盖 video/stream/pilot | 并发不越上限的测试；文档改称“估算软门” |
| UI 的 PDF 豁免 | 摘要/MD 有“已豁免 N 条 PPE 缺失”；服务端 PDF 生成器未改 | 服务端 PDF 从同一字段生成 warning+明细；旧报告标“旧版未记录” | PDF 有同源 warning + 回归 |
| 其它边界 | webhook 只在测试内验；MR-01 只 review.secondary shadow；PF-03 明文按用户接受；UI1-02 只文案+命令；应用内仍旧 GT v1；许可 15 条待回源 | 全部写成“已知边界/用户接受项”清单，进交付说明 | 读者一眼分清已修/残余/接受 |

### 12.3 必须新实验/新数据才能补的：最小可行验收

**五件事缺一不可**：未用新数据 → 人工双标 gold → 预注册 → 冻结配方 → 置信区间与样本量。当前一样都没有。

**风险漏报样本量（Wilson 95% 上界 <10%，二项近似）**

| 独立风险样本 n | 上界 <10% 允许的最多漏报 | 该点估计 | 若真实漏报 5%，通过概率（近似） |
|---:|---:|---:|---:|
| 31 | 0 条也过不了（上界约 11.0%） | — | — |
| 120 | 5 | 4.2% | 44% |
| 150 | 7 | 4.7% | 52% |
| 200 | 11 | 5.5% | 70% |
| 300 | 19 | 6.3% | 88% |

- 只想把 CI 上界压到 10% 以下，0 漏报也至少 n≥35；想有把握通过建议 **n=200–300**，预注册“最多漏 11/200 或 19/300”。这是二项近似、未含设计效应；同一视频多帧/同场景会聚簇，真实 CI 更宽，应按场景/视频 cluster bootstrap 或按事件计分母。
- bbox 没有二项表：按图 cluster bootstrap；建议 **≥100–200 张独立图**，dense/小框与常规各 ≥30，每层先写目标与报告方式。不要用 56 张同集数字做“样本量证明”。

**最小可行验收方案（12/24 之后，约 1–2 周；不是承诺）**：
1. **先写预注册，后碰 test**：主指标、阈值、分层、排除标准、停止规则一次写死；冻结代码 commit、模型/提示词/阈值、数据 manifest SHA-256；test 只看一次。
2. **新未用池**：同场景、未进过任何 prompt/调参/复盘的新图（或新视频抽帧）；许可可说明；不与 56/52/pilot15/fresh60 重叠。
3. **人工双标 gold**：两名标注者独立标（bbox 按统一 IoU；风险按类型/时间/严重度），盲于模型输出；第三方仲裁；报一致性（κ）；gold 冻结并给 hash。
4. **一次性评测**：bbox mAP50（总体+dense/小框分层，按图 bootstrap CI）；端到端风险漏报（auto/人审/静默三层 n 与分母，Wilson CI，按场景聚簇校正）；监控流 30–60min 真 RTSP 实测（流内 FPS、含尾排空、p50/p95/max 告警时延）；证据链验收（篡改 alerts 必须被 verify 发现、rollback 级联回卷、verify 只读）。
5. **无论好坏全报**：点估计+n+分母+CI+全部分层与失败样本；不许换小样本或重跑挑好结果。

**时间判断**：收数据+双标乐观 3–7 天，冻结+一次性评测 1–2 天；从 12-22 起最早现实是 12 月底之后。**12/24 当不上“达标日”。**

### 12.4 答辩 10 问（诚实回答）

1. **mAP50 到 90% 了吗？.3984 是什么？** ——没有。是 56 张 GT v2 的 in-sample AP50，AI 共识 GT、非 gold、非验收，差 50.2pp；旧尺 .4674 已退役，不能当卖点。
2. **风险漏报 6.45% 不是已经 <10% 了吗？** ——那是 r785 回溯 2/31 点估计；Wilson 95% 上限 20.72%；n=31 即使 0 漏报上界仍约 11%；标签不是人工双标 gold。不能 claim。
3. **1 FPS 不是实测过了？** ——只有 w24 90 帧流内平均 1.000；含尾 .817、p95 14.86s、max 27.10s，循环实验视频，没有真 RTSP 长时。是贴线，不是稳定达标。
4. **证据链怎么证明可追溯、可回滚？** ——有 ledger/hash、版本快照、rollback 和回归；EA-10 已修（verify 只读），但 EA-08/09 仍未收口（alert 不进 hash 链、rollback 不撤 alert state）；修复后同口径复跑待补。硬线未收口。
5. **28 路审计、P0/P1 全修、3736 passed，不就基本完成了吗？** ——修的是代码缺陷；验收看独立泛化。P1 清零≠硬线达标；P2 334 多数未动；整体 62% NO-GO。
6. **有没有独立 test、人工 gold？调了多少次？** ——没有。56/52/pilot15 全 in-sample；pilot15 同集 74,637 次搜索；GT v2 是 AI 共识；fresh60/60b 无 gold 且已用；线上真实复核 n=0。
7. **换个更强模型、多投票、加融合能不能到 90%？** ——不能靠堆票：6 源 oracle 覆盖只有 66.08%，20–40px 召回 37.9%，dense4 AP .2712；需要新数据、人工框或小目标专用模型，prompt/投票救不了。
8. **auto 10/10 是 100% 准确吗？** ——只是 10 张走 auto 的子集全对；auto FP 0/40，但全量阴性自动 FP 13/40=32.5%，静默漏 2/31。分母不同，不能当总体准确率。
9. **成本、延迟、隐私能上生产吗？** ——预算门接了但并发可能 overshoot ≤ workers−1、未知价首请求后才 fail-closed、未覆盖 video/stream/pilot；Key 主文件明文按用户接受（只收紧 ACL/.bak）；仓库转 private、许可回源未完成。长尾 15–27s。
10. **12/24 你能交什么？凭什么信你没造假？** ——交 commit 2edce92、全量 pytest 原文、28 路审计与 FIX 报告、NO-GO 声明、复现命令和未修清单；所有数字带 n/口径/CI；失败照样写。没有独立验收，就不说“达标”。

### 12.5 12/24 的诚实判断

**12/24 不可能按原定四条硬线验收通过。** bbox 差 50.2pp 且有覆盖上限证据；风险要百例级新数据+独立双标 gold，两天做不完；1FPS 只有贴线平均；证据链还差 EA-08/09。唯一诚实选择：交一份**可用、可审计、明确标 NO-GO** 的版本，把 12/24 定位成“整改与复盘节点”，不是“达标节点”。

可直接照说：“按原定四条硬线逐项核过：现在不达标，自评约 62%，NO-GO。已完成的是工程：逐行审计约 7.4 万行，P0 5/5、P1 91/91（去重 87/87）修完，全量 3736 项测试通过（commit 2edce92）。没达标的是：bbox 最好 .3984（56 张 in-sample、AI 共识 GT 非 gold，离 90% 差 50.2pp）；风险漏报 6.45% 是回溯 2/31，置信区间上限 20.7%；1FPS 只是流内平均 1.000，含尾 .817、p95 14.9 秒；证据链还有 EA-08/09 没收口。这些差距要靠新未用测试集、独立人工双标 gold、预注册后再冻结评测来补，不是再改代码或再调参能补的。12/24 我们交可用的工程版和全部证据，不把它说成验收通过；新的独立验收方案和排期在这里，请老师确认。”

**不要说**：“准确率 85%/接近 90%”“全部修完、全部达标”“漏报已 <10%”“风险低、基本可上线”。**要主动说**：数字口径、没做到的、下一步需要什么资源（标注人力/摄像头/时间）。

---

## 13 多路草稿比较与校勘

> 依据 `RETRO_COMPARE_r896.md`（终稿前比较审校）。审校对象：4 份底稿（PROCESS / CHAT_DIGEST / MODELS / TOKENS）+ 12 份并行草稿（A/B/C/D/E/G/I/J/K/L/M/N）+ 附录 H + 图三件套，合计约 400KB。方法：读标题、§0、汇总表与关键段落，再按关键词回查原文；不重跑 pytest、不重新请求模型。**比较的结论是“没有一份可以直接当终稿”，各有不可替代的面，但时点与口径不同，必须以采用值统一。**

### 13.1 覆盖比较：谁最强，谁补什么

| 主题 | 最佳/唯一来源 | 其他主要补充 | 独有或易漏点 |
|---|---|---|---|
| 时间线/编年 | A | CHAT（一手纠错）、PROCESS、D | A 的早期失败案例 E1–E11；但日期以 CHAT 为准 |
| 系统结构/主链/状态机 | B | PROCESS §3、E、K、L | 唯一逐段读源码后的主链/状态机/三态表；默认只有一个 VLM 阶段 |
| 数据资产/标签 | I | C、E、G | 23 条资产、13 图池 + 2 语料、D1–D15 |
| 独立测试/准确率 | C | MODELS、E、I、M | 五点机理、正确/错误说法；E 的外部判词 |
| 多路融合/Kimi/DS | C（数字） | A（叙事）、E、G、MODELS | F1–F14 条件表；A 的接入故事线；G 的负结果 |
| 踩坑全集 | PROCESS §4（90 条编号） | C §3（60 条重写）、G、L、K、J | 过程编号 C1–C60 可回查；G 的细数 |
| 死路/负结果 | G | C、A、E | tile/SAM/SoM/grid/替代架构/热源/实时全表 |
| swarm/teamwork | D | J、H、A、PROCESS | 制度起源、四条硬门、协议审计、22+6 |
| Token/模型账 | TOKENS | D、MODELS、图 | 881 会话、15.04B、22 行全表、按天/主次 |
| QA/测试/回归 | J | A、H、C | 测试台阶、先红后绿、环境坑、strict xfail 边界 |
| UX/反人性 | K | PROCESS §4.5、G | 61 张方法、8 节点、P1 尾巴、3 笔“未真正接通” |
| 安全/隐私/证据 | L | H、C、G | 威胁模型、残余风险、发布前清单 |
| 路线图/12-24 | M | E、G、I | 四条硬线现状、样本量、10 问答 |
| 摘要/答辩/禁用词 | N | E、M | 60 秒/2 分钟稿、13 条禁用词 |
| 430 条名录 | H | — | 类型×等级、28 路计数、4 对重复 |
| 原始聊天/用户原话 | CHAT | A | 5 个有人主会话、19 活跃日、日期纠错 |
| 进步可视化 | 图三件套 | D | 每日 token / Top3 / 审计收口 / 测试台阶 |

**四个底稿不是可删的重复，而是事实地基**：PROCESS §4 是 90 条踩坑的唯一连续编号全集；CHAT 是日期/用户原话的唯一一手来源；MODELS 是开发助手 / 被评测模型 / 融合源的角色分离表；TOKENS 是 881 会话/15.04B 的审计底账。

### 13.2 冲突裁定（22 条，采用值）

| # | 冲突/易错点 | 采用值 |
|---:|---|---|
| K01 | 项目起点 | **10-25 20:09:39** 首条项目人类指令；10-16 是代码 v0.2；10-23 首次 GLM-4V；10-24 只是会话创建 |
| K02 | “12-18 17:55 大需求” | 真实为 **12-21 17:58:01**；12-18 17:55 是子任务标签串期，无此原文 |
| K03 | 12-20 被漏 | 必须补整天：94 条人类消息、主线 83（去重 82）；Kimi 盲评漏 21/31=67.7%，DS 12/31=38.7% |
| K04 | 1221night 何时建 | **23:56:27** 从当时 HEAD 建；`d8d31e7`、`3a7df0d` 23:25 在 `1218noon`；`2edce92` 在 `1221night` |
| K05 | 终态 vs 中间态 | **2edce92（00:39:18）/ 3736 passed, 2 skipped, 2 xfailed, 125.78s**；00:07–00:15 的“未提交/未全量”只作过程；G 的“UI 仍 6 P1”是修前快照 |
| K06 | P1 到底 91 还是 87 | **91/91 原始 ID；去重 87/87 独立**；430 原始 = 5+91+334；独立问题 426 = 5+87+334 |
| K07 | 视觉风险类别数 | 采用 **7 类**：ppe_missing、reagent_management、flammable_near_heat、food_or_drink、spill_or_obstruction、packaging_damage、container_bulging；文档“5 类”是滞后，知识库 6 类只是快照 |
| K08 | 视频/监控流是否走主链 | **独立旁路**：不走 r884 判官/防抖/events/ledger/PDF，不入分析记录；只在内存 job + runs/ |
| K09 | oracle 66.08 是什么 | **6 源并集覆盖 563/852=66.08%**，覆盖诊断，不是 AP、不是能力上界；全 10 源 630/852=73.9% |
| K10 | 1 FPS 是否达标 | w24 90 帧 in-stream 1.000；含尾 .817；p95 14.86s、max 27.10s；未连真 RTSP、无长时；只能“流内平均贴线、尾部无余量” |
| K11 | P2 是否清掉 | **P2 334 仅少量顺带修、绝大多数未动；UX P2 8 未清**；UX P1 6/6 已修但修后 61 张未复拍 |
| K12 | 12-21 消息条数 | 当日 assistant 消息 **17,679**，其中有 usage **17,678**，无 usage 1 条；totalTokens 3,563,897,265、204 活跃会话；两个数都可用但必须带定义 |
| K13 | 主会话/活跃日口径 | 12 个主会话（含 7 个无人类指令的定时/常驻）；**5 个有人主会话**、1,027→961 条人类消息、主线 655→635；22 个有 token 记录日 vs 19 个有主线指令日 |
| K14 | GT v2 是 852 还是 856 | **bbox AP 分母是 852 个 container**；856 = 852 container + 4 heat；TP 446/852、preds 1424 |
| K15 | 首波 15 路还是 22 路 | 终态 **28 路 = 第一波 22 + 第三波补漏 6**；“15 路”只是 22:00 初始派工快照，不当作终态第一波数 |
| K16 | 62% 是什么 | 只写“**自评 ≈62%（加权口径，个人/团队判断），NO-GO**”，不是外部测量或精确成绩 |
| K17 | 旧尺/新尺 | 只以 GT v2 852 框 **.3984** 为主口径；旧 .4674、+3px .4852 已退役（GT v2 下 .3032，默认关）；pilot15 .8451、Kimi 单模旧尺 .4044/.3157 仅历史 |
| K18 | 风险数字混用 | r785 回溯 gated zoom 2/31=6.45%、CI [1.79,20.72]%、FP 13/40=32.5%、auto 10/10 只覆盖 10/31、auto FP 0/40；risk71 真模型 5/31=16.13%、FP 25/40=62.5%；复跑 7/31=22.58%、27/40=67.5%；均非验收 |
| K19 | 15.04B 是否成本 | 本机 DSH assistant usage 快照，**不是账单**；cacheRead 97.54%；含起点前 81 条约 29,066,038；严格起点截断 15,008,498,704 |
| K20 | 默认三个 LLM Agent 投票 | **只有一次感知 VLM 调用阶段**；风险/复核/仲裁为确定性代码；`strategy_current=v0.9-rules-fast`、`evaluation_status=pending_api_evaluation`；roles 只 review.secondary shadow |
| K21 | blind_v2 规模与数字 | **147 候选；人工裁决 0 行、is_gold=false、freeze_eligible=false、全 pending**；临时标签不当准确率；三分类一致 28.6%、105 分歧、25 硬分歧 |
| K22 | “P1 已修 48/52/54” | 首轮中间数只作过程（约 48 独立 / 52 ID）；终态 **91/91 原始、87/87 独立** |

**终稿采用的数字口径卡（摘要）** 已在第 0 章与第 4、8 章逐项落地；任何对外引用都用“数据集（n，GT 来源，是否 in-sample）+ 指标 + 分母 + CI + 非验收”的模板。

### 13.3 各路线独家、别路没有但必须保留的（要点）

- **A 独家**：早期 E1–E11 细节（mock 0.42 被判 confirmed、对照组恒 0、AVIF 18/43=41.9% 零调用、ID 两套命名空间 41.9% 预测未入指标、4 重复帧算 4/4 persistence 置信 1.0、GT 护目镜错 3 张）；11-29 的 9.3% 同配置三次 9.3/20.9/7.0–16.3；经验包 +4~7pp 的三重反证（59% 收益来自 3 张图、McNemar 功效 1.5%、prompt 47 vs 4515、阶梯 +.012/0.5 张）；12-20 首个 Kimi 盲评 67.7%、DS 38.7%；“为什么 12-18 17:55 不存在”等日期校勘。
- **B 独家**：默认主链一次 perception VLM + 确定性代码；`status` / `frame_decision` 两套状态；`human_review_enabled=false`→record_only 不升 auto；`AlertDebouncer` 按 camera、仅 auto、同帧/缓存不计；rollback 只回曾生效版；12 个前台 tab 与 API 对应；默认/可选/未接三态表；`sensor_fusion` 需显式事件；shadow ledger 未接在线；`strategy_current` 待 API 评测。
- **C 独家**：为什么不能验收的五点机理；正确/错误说法逐条；F1–F14 的严格条件；84 样本最终多 Agent 评测（Macro .3276 / 条件召回 .3333 / 漏报 .6667 / FPR .2000 / 失败 3/43 仍入分母）；风险分层（auto 10/10 仅 10/31、候选触达 29/31、静默漏 2/31）；P2 里最该记住的坑。
- **D 独家**：制度演化（12-18 才成制、四条硬门、并发上限 16、22+6）；token 结构（子 69.8% 消息 / 45.48% token；最大单会话 7.17B=47.67% 跨阶段）；14 条弯路。
- **E 独家**：外部评审三层判定；主 claim / 探索性副 claim；7 项补实验；5 个审稿 Q&A；62% 不是可复现测量。
- **G 独家**：死路细数（tile .1181、SAM .4180/.4504、SoM .1934、grid .1816/.0720、+3px .3032、WBF3 .0988）；替代架构全表（ChemEq25 域内 .9859 vs 真实 EHS 2.49%、COCO proxy R49.17%、V2 R63.75% 但 1.11 FPS、切块 R78.75% 掉帧 71–72%、蒸馏 F1 .698<.711）；A4/A2/A1-D 三连败；实时死结；负结果资产表。
- **I 独家**：23 条资产；blind_v1 19 图全正漏 42.11%；blind_v2 177→147；许可与数据债务；ChemEq25 4,517 图；fresh60b 曾含 EXIF。
- **J 独家**：813/850→1356→3585→3736；直接替换核心规则 123 项失败；中间 3704/4；命令与 GBK 环境坑；evidence_audit 原自跑 19 passed/3 xfailed 不在 tests 里，EA-10 后修复、同口径复跑待补。
- **K 独家**：61 张截图方法（时间、尺寸、同哈希重复、OOM 后重派）；8 节点；3.4px 余量；手机 CSS order 只视觉；UI1-02/PIPE-01/FB-09 三笔未接通；P1 尾巴 K-1…K-10。
- **L 独家**：威胁模型（单机 127.0.0.1、Host/Origin 非鉴权、全部写接口无 token、Origin:null 放行、302 带 Key、DNS 重绑定、账本无密钥/锚点、dispatcher ledger 含 text_preview）；发布前 5 项。
- **M 独家**：四条硬线现状与权重；风险样本量表（n≥35 才谈上界<10%，建议 200–300；bbox ≥100–200 张、每层≥30）；10 问答；“12/24 不可达、交工程版+NO-GO”。
- **N 独家**：60 秒/2 分钟稿、13 条禁用词、一句话口径模板。
- **H 独家**：430 条逐条名录、4 对重复、类型×等级、28 路计数。
- **图独家**：四面板、图数据表、17,679/17,678 的 usage 差。

### 13.4 待核与“不得写成事实”（G01–G18）

- 修复有 FIX 报告 + 自写相关 pytest；lead 复跑只证明测试绿；**无独立评审/渗透**。
- P2 334 与 UX P2 8 未逐条复验、无逐条 fixed/accepted 台账。
- 未连真 RTSP、无长时/断流实测；真实上传全链路缺“真 key→上传→分析→记录→PDF→导出”留痕；FB-09 只 Node 桩；修后 61 张未复拍；3.4px 用 file:// 注入测。
- EA-08/09 未收口（EA-10 后续已修；修复后同口径 evidence_audit 复跑未见落盘、待补）；全量 2 skipped/2 xfailed 与 r900 evidence_audit 原自跑的 3 xfailed 不是同一批。
- 没有独立测试/人工 gold；GT v2 是 AI 共识、循环性未解；数据发布未合规；仓库转 private 未见确认。
- 明文 Key 是用户接受；未做 prompt injection、无账号权限、无公网评估。
- Token 是 00:14 单次快照，只本机 DSH assistant usage，含起点前 81 条，不能当成本/相加。
- 62% 是主观加权自评；430 是原始发现含重复、有合并后不成立项、无运行时验证；tests 未逐行审。
- 应用内仍读旧 GT v1 443 框、GT v2 侧车未接；`evaluation_status=pending_api_evaluation`。
- model_roles 只 secondary shadow、feedback_tuning 默认 off、RiskLedger/IncidentService 零生产调用、部分 sensor 仍 coverage_gap。
- 图 A 日用量 00:14 快照、图题 00:40；22 个 token 记录日 vs 19 主线日口径不同。
- 22 个 provider-model 全程出现，但日志无逐任务归因；Kimi Code 具体 model id 未逐条记；不能写“所有任务都是 X 模型”。
- 没有“真服务全流程跑过”的证据；Edge 45/45 是 mock/headless；未重启线上服务复验。
- 影子和辅助模块（Second Opinion、A2/A4、OCR、YOLO 导出）默认 off/未接 pipeline。
- 不得把“模块存在”写成“功能已经上线”。

### 13.5 并稿处理与“必补三件”

- **合并**：踩坑按“数据/指标、语义与失败开放、并发与安全、流程、UX”五类归并，保留 C1–C60 编号与证据入口；Swarm 合并演化线+四条硬门+22+6+14 条弯路；数字只用一张口径卡；token 全表进第 8 章。
- **压缩**：TOKENS 按天/provider 全表已保留（复核对账需要）；各草稿的“本文只写本文件”模板话、重复的“停手线”段、重复的“做成/翻车”清单已合并；H 全文收为附录 A。
- **比较稿要求的“必补三件”** 已落地：① **终态×口径总卡** → 封面表 + 第 0 章 + 第 4.1/8.1 节（2edce92 / 3736 / P0 5/5 / P1 91/91（87）/ UX 6/6 / P2 334 多数未修 / 四条硬线未达标 / 62% NO-GO）；② **完整的“未完成与残余”** → 第 3.2 数据债务 + 第 9.4 QA 债 + 第 10.3 UX 尾巴 + 第 11.3 安全残余 + 第 12.1 四条硬线；③ **数据验收最小可行方案** → 第 12.3。
- **本次总编采用而改写的地方**：A 的“首波 15 路”→ 采用 22+6（15 只是 22:00 初始派工快照）；I 的 856 → 正文口径写 852 container（另 4 heat，总 856）；PROGRESS 的 17,679 → 正文同时写 17,678 有 usage；G 的“UI 仍 6 P1+8 P2”→ 明确是修前快照，终态 UX P1 6/6 已修、P2 8 未清。
- **没有采用的说法**（已在第 1.4 节列出）：10-24 起点、12-18 17:55 大需求、1221night 23:20–23:30、第二轮未 commit、12-07 项目很热、9.3% 在 12-04、12-21 17:24 开始等。

### 13.6 比较的局限

比较稿与本章都只做文档级校勘：没有重跑 pytest、没有重跑模型请求、没有重读全部源码；采用值以“带时间的最新证据”为准，源头证据仍可能有更深的问题（例如 tests 未逐行审、430 条部分未复核）。比较不是第三份审计，**“没有发现冲突”不等于“都对”**——仍需按附录 B 的复核路径回查原文。

---

## 14 附录索引

| 附录/文件 | 内容 | 何时查 |
|---|---|---|
| **附录 A（本文件末尾）** | r896 代码审计 **430 条完整名录**：P0 5、P1 91（含 4 对重复）、P2 334；按审计路分组；含类型×等级、28 路计数、读表说明 | 查某条 bug、ID、原始位置、状态 |
| **附录 B（本文件末尾）** | 复现命令、关键数字自检、术语表、60 秒/2 分钟答辩稿 | 复核、上手 |
| `RETRO_APPENDIX_FINDINGS_TABLE_r896.json` | 430 条机器可读版（完整标题、位置、状态、类型、审计路；P0 带根因） | 程序检索/统计 |
| `RETRO_CHAT_DIGEST_r896.md` | 用户原话时间线、5 个有人主会话、19 个主线活跃日、日期纠错 | 核对“什么时候谁说了什么” |
| `RETRO_PROCESS_r896.md` | 过程底稿（90 条编号坑、终态数量表、不建议继续） | 连续编号索引 |
| `RETRO_MODELS_r896.md` | 开发助手 vs 被评测模型、模型→数字→口径 | 模型事实 |
| `RETRO_TOKENS_r896.md` | Token 总账、22 组合全表、按天、Top15、主/子 | 对账 |
| `RETRO_COMPARE_r896.md` | 覆盖矩阵、22 条裁定、30 条独家、18 条待核 | 并稿依据 |
| 草稿 A/B/C/D/E/G/I/J/K/L/M/N | 编年/系统/坑与指标/swarm/外部/死路/数据/QA/UX/安全/路线/摘要 | 需要更深原文时 |
| `RETRO_PROGRESS_r896.png` + `_data_r896.json` + `.md` | 四面板进步图与数据、图注 | 答辩/摘要 |
| `RETRO_MODEL_TOKENS_ALL22_r896.png` | 全部 22 个 provider/model 的 token 明细图（input/cacheRead/output/total/占比，第4名起不折叠） | 手机看明细 |
| `CODE_AUDIT_r896_MASTER.md` | 审计总表：状态、每路清点、FIX 证据 | 查“修了没、什么证据” |
| `full_pytest_r896_round2.txt`、`full_pytest_r896.txt` | 两次全量原文（3736 / 3585） | 验证测试终态 |
| 28 份 `code_audit_r896_*.md/.json`、`FIX_*_r896.md`、`fix_*_pytest.txt` | 逐路原始发现与每批修复 + 红→绿原文 | 深挖某条 |
| `METRICS_WEAK_r894.md`、`GOALS_r879.md`、`risk71_real_r895.md`、`vlm_bench_r865/*/REPORT.md`、`gt_v2_r871.md` | 指标/目标/风险/横评/GT 修尺 | 数字源头 |
| `UX_REAUDIT_r894.md`、`ACCURACY_ESTIMATOR_r890.md`、`FEEDBACK_TUNING_r891.md`、`MULTIMODEL_r888.md` | UX 14 条、准确率估算、反馈调优、多模型 | 专题 |
| `HANDOFF_r901.md`、`LEAD_SESSION_r902_LOG.md` | OOM 后交接与 20:33–00:40 现场流水 | 过程复核 |
| `docs/失败案例记录.md`、`docs/EXPERIENCE_LADDER_REPORT.md`、`docs/DATASET_CARD.md`、`docs/EVALUATION_PROTOCOL.md` | 早期 E1–E11、经验阶梯、数据卡、评测协议 | 历史坑/数据口径 |

## 15 v2.0–v2.2 增补：P2 清零与残余修复（01:37–04:00；§15.5=07:13、§15.6=07:55 追加）

> **读者先看本节。** 第 1–14 章、附录 A 与附录 B.1–B.5 是 2026-12-22 00:40 的 v1.2 基线稿；其中“P2 334 只少量顺带修”“2 xfailed”“3736 passed”“P1 残余”等说的是**当时**。用户 01:37 要求“先把这些还没修的都修完……我要一个能用的不是能运行的 bug”后，从 01:37 到 04:00 做完了这一轮。**当前状态以本节为准；前文与本节冲突时，以本节为准。** 准确率/独立测试集结论没有变：仍是研究原型，四条硬线没有独立达标，约 62%、NO-GO。

### 15.1 当前终态（04:00）

| 项 | 终态 |
|---|---|
| 分支 / 代码提交 | `1221night`；代码 HEAD **`8101ee2`**（`r896 P2 cleanup: 334/334 dispositioned + residual P1/E2E; full pytest 4273 passed`）；未 push。此前 `2edce92`（P1 清零）、`fc97d37`（v1.2 复盘稿）。 |
| 代码改动量 | `8101ee2`：**154 个文件，+19,457 / −2,121 行**（代码/测试/配置/UI/报告辅助，主要是逐条 P2 修复、红→绿测试和最后接线）。 |
| 全量回归 | **`4273 passed, 2 skipped, 6 warnings in 165.12s`，exit 0，0 xfailed**（`full_pytest_final_r896.txt`；命令 `.venv\Scripts\python.exe -m pytest tests -q --tb=short`）。 |
| 证据链审计 | `EVIDENCE_AUDIT_r921`：12 文件 **133 passed in 15.31s，0 xfailed**（`pytest_evidence_after_p2_final12.txt`，在最终 server 改动后复跑）。 |
| P2 原 334 条 | **fixed 305 / already_fixed 21 / wontfix 8 / handoff 0 / missing 0**。逐条终账见 `P2_CLOSURE_LEDGER_r896.md/.json`。 |
| 之前 P0/P1 | P0 5/5、P1 91/91 原始 ID（87 独立）、UX P1 6/6 的前轮结论不变；另补了 PF-03、CT-01、FB-09、PIPE-01、MR-01、EA 等残余（有边界，见 §15.4）。 |
| 准确率 / 验收 | **没有新增独立测试集。** 无独立金标、无端到端真实 VLM/RTSP 验收；约 62%、NO-GO 的口径不变。测试转绿不等于验收。 |

### 15.2 P2 334 条：全部有处置，0 条开放 handoff

- 01:38 生成 `P2_TRIAGE_r896.md/.json`，按唯一 owner 分派 334 条；各 owner 写 `p2_status_audit-*.json`、`P2_FIX_audit-*_r896.md`、`p2_tests_audit-*.txt`，每条有 `fixed | already_fixed | wontfix | handoff` + 理由/测试。
- **最终对账**：原 334 个 ID 统一去掉 `R896-` 前缀后归并（例：`R896-S3-03`=`S3-03`、`RULES-09`=`R896-RULES-09`），状态优先级 fixed > already_fixed > wontfix > handoff；**fixed 305（新增 300 + 最后 5 条 handoff 全部接完）、already_fixed 21、wontfix 8、handoff 0、missing 0**。见 `P2_CLOSURE_LEDGER_r896.md/.json`。
- 最后 5 条 handoff 的收口：
  - **PREFS-04 告警升级/值班确认**：新增 `src/alert_escalation_runtime.py`（RLock + 原子 `escalation.json`）；`/api/analyze` 触发告警后 ingest+tick；`GET /api/alerts/escalation`、`POST /api/alerts/escalation/<id>/ack|resolve`；事件复核页有值班确认/处置 UI 与 15s 轮询。边界：无独立 daemon 定时器，tick 靠 analyze 完成、`/api/alerts*` 读取与页面轮询。
  - **PREFS-10 incident/风险台账**：`src/analysis_observers_r896.py`；`create_app` 建 `IncidentService`/`RiskLedger`，新报告 import 后 `observe_after_analyze`（observer 异常不影响 analyze）；`GET /api/incidents`、`GET /api/risk-ledger` 与事件页展示。ledger `container_id` 为 report 作用域 `report_id:instance_id`。
  - **PT-04 模板接入分析**：pipeline 真消费用户模板（校验/注入拒绝/≤20k/记录 id version sha256）；`/api/analyze` 可选 `template_id`→`PIPELINE_POOL.analyze(...)`，异常→400，不暴露路径；`pipeline_wired=true`；UI 模板选择器只列 risk 模板，默认“策略默认”不传。报告 `config.prompt_template` 留痕（不存全文）。边界：模板正文直接用作 perception/baseline prompt，必须符合 findings JSON 契约；内置“风险盲评”模板口径不同，UI 已提示。
  - **PF-06 orchestrator 档案消费**：feedback 侧 `orchestrator_profile_candidates` / `build_orchestrator_llm_call`；`/api/feedback-tuning/draft` 用它按 `profile_id` 选档案，未配置/无 key 安全 400；UI 可选用途为 orchestrator 的档案，文案改为“生成反馈 prompt 草案、opt-in、applied=False、需人工确认”。不联网的 fake 测试覆盖。
  - **POLICY-03 risk policy 接线（限定范围）**：`evaluate_risk` 默认加载并校验 `configs/risk_policy_r746.json`，**41 个参数中 8 个已真影响默认规则**（flammable 4、spill 2、container 2），其余 33 个明确仍 shadow-only；`default_pipeline_wiring()` 只读契约 + 测试锁 wired 8/shadow 33，fully_wired False。不是“41 个全生效”。
- 另外顺带接上的 P2 后续：**SO-03** 由既有 `review.secondary` shadow 接线 + 3 条 e2e 锁定；**PREFS-14** dispatcher 消费 `preferences.model_policy`；**LLM-07** 上游 usage；**PIPE-08/PREFS-08/R883-P3-11/12** 等已在前段收口；**W3-BR-12** 服务端/UI 同口径；**CT01-FLAKE-01** 同微秒输出目录碰撞。**LLM-10** 安全回归：非法 dispatch policy（如 `local-only/local_olny`）不再回退成无 policy 守卫的直连；补 12 条安全测试。
- 8 条 `wontfix` 是经复核的**既定设计/非缺陷**，有既有契约测试锁定，不改（否则会改坏已冻结评分口径或旧配置语义）：
  - `BF-01`（WBF n_boxes 含同源多个框是 r813 冻结口径）、`TR-03`（全局 min_confidence 是 tracker 前硬下限）、`R896-MD-08`（Dispatcher.max_attempts 是候选预算，单候选 fail-fast 有意）、`R896-POLICY-05`（param_sources 记初始来源，覆盖状态用 user_modified 等，按 schema）、`W3-EV-23`（6 个非 Qwen adapter 明示 enabled=false / inference not implemented，不是假装可用）、`W3-LAB-16`（`{}`/`normal`→全部视觉风险是 legacy 兼容）、`W3-LAB-17`（tracking 事件→视觉风险是明示映射）、`W3-MISC-13`（evidence_geometry 只作离线 dry-run 测量；上线要另接 pipeline，不是内部缺函数）。

### 15.3 残余 P1 / E2E / 证据链（本轮补上）

- **证据链 EA 全收口**：r921 起点仍是 5 个 strict xfail（EA-05/06/08×2/09；EA-07/10 早前已修）；本轮修 all to pass，并清历史 r870 的 2 个 xfail。**133 passed, 0 xfailed**。EA-05 加 `evidence_review_anchors` 双链锚；EA-06 验证 audit hash chain 再信 rollback 豁免；EA-08 run ledger 绑定 alert 行 canonical digest + 存在性（篡改/删除都检出）；EA-09 rollback 同时回卷 alerts.jsonl 与 AlertDebouncer state。server `/api/alerts` 也改为调 `verify_alert_bindings`：篡改/缺失行强制 `verified=false/not_trusted/invalid/confirmed=false`，正常 contract 不变。边界：锚与 events 同库，不是外部 witness；legacy review 无锚。
- **PF-03 密钥静态加密**：新增 `src/secret_store_r896.py`，Windows DPAPI（CurrentUser，`dpapi:v1:` token）+ keyring/env 引用 fallback；`model_profiles.json` 与旧 `llm_config.json` 的 API key 首读自动迁移为密文，`.bak` 清空 key；损坏/跨用户密文视为空 key，不崩不误用；server `/api/settings` 改为**写盘前**加密，消除上轮“先明文落盘再加密”的极小崩溃窗口。边界：DPAPI 同机同用户；跨 Windows 用户不可解；Git 历史/旧备份仍可能含旧 key；非 Windows 无 keyring 拒写。
- **CT-01 成本门**：`CostTracker.reserve_call/settle_reservation/release` 原子预留上界；未知价且无 `max_cost_usd` → 首请求前拒绝；server 的 `/api/analyze` 三个主 LLM 方法与 `/api/benchmark/run` wrapper 接 reserve→call→settle，异常/无 usage 必 release，`Dispatcher` 最坏上界先占。**残余边界**：video/stream 不走这个成本门；未知价上界仍是调用方承诺的最坏单次值。
- **MR-01 模型角色独立性**：`perception.primary` 是主感知角色，不是 shadow reviewer；没有任何实际 primary 接线时，不允许给 `review.secondary` 声称独立（`_primary_source_wired=False`，`independence` 还需非空 reasons）。primary enabled 仍 loud 拒绝。默认 off、开启只写 shadow、异常 fail-open 不改 finding；新增 7 条测试。
- **PIPE-01 camera_id 主链验收**：新增 3 条 Flask `create_app + test_client` multipart 集成：同 camera_id 两帧不同 PNG→第2帧 streak2、alert_triggered、/api/alerts 1 条；无 camera_id 仍 upload:<report_id> 独立 scope；不同 camera 不串。**未做真实摄像头/真实 VLM 的 E2E**，视频端仍不消费 camera_id。
- **FB-09 真 Flask 往返**：新增 2 条 `tests/test_p1_fb09_e2e_r896.py`：真实 Flask test_client 全链 + 一条 `make_server(127.0.0.1:0)` + urllib 真 HTTP；opt-in→review-queue→change-type→feedback→preview→draft，fake provider，draft applied=False/pending，草稿前后除临时报告外配置字节不变。**残余**：仍是 fake provider，无真模型网络调用。
- **UI1-02（v2.0 时尚未做；v2.1 §15.5 已补自动清理）**：原审计是 `retention_days` 自动清理旧数据；本轮没有新增自动清理/定时删除 API，保留“如实说明 + 可复制手动清理命令”边界。本轮另实现的是 UI2-09 的“清除已保存 API Key”按钮/接口，不是 UI1-02，不能混称。
- **UI4-18（v2.0 时尚未做；v2.1 §15.5 已回填旧报告/PDF）**：后端 outcome 修正后，历史旧报告/PDF 没回填。
- **真实 E2E（v2.0 时未验；v2.1 §15.5 已验真浏览器、真 VLM baseline、模拟流；真 RTSP 仍未验）**：真 RTSP/HLS 摄像头、真实 VLM 全流程、真浏览器点击、独立测试集/独立金标、证据链外部 witness——均未验。`EA-05` 锚只是同库 anchor，不是第三方时间戳。
- 新接线的更多回归证据：`P2_SERVER_FINAL_INTEGRATIONS_r896.md`（PT-04/PF-06/PF-03/clear-key）、`SERVER_FINAL2_r896.md`（告警验证/CT-01/retention 边界）、`EVIDENCE_AUDIT_r921.md`、`FIX_PF03_FINAL_r896.md`、`FIX_CT01_FINAL_r896.md`、`FIX_FB09_E2E_r896.md`、`FIX_PIPE01_VERIFY_r896.md`、`FIX_MR01_r896.md`。

### 15.4 最终验证与仍不能说的话

- 最终命令：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **4273 passed, 2 skipped, 6 warnings in 165.12s**（`reports/fusion/qa/full_pytest_final_r896.txt`）。这是从 v1.2 的 3736 passed 起的**同一 `tests/` 全量**；此前 4202、4255 是中间快照，不算终态。
- 证据链 12 文件另跑 → **133 passed in 15.31s，0 xfailed**（`reports/fusion/qa/pytest_evidence_after_p2_final12.txt`）。该目录的 2 个历史 xfailed 与 5 个 strict xfail 均已不再存在。
- 代码：**`8101ee2`，154 files, +19457/−2121**；未 push。文档 v2.0 更新另在 docs commit（不复用自己的 hash）；基线 docs commit 为 `fc97d37`。未重启活服务、未删数据。
- **仍然不能说**：不能说“四条硬线都达标/通过验收/没有 bug”；v2.1 已验真浏览器与真 VLM baseline（§15.5）；仍不能说“真实 RTSP 已验证”；不能说“独立测试集准确率”；不能说“所有 P2 都改成 fixed”——准确说是 **334 条全部有处置：305 修、21 前轮已修、8 经核为设计/非缺陷，0 open handoff**。UI1-02/UI4-18 已在 v2.1 §15.5 完成，不能再沿用 v2.0 的未做说法。
- **下一步（v2.1 更新）**：独立金标、真 RTSP、真 VLM 默认全链；UI1-02/UI4-18 已在 §15.5 完成，但不能把这些补做冒充独立验收。

---

### 15.5 v2.1 追加（07:13–07:50）：用户点名的 1–5 项落地 + EA-11

> 用户 07:13 直接指令：“1234，5做不了，模拟一下检查代码别出错”。即做 **1 UI4-18 旧报告/PDF 回填、2 UI1-02 retention 自动清理、3 真浏览器 E2E、4 真 VLM E2E**；真 RTSP 摄像头做不了，就做模拟流并检查代码。**本节覆盖 §15.3/§15.4 中“尚未做”的旧边界；以本节为最新。**

| 项目 | 结果（07:13–07:50） |
|---|---|
| UI4-18 旧报告/PDF 回填 | **已做**。新增 `src/llm_trace_display_r896.py` 纯显示口径，`report_pdf_r875.py` 用同一语义并新增“模型调用状态”块；旧 mock PDF 不再显示误导的“模型调用失败”，mock 改为“模拟调用 N 次（未真实调用）”。实测 8 个旧 `_report.json`：**6 个 mock 回填** `llm_status=skipped_not_enabled` / `llm_attempted=false` / `llm_status_source=backfill_legacy_mock`；**2 个 api 无证据留 unknown，不写字段**。8 个 `.bak` + `UI418_BACKFILL_MANIFEST_r896.json`（sha before/after），二次跑 0 changed；原 findings/verdict/confidence 不变。新 test 10 条，相关 67 + 17 passed。 |
| UI1-02 retention 自动清理 | **已做，默认关闭**。`scripts/retention_cleanup_r896.py`；`retention_auto=false` 默认不删；开启后 server daemon 启动立即 sweep + 默认每 3600s（`SAFETY_RETENTION_INTERVAL_S` 可调），`GET /api/retention/status`、`POST /api/retention/preview`、`POST /api/retention/run`（必须 `{confirm:true}`）；UI 有开关/真实预览/确认执行。只清具有可解析 `report_id` 的超期 `reports/sessions` 子目录和其无引用 uploads；保护 events/ledger 引用、active_paths、git tracked、未知/链接路径；DB/ledger/git 读坏 fail-closed；删除前复核并先原子改名到 `reports/logs/retention_trash_r896`，state/audit 在 logs 永不删。**只在 tmp_path 测试，未对真实数据 apply。** 边界：只清有 report 的 sessions；进程内 daemon，无跨进程 leader lock；停服时只在下次启动先扫一次。新 test 8 passed；相关 25 文件 415 passed。 |
| 真浏览器 E2E | **通过 14/14 checks**。真 Flask 临时 root（mock pipeline） + **真 Edge headless 159.0.4402.55 / CDP**，1440×900：页面 200 → `DOM.setFileInputFiles` 上传 `flammable_01.png` → 点击运行 → `POST /api/analyze` 200 → **821ms** 结果摘要渲染；点 retention 预览 → `POST /api/retention/preview` 200 → **611ms** 真实预览文本（未确认删除）。`pageErrors=consoleErrors=logErrors=0`，7.03s；4 张截图。**是 mock、只桌面视口，未验移动，不是真 VLM。** 可重跑 `scripts/real_browser_e2e_r896.mjs`。 |
| 真 VLM E2E | **成功，1 次真实调用**。用 `.env` 现有 `SAFETY_LLM_*`：模型 **`glm-4v-flash` @ `open.bigmodel.cn`**；`DispatcherLLM`、`mode=api`、`is_simulated=false`；usage 1175+131=1306 tokens；provider latency 2.6986s、pipeline 2.7307s；图 `epa_chemicals_above_utensils.jpg`，结果 1 条 finding `food_or_drink / high / confirmed / 0.5 / 水槽附近`。走真实 `SafetyAnalysisPipeline.analyze(analysis_mode="baseline")` **单发**，为省费/限 1–2 次未走 Flask `/api/analyze` multi_agent；13 项 checks true，key 扫描 leaks=0。**不冒称多 agent 全链。** |
| RTSP 做不了 → 模拟流 | **模拟流 E2E 通过**。本机 ffmpeg 生成 12s 160×120 5fps H.264 MP4，在 127.0.0.1 临时 HTTP 服务提供；真 Flask `create_app` + test_client 的 `/api/stream/start` → 真 cv2 `grab_frames` 解码 → MockLLM 分析。起点 202，**3 帧**，processed/total=3、fps>0、status=done、各帧 simulated 无 error、帧 URL 可回 JPEG；stop 在阻塞 open 阶段 0.25s 触发后 **3 秒内 stopped/phase=done/error=已取消采集**、frames=[]、线程退出。tests `tests/test_sim_stream_e2e_r896.py` 2 passed；相关 4 文件 21 passed。尝试过 `ffmpeg -rtsp_flags listen` 本地 RTSP 但 probe 3 秒超时，所以**只叫模拟流，不叫真 RTSP 已验**。 |
| 额外 EA-11 | r930（05:00）发现的未引用伪造告警：`verify_alert_bindings` 原先只查 ledger 引用的 alert，多出的伪造行被当 trusted。**r931 已修双向**：alerts 未引用行 `alert_unreferenced`，同时 `alert_row_invalid`/`alert_duplicate`；`/api/alerts` 标 `invalid_evidence` / `confirmed=false` / `trusted=verified=false`，`/api/evidence/verify` false。2 xfailed→2 passed；r930 11 文件 141 passed 0 xfailed；证据 12+r930 **135 passed**。 |

**最新验证**：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **4293 passed, 2 skipped, 6 warnings in 174.90s**（`full_pytest_final_after_ea11_r896.txt`，EA-11 修后最终）。证据链 135 passed、0 xfailed。代码提交 **`dab1725`**（`r896 follow-up: UI1-02 retention, UI4-18 backfill, real browser/VLM E2E, sim stream, EA-11`；16 files, +2168/−58），文档另 docs commit；未 push。较 v2.0 的 4273 增加 20 条新 test。

**仍然不能说的话 / 未做边界**：无独立金标/独立测试集，准确率仍是约 62%、**NO-GO**；真 RTSP/HLS 摄像头、长时间流、断流重连未验；真 VLM 只验 baseline 单发，不是默认 multi_agent Flask 全链；真浏览器只 1440×900、mock 模型；retention 默认关、只在临时目录测试、无跨进程 leader lock；UI4-18 的 2 个旧 api 报告无证据仍 unknown；旧 `_report.md` 历史归档未重写；EA-05 锚是同库 anchor 不是外部 witness；本地高权限攻击者不在证据 witness 范围。不能称“四条硬线达标/通过独立验收/无 bug”。

**本轮产物**：`FIX_UI418_BACKFILL_FINAL_r896.md`、`FIX_UI102_RETENTION_FINAL_r896.md`、`REAL_BROWSER_E2E_r896.md/.json/_raw.txt` + 4 张截图、`REAL_VLM_E2E_r896.md/.json/_stdout.txt` + 真报告、`SIM_RTSP_E2E_r896.md/.txt`、`EVIDENCE_AUDIT_r931.md` / `audit_r931.*`、`full_pytest_final_after_ea11_r896.txt`。

---

### 15.6 v2.2 追加（07:55–08:10）：真 RTSP 协议实测 + VLM 默认全链

> 用户 07:55 追加：“RTSP 和 VLM 能测一下吗？顺便测一下吧”。v2.1 §15.5 的“真 RTSP 未验 / VLM 只验 baseline 单发”是当时时点；本节是更新。已 push 的 `f6064d8` 是 v2.1；本节随新 commit 再 push。

- **RTSP：本地 RTSP 协议实测通过（非真摄像头）**。本机已有 **MediaMTX v1.11.3** 在 `127.0.0.1` 随机端口启动，ffmpeg 7.1 用 `lavfi testsrc2` 实时生成 160×120 @5fps H.264（zerolatency）并以 TCP 推到 `rtsp://127.0.0.1:<port>/live`；MediaMTX API 确认 `rtspSession/ready=true/H264`。仓库真 `stream_ingest_r876.probe` → `reachable=true, frame_read=true, 160x120, fps=5.0, codec=h264, backend=cv2`；真 `grab_frames(n=3)` 解出 3 帧（时间戳 1.0/2.0/3.0s，各约 6.5KB）。真 Flask `create_app` + test_client `/api/stream/start`→`/api/stream/jobs/<id>`（MockLLM，无外网）`status=done`，3 帧 simulated 无 error，frame_url 返回 JPEG，线程退出。`max_frames=12` 的 capturing 阶段调 `/stop`：**0.26s** 后 `stopped/phase=done`，`error=已取消采集`，frames=[]，线程退出。
  - **1FPS 口径注意**：`progress.fps=0.506`，`meta.meets_1fps=false`——帧间隔是 1s，但 elapsed 5.93s 从 start 起算包含 RTSP 建连/首帧启动开销，现口径 `len(frames)/wall_s` 不满足 1FPS，如实记录，不改口径。**不是真摄像头**；不验鉴权、公网抖动、防火墙、长时间稳定；test `tests/test_real_rtsp_e2e_r896.py` 1 passed in 25.49s；报告 `REAL_RTSP_E2E_r896.md` + 原始 log。
- **VLM：真实默认 `/api/analyze` 全链成功（5 次真实调用，自然跑完）**。`create_app(ROOT).test_client()` 真 multipart `POST /api/analyze`（默认 multi_agent + combined_precheck，`mock=false`），同一 `.env` provider **glm-4v-flash @ open.bigmodel.cn**，`DispatcherLLM`，`mode=api`、`is_simulated=false`，**5 次真 analyze_images 全部成功**（lab_inventory / perception_combined / perception_obstruction / perception_combined_followup / perception_confidence_repair），`model_calls=5`、`fallback_used=false`、`failed_calls=0`、`analysis_errors=[]`、HTTP 200。usage **11,524 prompt + 1,547 completion = 13,071 tokens**，5 次总 35.806s，HTTP 墙钟 **36.3926s**；5 条 findings 均 `uncertain`（4 个 reagent_management 标签不确定 + 1 spill_or_obstruction 障碍物；未有人工 gold，不作准确率结论）。本地估算 `est_cost_usd=0.0`，不是 provider 账单。此前 4-call 硬帽的 `FULLCHAIN_r896` 是 partial_budget_capped，已被 `FULLCHAIN2_r896` 的 success 覆盖并保留旧证据。21 项 checks 全 true，key 泄漏扫描 0。
  - 该 fullchain 与之前 baseline（1 次调用得到 food_or_drink high confirmed）**方向不同**：只说明默认多 agent/结构化预检/规则真运行成功且成本/时延更高，不是准确率结论。没有用 mock/无法核验为替代。
- **证据复核**：r940 独立复验 r931 EA-11 已修（未引用伪造行 `alert_unreferenced` invalid；r921 的已引用篡改仍拒），OWN evidence_audit 5 文件 **33 passed, 0 xfailed**；EA-01..EA-11 全部 PASS；相关 141 passed。`EVIDENCE_AUDIT_r940.md`。

**版本边界**：本地 RTSP server 是真实 RTSP 协议，但不是真实监控摄像头；VLM 默认全链为 Flask test_client 同进程 HTTP，不是独立监听端口；仍然无独立金标/准确率验收，无长时流/断网重连/鉴权，不能称四条硬线达标。**最终全量（含新增 RTSP 测试）`4294 passed, 2 skipped, 6 warnings in 193.58s`**（`full_pytest_final_v22_r896.txt`）。证据 r940 独立复核 EA-11 通过：OWN evidence_audit 5 文件 33 passed / 0 xfailed，相关回归 141 passed。代码基线 `dab1725` + 本轮 RTSP test commit。

---

## 15.7 v2.3 增补：R2–R8 重审与修复（2026-12-22 下午）

v2.2（ca4d603，4294 passed）之后，按用户要求「修完再查直到连续两遍找不到 bug」又做了 7 轮**独立逐行复审**
（R2→R8）：复审员只读、逐 hunk 找新 bug 并给复现探针 → 修复 → 全量回归 → 下一轮复审修复 diff。
每轮发现与结算在 `reports/fusion/qa/reaudit2..8/`（报告 + `R?_CLOSURE_r896.md`）。

### 15.7.1 轮次与条数

| 轮 | 对象 | 新增 | 修复 |
|---|---|---:|---:|
| R2 | server（4 段）/ UI（4 段）/ src 12 分区 | P1 18 / P2 83 / P3 25 | P1 全部 + 绝大多数 P2 |
| R3 | 补审 llm / fusion / reporting + facts / feedback / experience（29245 行） | 48（P2 25 / P3 23） | P2 25 + 1 P3 |
| R4 | 复审 R3 修复 | 15（P2 9 / P3 6） | 14 |
| R5 | 复审 R4 修复 | 9（P2 3 / P3 6） | 7 |
| R6 | 复审 R5 修复 | 7（P2 3 / P3 4） | 5 |
| R7 | 复审 R6 修复 + R2 遗留 P2 | 14（P2 6 / P3 8） | P2 6 + 1 P3 |
| R8 | 复审 R7 修复 | 8（P1 1 / P2 4 / P3 3） | P1 1 + P2 3 |
| R9 | 复审「全部修好」批次（遗留 + R3 22 P3 + R2-UI4-04） | 17（P2 4 / P3 13） | P2 4 + P3 6 |
| R10 | 复审 R9 修复 | 7（P2 3 / P3 4） | 全部 7 条 |
| R11 | **第二遍全面复审**：server 全文 / ui 全文 / src core 12 文件 / src eval-lab 20 文件 | 22（P2 11 / P3 11） | 全部 22 条 |
| R12 | 闭环复核 R11 修复（core / eval / srv+gui） | 10（P2 3 / P3 7） | 全部 10 条 |
| R13 | 闭环复核 R12 修复 | 2（P3 2） | 全部 2 条 |
| R14 | 闭环复核 R13 + fresh-eyes（eval + scan） | 6（P2 2 / P3 4） | 全部 6 条 |
| R15 | 闭环复核 R14 修复 | 4（P2 3 / P3 1） | 全部 4 条；另 1 条（R13-EVAL-01 误杀）记为保守取舍（wontfix） |
| R16 | 闭环复核 R15 修复 | 4（P2 2 / P3 2） | 全部 4 条 |
| R17 | 闭环复核 R16 修复 | **0 新条目**；2 条同处 P3 残余（R17-01/02）已修 | R16 四条闭合，残余已修 |
| R18 | 闭环复核 R17 残余 | **0 新编号**；1 条 O-1（P3，R17-01 修复引入）已修 | R17-01/02 闭合=真 |

R3 起补上了此前限流未读的 src-llm / src-fusion / src-reporting 三个分区。R3 之后无 P0。

### 15.7.2 修了什么（按主题）

- **安全/隐私**：远程 `http://` 会明文发 Key/图片 → settings、server、model_roles、registry（api/local_endpoint）、
  env 覆盖、build_vision_llm、backend_from_llm_settings 全部拒绝（回环与 SAFETY_ALLOW_PRIVATE_LLM=1 仍可）；
  URL 打码（query token、密码含 `/?#`、数字端口畸形 URL、query/fragment 的 `@` 畸形串，宁可多打码）；
  设置测试重定向泄漏、retention 预览 token、evidence 锁序与事务、guard 表外 flags、gateway/adapter fail-closed。
- **正确性/数据**：calibration 空报告 P(风险)=0、RISK_TYPES 补 2 类、load_bench 顶层 list、pilot 实测 token 预估
  （库 + CLI）、external_agreement 非有限 κ 写 null + `degenerate_kappa`、judge 逐 claim、guard needs_human
  不被规则升级、withdrawn case 不进反馈、undo 级联撤回、注入样本隔离、temporal 状态优先、inventory 证据去文件名、
  judge abstain、claim 未解析→人审、local_only host 校验、rules 的 OCR/距离/年龄/PPE 边界、纠错记录三字段
  （sample_id/report_id/frame）、focused storage 置信度+证据门 + isfinite、chemical_phase 全局贪心、
  lab_items reagent bottle、knowledge_base external_labels 进 sources。
- **并发/停止/资源**：streaming close 不再被满队列+sink 阻塞、迭代源 stop 可打断、JobRuntime stop 可打断阻塞
  reader、成本护栏移到 next() 前、orchestrator 幂等缓存不再逐出、checkpoint 只存 queue 长度（O(n)）、
  knowledge_base 跨进程文件锁（thread-local 可重入、build() 自身拿锁、无锁前写字节）、stream/job 的
  credit 信号量零预取 feeder、runtime `_checkout` 重算 LLM 配置摘要、risk_forecast 原子写 + replace 重试。
- **UI**：duty 告警改读 SQL 端点、retention 预览失效/409、prefsDirty、settings/inventory 迟到 GET 保护、
  clear-key 刷新状态、bbox 批准失败不清卡、pending YOLO 纠错多条可逐条批准。

### 15.7.3 验证

- 全量：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **4397 passed / 2 skipped**
  （`full_pytest_r6_after_fixes.txt`、`full_pytest_r7_after_fixes.txt`、`full_pytest_r8_after_fixes.txt`）；
  基线 ca4d603 为 4294 passed。
- 每轮修复都配回归测试（`tests/test_r2_*`、`tests/test_r3_*`、`tests/test_r4_*` 等）；复审报告含行号/复现/修法。
- 逐轮探针：`reports/fusion/qa/reaudit2..8/probes/`。

### 15.7.4 「全部修好」批次与 R9

- 用户要求「给我全部修好」后（提交 09f3167）：R8/R7/R6/R5/R4 遗留 + R3 的 22 条 P3 + R2-UI4-04 全部修掉
  （新增 src/url_safety.py 统一本机 http 名单；懒快照 _QueueSnapshot 让 human_review_queue 快照 O(1) 构造）。
- R9 复审该批次（3 位复审员）又发现 17 条（P2 4 / P3 13）：已修 P2 4 + P3 6（见 `reaudit9/R9_CLOSURE_r896.md`）。
- 截至 R9 仍未闭合：
  - R9-A-06 chemical_phase 的 Kuhn 只最大基数、不最大分数；
  - R9-B-02..06 逃生门/locality 分类在 profile/gateway/dispatcher 未完全统一（P3）；
  - R6-B-02 合法 URL 带 @ 被过度打码（防泄密的取舍）；
  - R2F-01 wontfix（既有契约锁定）。
- R10 复审 R9 修复：7 条（P2 3 / P3 4）已全修（`reaudit10/R10_CLOSURE_r896.md`）。
- **R11 第二遍全面复审**（2026-12-22 晚，4 路独立复审：server 8057 行、ui 7458 行、src core 12 文件、
  src eval-lab 20 文件，全量读源码 + 可执行探针）：22 条（P2 11 / P3 11）已全修
  （`reaudit11/R11_CLOSURE_r896.md`）。主要：job_timeout_s=None stop 挂死、CallBudget 预留按 FIFO
  串单（并发超预算）、PPE 豁免被并发 sync_reports 写回残留事件、benchmark history 并发 append 丢行、
  用途 checkbox 两套 DOM 丢更新、偏好在途 GET 覆盖输入、改判类经验教训语义写反、
  嵌套 total-only 成本低估、alert digest 任一匹配即过、rule_status 被向上改。
- **R12–R15 闭环轮**：R12 10 条、R13 2 条、R14 6 条、R15 4 条，全部修复；条数在 R11 后再无 P0/P1，
  最后两轮只剩 P2/P3（多在「否定/后置否定」启发式的边界来回）。R15 起把后置否定豁免**整段移除**（保守启发式，
  宁可误杀安全元陈述也不放行削弱指令）→ R13-EVAL-01 误杀作为 wontfix 取舍记录。
- 连续两轮零新增仍未达成：R6/R7/R8/R9/R10/R11/R12/R13/R14/R15 都还有新发现（R13/R15 已是单数 P3/P2 级）。
  见 `reaudit12/`~`reaudit17/` 的 CLOSURE 报告。
- **R17 首次「0 新条目」**（只剩 2 条同处的 P3 残余并已修）；全量 4397 passed / 2 skipped。

### 15.7.5 说明文档

`reports/fusion/qa/REAUDIT_R2_R6_说明_r896.md`（含 R7/R8/R9/R10/R11 更新）。

### 15.7.6 R10–R15 全量验证

- R10 修复后：`full_pytest_r10_after_fixes.txt` → **4397 passed / 2 skipped**。
- R11 修复后：`full_pytest_r11_after_fixes.txt` → **4397 passed / 2 skipped**（R11-CORE-05 改为
  未知长度到 max_frames 时 `completed=False`、`truncated` 仍 False，与既有 RT-05 契约一致）。
- R12 / R13 / R14 / R15 / R16 / R17 修复后：`full_pytest_r12|r13|r14|r15|r16|r17_after_fixes.txt` → 均 **4397 passed / 2 skipped**。
  R13 还修了一个既有 flake：`test_integration_r876_sample_frames_with_r880_dispatcher_adapter`
  用 `_ScriptedBackend`（按调用序号回放）配 workers=4，帧-脚本对应不确定 → 改 workers=1。

### 15.8 最新 Token / 子智能体快照（2026-12-22 20:57，R17 + GUI 实测后）

同一口径（`retro_tokens_scan.py` → `retro_verify.py` → `retro_scan2.py` → `retro_agg2.py`，快照 20:57:18–20:57:21）：

| 指标 | 00:14 | 19:44 | 20:43 | **20:57（最新）** |
|---|---:|---:|---:|---:|
| 扫描会话文件 | 987 | 1,093 | 1,098 | 1,098 |
| 相关会话 | 881（主 12 + 子 869） | 987（12 + 975） | 992（12 + 980） | **992（12 + 980）** |
| 去重后 assistant 消息 | 59,748 | 75,663 | 76,178 | **76,242** |
| inputTokens | 322,424,091 | 409,323,180 | 410,604,917 | **410,885,987** |
| cacheReadTokens | 14,666,997,382 | 18,572,384,817 | 18,682,266,545 | **18,696,289,457** |
| outputTokens | 48,143,269 | 57,752,337 | 58,133,696 | **58,185,969** |
| **totalTokens** | **15,037,564,742** | **19,039,460,334** | **19,151,005,158** | **19,165,361,413** |

- 20:43→20:57 增量：+14,356,255 tokens（+64 条 assistant 消息，会话数未变：R18 GUI 实测收尾 + 报告）。
- **本对话**（`session-5da7f421…`，12-21 21:12 起）累计：assistant 2,344 条，
  input 7,048,707 + cacheRead 759,665,154 + output 1,298,721 = **768,012,582** tokens；
  直接子智能体 146 个（含后代 149）。
- 最大消息时间 20:57:02；之后仍在增长。§8 的 00:14 数字保留为历史快照，不再是最新值。

### 15.9 GUI 空白客户端 + 真人输入 + 真实 API Key E2E（r897，2026-12-22 20:48–20:51）

- 环境：临时项目副本 + 真 Flask；**全新 mkdtemp Edge profile**（导航前 cookies 0，加载后 localStorage []、
  sessionStorage 0）；`.env` 0 字节，副本配置 key 全清空；真实 Key 只从 Windows User 级
  `COMMANDCODE_API_KEY` 读入内存。
- **全部交互为 CDP Input**：11 次 `Input.dispatchMouseEvent` + 5 次 `Input.dispatchKeyEvent`/`Input.insertText`；
  上传用 fileChooser 拦截 + 鼠标点上传区。脚本无 `.click()`/`.value=`/`dispatchEvent`。
- 流程：模型设置 → 添加模型（预设 CommandCode，deepseek/deepseek-v4.1-flash）→ 填 Key → 保存并测试
  （POST /api/profiles 201；test 200，1937 ms）→ 场景分析 → 上传 `risk_104.jpg` → 运行。
- 结果：**39/39 断言通过，12 张截图，page/console/log error 均 0**；`POST /api/analyze` 200，`mode=api`，
  `analysis_failed=false`，**11 findings（2 high）**；`routing.model_used=deepseek/deepseek-v4.1-flash`，
  **3 次模型调用，10,024 prompt + 13,290 completion = 23,314 tokens**（est $0.0126368），点运行到结果 DOM 101.0 s。
- 报告：`GUI_HUMAN_E2E_r897.md` / `.json`，脚本 `scripts/gui_human_e2e_r897.mjs`。
- **未修观察（P3 UX）**：真分析成功后顶栏 pill 仍显示「模拟模式」（/api/status 的 describe_backend 仍读旧单模型配置），
  且「思考过程」1b 把风险分析 Agent 标成 `演示：未调用真实模型；policy_disabled`；与 routing/usage/cost 证据矛盾。
  已记入 GUI 报告 §5。**r898 已修**：`/api/status` 在 legacy 无 key 但 risk 档案可用时改报 api（source llm_profile），
  `loadProfiles()` 后 `refreshEnvStatus()` 刷新顶栏；`traceLlmStatusText` 对 `policy_disabled` 不再称「演示」。

## 附录 A：r896 审计 430 条完整名录

> 说明：本附录由原 H 稿 `RETRO_APPENDIX_FINDINGS_TABLE_r896.md` 全文并入，仅调整标题层级与附录称法；小节编号 A.x 对应原 H.x，便于与底稿对照。

- 项目：`lab-safety-agent v0.1`（项目根）。
- 整理日期：2026-12-22（Asia/Shanghai）。性质：只读汇总附录，不改代码、不 commit。
- 主数据源：[CODE_AUDIT_r896_MASTER.md](CODE_AUDIT_r896_MASTER.md) 与 28 路 `code_audit_r896_*.json`（同目录 `*.md` 为各路报告）。
- 机器可读版：[RETRO_APPENDIX_FINDINGS_TABLE_r896.json](RETRO_APPENDIX_FINDINGS_TABLE_r896.json)（430 条完整标题、位置、状态、类型、审计路，P0 另带一句根因）。

### A.0 口径与读表说明

1. **覆盖范围**：28 路（第一波 22 + 第三波 6）代码审计，快照约 73,800 行（`src`/`server`/`ui`；tests 未逐行审）。审查日期 2026-12-21 22:00–23:05；本附录只汇总发现，不是独立验收，也不是安全认证。
2. **行数与状态口径**：原始发现 **430 条 = P0 5 + P1 91 + P2 334**。P0 **5/5 已修**；P1 **91/91 原始 ID 已修**（含 4 组重复，去重后 **87/87 独立 P1**）；P2 **334 条多数未逐项动，只有部分随修复批次顺带**，本附录不逐条断言其已修。
3. **去重**：430 条原始 ID 互不相同；其中 4 对 P1 是**不同 ID 指向同一问题**，去重后独立问题 426 条。`dup` 行只参与原始 91 的计数，不重复计入独立 87。
4. **行号是快照**：表中位置全部是**修复前快照行号**，修复后行号已经漂移；定位请以 ID、完整标题和原报告为准，不要把行号当作当前源码位置。P2 原条目仍是当时的审查结论，本次未逐条重新核验。
5. **类型字段**：取自各路 JSON 的 `category` 或 `type`（model / profiles / video 用 `type`）；等级取 `priority` / `severity` / `level`（w3_eval 用 `level`）。
6. **UX 复审边界**：`UX_REAUDIT_r894.md` 另有 14 条（P0=0 / P1=6 / P2=8），**不在 430 条内**；6 个 UX P1 全部已修（UX-01/02/03、UX-04/06、UX-05=UI4-18），其中 UX-04/05/06 与 UI4-17/18/19 重叠。本附录只在边界说明提及，不纳入统计。
7. **脱敏**：本附录只保留 ID、标题、快照位置、状态与 P0 根因，不转录证据中的密钥值或本机复现数据；完整证据原文见各路 JSON/MD。表内标题超长时按上限截断并以 `…` 标记，完整原文在 JSON。
8. **一致性校验（生成时）**：28 个 JSON 的 `findings` 合计 430 条；逐路条数与 MASTER §6 清点完全一致；`by_level` 合计 5/91/334；`by_type` 合计 430；原始 ID 唯一 430 个。

### A.1 汇总统计

#### A.1.1 按等级

| 等级 | 条数 | 占原始行 | 状态（MASTER 口径） |
|---|---:|---:|---|
| P0 | 5 | 1.2% | ✅ 5/5 已修 |
| P1 | 91 | 21.2% | ✅ 91/91 原始 ID 已修；去重后 87/87 独立 |
| P2 | 334 | 77.7% | 多数未逐项动，只有部分顺带；未逐条核验，不标已修 |
| **合计** | **430** | **100.0%** | 去重后独立问题 426 条（P0 5 + P1 87 + P2 334） |

#### A.1.2 按类型 × 等级

| 类型 | P0 | P1 | P2 | 合计 |
|---|---:|---:|---:|---:|
| BUG | 3 | 60 | 224 | 287 |
| DESIGN | 0 | 13 | 62 | 75 |
| MISSING | 0 | 10 | 27 | 37 |
| SECURITY | 2 | 8 | 21 | 31 |
| **合计** | **5** | **91** | **334** | **430** |

> 类型是各路审计的原始归类（BUG / DESIGN / MISSING / SECURITY），未由本附录重新判级。

#### A.1.3 按审计路（28 路）

| # | 审计路 | 覆盖主题（整理者标注，便于检索） | 报告 | P0 | P1 | P2 | 合计 |
|---:|---|---|---|---:|---:|---:|---:|
| 1 | `agents` | 规则/复核 Agent（agents.py） | [agents.md](code_audit_r896_agents.md) | 1 | 5 | 5 | 11 |
| 2 | `bench` | 成本预算 / benchmark | [bench.md](code_audit_r896_bench.md) | 0 | 1 | 17 | 18 |
| 3 | `evidence` | 扩展危害 gate / facts 证据适配 | [evidence.md](code_audit_r896_evidence.md) | 0 | 3 | 12 | 15 |
| 4 | `feedback` | 反馈调优 / 自进化 | [feedback.md](code_audit_r896_feedback.md) | 0 | 4 | 8 | 12 |
| 5 | `fusion` | 时序 / 跟踪融合（twin） | [fusion.md](code_audit_r896_fusion.md) | 0 | 3 | 13 | 16 |
| 6 | `llm` | LLM 调度 / 解析 / 提示模板 | [llm.md](code_audit_r896_llm.md) | 0 | 5 | 9 | 14 |
| 7 | `model` | 模型调度器（dispatcher） | [model.md](code_audit_r896_model.md) | 0 | 2 | 16 | 18 |
| 8 | `pipeline` | 主流水线 / 时域融合 | [pipeline.md](code_audit_r896_pipeline.md) | 0 | 3 | 9 | 12 |
| 9 | `prefs` | 偏好 / 通知 / 事件 | [prefs.md](code_audit_r896_prefs.md) | 0 | 2 | 12 | 14 |
| 10 | `profiles` | 模型档案 / 密钥 / URL | [profiles.md](code_audit_r896_profiles.md) | 0 | 3 | 7 | 10 |
| 11 | `review` | 复核 / 编排（review） | [review.md](code_audit_r896_review.md) | 0 | 2 | 11 | 13 |
| 12 | `rules` | 风险规则 / 策略 gate | [rules.md](code_audit_r896_rules.md) | 0 | 4 | 11 | 15 |
| 13 | `runtime` | 作业运行时 / 流式慢任务 | [runtime.md](code_audit_r896_runtime.md) | 0 | 4 | 11 | 15 |
| 14 | `server1` | 服务端 API 1 | [server1.md](code_audit_r896_server1.md) | 0 | 0 | 7 | 7 |
| 15 | `server2` | 服务端 API 2 / 模板 / registry | [server2.md](code_audit_r896_server2.md) | 0 | 1 | 12 | 13 |
| 16 | `server3` | 服务端 API 3 / 版本 / 登记表 | [server3.md](code_audit_r896_server3.md) | 0 | 2 | 8 | 10 |
| 17 | `server4` | 服务端 API 4 / 记录 / benchmark | [server4.md](code_audit_r896_server4.md) | 1 | 1 | 14 | 16 |
| 18 | `ui1` | UI 1 / 首屏、设置与豁免 | [ui1.md](code_audit_r896_ui1.md) | 0 | 2 | 15 | 17 |
| 19 | `ui2` | UI 2 / 总览、模型面板与版本 | [ui2.md](code_audit_r896_ui2.md) | 0 | 1 | 10 | 11 |
| 20 | `ui3` | UI 3 / 上传、分析与 bbox | [ui3.md](code_audit_r896_ui3.md) | 0 | 3 | 14 | 17 |
| 21 | `ui4` | UI 4 / 结果、记录与轮询 | [ui4.md](code_audit_r896_ui4.md) | 0 | 6 | 17 | 23 |
| 22 | `video` | 视频 / 监控流 | [video.md](code_audit_r896_video.md) | 0 | 1 | 18 | 19 |
| 23 | `w3_bridge` | 持续学习 / YOLO 导出 | [w3_bridge.md](code_audit_r896_w3_bridge.md) | 0 | 1 | 15 | 16 |
| 24 | `w3_eval` | 校准 / 评测 / 一致性 / 置信门 | [w3_eval.md](code_audit_r896_w3_eval.md) | 0 | 10 | 18 | 28 |
| 25 | `w3_exp` | 经验数据集 / few-shot / 消融 | [w3_exp.md](code_audit_r896_w3_exp.md) | 1 | 4 | 7 | 12 |
| 26 | `w3_lab` | 试剂 / 实验室物品 / PPE | [w3_lab.md](code_audit_r896_w3_lab.md) | 2 | 8 | 9 | 19 |
| 27 | `w3_misc` | 区域 / 证据规则 / 登记表 | [w3_misc.md](code_audit_r896_w3_misc.md) | 0 | 4 | 17 | 21 |
| 28 | `w3_shadow` | 影子账本 / 传感器融合 / 预测 | [w3_shadow.md](code_audit_r896_w3_shadow.md) | 0 | 6 | 12 | 18 |
| | **合计** | 28 路 | | **5** | **91** | **334** | **430** |

#### A.1.4 P1 的 4 组重复对（91 → 87）

| 保留主条目 | 标 `dup` 的条目 | 所在审计路（主 / dup） | 同一问题摘要 |
|---|---|---|---|
| `PT-01` | `S2-01` | `llm` / `server2` | 新建同名用户模板静默覆盖旧模板，界面只提示已保存 |
| `R896-POLICY-01` | `A-05` | `rules` / `agents` | 41 个可调政策参数中 26 个 gate 根本不读 |
| `R896-POLICY-02` | `A-06` | `rules` / `agents` | 政策把 `risk` 当合法值，gate 却把非 `human_review` 一律映射 suppressed |
| `LLM-01` | `PIPE-03` | `llm` / `pipeline` | Pipeline 复用后 routing/usage 实例累计，串入下一份报告 |

> 去重算式：91 − 4 = **87** 独立 P1；与 MASTER 口径一致（第一波 54 + 第三波 33 = 87）。

### A.2 P0 全部 5 条（✅ 5/5 已修）

| # | ID | 标题 | 位置（快照，修复前） | 状态 | 一句根因 |
|---:|---|---|---|---|---|
| 1 | `R896-S4-01` | 分析记录详情把 record_id 当文件路径，任意 .json 可读（含配置里的 API Key） | app/server.py:5723-5736 (根因 src/report_pdf_r875.py:1422-1431) | ✅ 已修 | `record_id` 经 `&lt;path:record_id&gt;` 直接进入 `load_analysis_record`，`suffix=='.json' and is_file()` 即可当记录路径读取，未限制在报告目录内、未做 ID 合法性校验，任意本机 `.json`（含带 `api_key` 的配置）可被读出。 |
| 2 | `A-01` | combined_precheck 的 crop 工具复检直接重建 facts，已确认风险可被静默清空 | src/agents.py:1066-1080（核心 1075-1078） | ✅ 已修 | combined_precheck 的 crop 复检分支在第二轮 `_inspect_once` 后直接 `_facts_from_result` 重建 facts，没有像其它补检分支那样先 `_merge_precheck_results`，把首轮已 confirmed 的 ppe_missing 等事实覆盖清空。 |
| 3 | `W3-EXP-01` | record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json | src/experience_dataset.py:808-840（对照 build():718-719；唯一调用 check_no_leakage 处） | ✅ 已修 | `record_correction()` 在 `build_experience()` 后直接写 `experience.json`，没有像 `build()` 那样调用 `check_no_leakage` 或做 test_ids 过滤，人工纠错一条 test 图即可把 test 样本 id 与标签关系写进经验包。 |
| 4 | `W3-LAB-01` | 中文别名按子串命中：无水硫酸铜被确认成硫酸，丙酮酸被确认成丙酮，乙醇胺被确认成乙醇 | src/lab_items.py:75-77, 480-482, 514-517 | ✅ 已修 | 中文别名走 `alias in text` 子串匹配、`_canonical_reagent` 也用 `alias in name` 兜底，没有词界/整名约束，短别名命中更长的另一化学名（无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇）。 |
| 5 | `W3-LAB-02` | VLM 自报名 + 任意一个含「瓶」的证据 + 库存名命中就确认试剂，且把 label_text 伪造成库存名 | src/lab_items.py:60-66, 590-607 | ✅ 已修 | VLM 试剂分支只要自报名命中库存、证据出现任意『瓶/容器』等泛词且 `label_text` 为空，就把 source 置为 inventory 并回填库存名；没有独立 OCR 标签或人工确认，`_reagent_observation_visible` 的门槛被泛词绕过。 |

> P0 修复证据索引（详见 MASTER §1、§3）：`R896-S4-01` → `SECURITY_FIX_S4-01_r896.md`（43 passed）；`A-01` → `FIX_A_AGENTS_r896.md`（821 passed）；`W3-EXP-01` → `FIX_W3_EXP_r896.md`（新 6 passed，相关 54 passed）；`W3-LAB-01/02` → `FIX_W3_LAB_P0_r896.md`（新 20 回归，相关 334 passed）。这些数字仅转述 MASTER，不是本附录重跑。

### A.3 P1 全部 91 条（按审计路分组）

> 状态列：`✅ 已修` 或 `dup → 主条目`（共 4 条 dup）。91 条原始 ID 全部有修复记录；去重后独立 87 条。标题上限 100 字，超出截为 99 字 + `…`；完整标题见配对 JSON。位置仍为修复前快照行号。

#### A.3.1 agents｜规则/复核 Agent（agents.py）（P1 5 条，其中 dup 2）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `A-02` | 规则已 rejected 的项被复核 Agent 当成“新的驳回冲突”，默认路径也会写 needs_human_review | src/agents.py:1879-1887（v == 'rejected' 分支）, 1948-1950（_fallback_verdict） | ✅ 已修 |
| `A-03` | 任意 truthy 补漏结果都会把 reagent_rechecked 置真，标签区域不可见也能 confirmed | src/agents.py:1044-1048, 1092-1096, 478；下游 src/risk_rules.py:1758, 1799-1801 | ✅ 已修 |
| `A-04` | 复核/分析的 LLM severity 无白名单：任意字符串落地，非字符串可抛 TypeError 崩溃 | src/agents.py:1899-1901, 1762-1763, 1532-1555 | ✅ 已修 |
| `A-05` | 政策“全部可调”名不副实：41 个 params 中 26 个判定参数 gate 根本没读 | src/risk_policy_gate.py:85-268；src/risk_policy_profile.py:257-313；config/risk_policy_r746.json:14,20 | dup → R896-POLICY-01 |
| `A-06` | 政策把 risk 当合法值，gate 却把除 human_review 外的所有值映射成 suppressed | src/risk_policy_gate.py:128-130, 203-205, 219-222；src/risk_policy_profile.py:82 | dup → R896-POLICY-02 |

#### A.3.2 bench｜成本预算 / benchmark（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `CT-01` | max_cost_usd_per_execution 没有消费者，预算门实际不存在 | src/cost_tracker_r885.py:4,562-619; app/server.py:4952; ui/index.html:4860 | ✅ 已修 |

#### A.3.3 evidence｜扩展危害 gate / facts 证据适配（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-EV-01` | 扩展危害 gate：任一 hazard 字段 false 即 suppressed，其余 hazard 字段未观察也被判「无危害」 | src/extended_hazard_policy.py:813-815（missing_fields 构造 :737-740） | ✅ 已修 |
| `R896-EV-04` | facts_v2_guard：没有任何 flags/label/evidence 的裸对象也判 ok、needs_human=false；gateway 把它当「强候选」送 rule_reentry | src/facts_v2_guard.py:133-151,280-282；src/fact_candidate_gateway.py:142-184 | ✅ 已修 |
| `R896-EV-09` | facts_v2_rule_adapter 只会映射 items+reagent_checks：ppe_missing/flammable_near_heat/packaging_damage/co… | src/facts_v2_rule_adapter.py:158-197（只构造 items 行 :158-167 与 reagent_checks 行 :181-191） | ✅ 已修 |

#### A.3.4 feedback｜反馈调优 / 自进化（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `FB-01` | 示例块把 auto_case 自动回路案例写成「来自你的复核反馈」，并去掉 origin/human_reviewed | src/feedback_tuning_r891.py:1080-1088,1136-1166,120,2041 | ✅ 已修 |
| `FB-02` | accuracy_optin 的「仅本机、不上传」同意被当作 feedback_tuning/外部模型调用同意 | src/feedback_tuning_r891.py:1921-1945,86,1996; ui/index.html:1451 | ✅ 已修 |
| `FB-03` | 回滚先还原规则库快照、后校验闸门：失败的回滚也把规则库改成了旧版 | src/self_evolution.py:1094-1102（校验 888-902） | ✅ 已修 |
| `FB-09` | feedback_tuning 全模块未接 UI/API/运行入口，用户实际用不到 | app/server.py（无引用）; src/feedback_tuning_r891.py:2117-2120,2180-2188:app/server.py:56-70 只 import self_evolution；grep feedback_tuning_r891 在 app/server.py 与 ui/index.html 均 0；CLI 注释 'AI is not wired yet'，run 固定 llm_call=None, write=False。 | ✅ 已修 |

#### A.3.5 fusion｜时序 / 跟踪融合（twin）（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `TW-01` | 仿真窗口内未触发被写成「避免了触发」，本质是延迟被误报为消除 | src/twin.py:1071,1080-1081; src/twin.py:1108-1126 | ✅ 已修 |
| `TW-02` | _suggest_barrier 把第一个人的位置和半径最大的另一个危险源的中点当隔离栏位置 | src/twin.py:1027-1040 | ✅ 已修 |
| `TR-01` | restricted_area_entry 只在进入区域首帧判定；首帧 conf 低于规则阈值或 min_duration&gt;0 后永不补发 | src/tracking.py:813-826,844-858 | ✅ 已修 |

#### A.3.6 llm｜LLM 调度 / 解析 / 提示模板（P1 5 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `LLM-01` | 同一 Pipeline 复用后 routing/usage 全量累积，历史调用混入本次报告并重复记账 | src/dispatcher_llm_r884.py:464-570; src/pipeline.py:225-241; src/runtime.py:101-176 | ✅ 已修 |
| `LLM-02` | extract_json 有多个围栏块时返回第一个而非文档承诺的最后一个 | src/llm.py:325-343（docstring 329-330；实现 335-337） | ✅ 已修 |
| `LLM-03` | 多图直连绕过 local_only 隐私策略，仍用 settings 的云端模型 | src/dispatcher_llm_r884.py:644-698（分流 692-698，直连 644-659，_build_direct_client 628-642）；交叉 src/agents.py:1216-1231,752-757；src/model_dispatcher_r880.py:808-809 | ✅ 已修 |
| `LLM-04` | 非法 SAFETY_MODEL_DISPATCH_POLICY 静默回退 auto（云端优先） | src/dispatcher_llm_r884.py:84,116-118,186,442 | ✅ 已修 |
| `PT-01` | 新建同名用户模板静默覆盖旧模板，UI 仍只提示已保存 | src/prompt_templates.py:383-407；ui/index.html:4057-4067 | ✅ 已修 |

#### A.3.7 model｜模型调度器（dispatcher）（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-MD-01` | local_only 只信 kind==local、不校验 base_url host，远端地址可被当作本机端点收到图片 | src/model_dispatcher_r880.py:808-810, 587-605, 1169-1174, 723 | ✅ 已修 |
| `R896-MR-01` | model_roles 整套角色/预算治理未接任何运行时；配置 agents.roles 的 enabled=true 无效果、无提示 | src/model_roles.py:1-9, 25-27 | ✅ 已修 |

#### A.3.8 pipeline｜主流水线 / 时域融合（P1 3 条，其中 dup 1）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PIPE-01` | r895 上传隔离后，默认 GUI 路径的告警防抖永远到不了阈值（告警候选在界面上不可达） | src/mainpath_wiring_r884.py; app/server.py; ui/index.html:mainpath_wiring_r884.py:485-493,862-866; server.py:3736-3739; ui/index.html:4506-4516 | ✅ 已修 |
| `PIPE-02` | CLI main.py analyze 绕过 r884 失败兜底/判官/防抖；模型失败仍显示「未识别到明确风险、待复核 0」 | src/main.py; src/pipeline.py:main.py:57-76; pipeline.py:211-214,862-1050（906-907,897） | ✅ 已修 |
| `PIPE-03` | PipelinePool 复用后 config.dispatch = llm.routing_summary() 是实例累计值，第二次报告串入第一次的 calls/attempts/usage/ro… | src/pipeline.py; src/dispatcher_llm_r884.py; src/runtime.py:pipeline.py:112-114,230,241; dispatcher_llm_r884.py:504-538; runtime.py:168-176（idle_ttl 300 在 108） | dup → LLM-01 |

#### A.3.9 prefs｜偏好 / 通知 / 事件（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PREFS-01` | Webhook 通知从未接线：notify_enabled/notify_webhook 只保存、全仓无生产调用，告警实际只落盘不发送 | src/notifier_r885.py:222-245；src/mainpath_wiring_r884.py:116-144；src/mainpath_orchestrator_r788.py:144,277-285；app/server.py:3731-3739 | ✅ 已修 |
| `PREFS-02` | EventStore 的 review=resolved 无法关闭 incident：适配器固定写 lifecycle="active"，状态机永远看不到 clear | src/incidents.py:118-125,140,314；src/events.py:26,399-436 | ✅ 已修 |

#### A.3.10 profiles｜模型档案 / 密钥 / URL（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-PF-01` | _is_local_url 用字符串前缀/后缀判本机，127. 开头的公网域名可绕过无 Key 限制并进入 local_only | src/model_profiles_r888.py:115-120, 440-462, 1261, 1309-1312（同类 helper 另见 src/model_dispatcher_r880.py:1015-1020） | ✅ 已修 |
| `R896-PF-02` | 远程 http:// 端点被接受且无警告，API Key 与图片明文出网 | src/model_profiles_r888.py; src/model_gateway.py:profiles:193-222,445-446,1364-1389；gateway:742-746,433-437 | ✅ 已修 |
| `R896-PF-03` | API Key 明文落主文件与 .bak；Windows 下 chmod(0o600) 不设 ACL，本机 Users 可读 | src/model_profiles_r888.py:9-10, 507-528, 594-596, 664-670 | ✅ 已修 |

#### A.3.11 review｜复核 / 编排（review）（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `ORCH-01` | rollback_to 只截断 ledger，heat/debounce/人审队列不回滚；队列锚点会指向被重写的新记录 | src/autonomous_risk_orchestrator.py:400-426,660-697,913-943,1169-1182 | ✅ 已修 |
| `SO-01` | 第二意见把 rejected（已判误报）用 downgrade/uncertain 改回 uncertain，属于状态升级 | src/second_opinion_review.py:12-21,1206-1246,1271-1282 | ✅ 已修 |

#### A.3.12 rules｜风险规则 / 策略 gate（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RULES-01` | 试剂多个 confirmed 候选选主结论时 max(SEVERITY_RANK) 选反了，high 被 medium 盖掉 | src/risk_rules.py:1663（SEVERITY_RANK 定义见 :130） | ✅ 已修 |
| `R896-RULES-02` | “无明火/没有火焰”这类否定句被当成正在工作的明火热源，误报 confirmed high | src/risk_rules.py:408-409, 419-423 | ✅ 已修 |
| `R896-POLICY-01` | 41 个“用户可调”参数有 26 个没有任何消费者；改了能校验、hash 也变，但 gate 决策不变 | src/risk_policy_profile.py:257-313（PARAM_VALIDATORS）, :548-557；对照 src/risk_policy_gate.py:116-268 | ✅ 已修 |
| `R896-POLICY-02` | DECISION_POLICIES 明确允许 "risk"，但唯一消费者把非 human_review 一律当 SUPPRESSED，配置含义正好相反 | src/risk_policy_profile.py:82, :267, :285-286, :290；对照 src/risk_policy_gate.py:130, :205, :222 | ✅ 已修 |

#### A.3.13 runtime｜作业运行时 / 流式慢任务（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RT-01` | stale_超时不覆盖「缺失的下一帧」，时间线要等满窗口才推进 | src/job_runtime_r882.py:381-410,439-459,1266-1282 | ✅ 已修 |
| `R896-RT-02` | dispatcher 适配器不校验 schema：缺字段→ok/no-risk，字符串 risk_types→单字符 | src/job_runtime_r882.py:1495-1518 | ✅ 已修 |
| `R896-RT-03` | JobRuntime 无在飞超时/取消：stop() 阻塞，run() 的 drain() 可无限等 | src/job_runtime_r882.py:934-946,966-967,1204-1208,1110-1116 | ✅ 已修 |
| `R896-ST-01` | 慢任务无超时：VLM 挂死永久占住 _slow_pending 槽，慢路径可永久停摆且 close() 无限等 | src/streaming.py:849-863,904-908,850-853,472-495,481-483 | ✅ 已修 |

#### A.3.14 server2｜服务端 API 2 / 模板 / registry（P1 1 条，其中 dup 1）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `S2-01` | 在「新建我的模板」里输入已有同名模板，会静默覆盖旧提示词正文，界面不警告也不给恢复入口 | app/server.py:1823-1854 | dup → PT-01 |

#### A.3.15 server3｜服务端 API 3 / 版本 / 登记表（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S3-01` | 回滚到“曾生效的反馈来源版本”被当成草案撤回：接口报成功、当前版本没变 | app/server.py:4313-4344,4445-4450；src/self_evolution.py:1088-1093,439-457；ui/index.html:5952-5965 | ✅ 已修 |
| `R896-S3-02` | 试剂登记表并发读改写无锁且写入非原子：40 并发只留 30 条，损坏会被当空表 | app/server.py:4347-4399；src/lab_memory.py:73,82-96,124-165；src/main.py:382 | ✅ 已修 |

#### A.3.16 server4｜服务端 API 4 / 记录 / benchmark（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S4-02` | 真实 benchmark 的 usage 被适配器写死为 None；tokens 恒 0，台账把估算写成已测（已知问题，确认） | app/server.py:5903-5914,5213-5226 (根因 src/llm.py:840-855,985-997) | ✅ 已修 |

#### A.3.17 ui1｜UI 1 / 首屏、设置与豁免（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI1-01` | 「高危实验」默认不勾选就静默豁免 PPE 缺失，且结果页从不回显被豁免项 | ui/index.html:1047-1052, 1055 (cross: ui/index.html:4515; app/server.py:3686-3691; src/ppe_exemption_policy.py:94-102) | ✅ 已修 |
| `UI1-02` | 「保留天数」没有任何运行时消费者，记录页也没有删除/清空入口 | ui/index.html:1441, 1448, 1509-1512 (cross: ui/index.html:5351-5360; scripts/cleanup_by_prefs_r885.py:8-14) | ✅ 已修 |

#### A.3.18 ui2｜UI 2 / 总览、模型面板与版本（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI2-01` | 值班总览「需关注告警」用事件列表数组计数，筛选/分页/加载失败都会让它失真，可为 0 而全库有告警 | ui/index.html:2344-2361 | ✅ 已修 |

#### A.3.19 ui3｜UI 3 / 上传、分析与 bbox（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI3-01` | 选了被拒的文件后旧文件仍保持选中；再点「运行分析」会分析旧文件 | ui/index.html:4247-4268, 4458-4463, 4472-4475 | ✅ 已修 |
| `UI3-03` | 首屏「看接入指引 / 测试连接」用固定 260ms setTimeout 抢跑 loadSettings，会把空/旧表单当新配置去测试 | ui/index.html:4451-4456, 2368-2384, 2418-2435 | ✅ 已修 |
| `UI3-04` | 手改 bbox 数值校验失败时只写提示、不改 state.bbox；提交仍把旧框当新框发走 | ui/index.html:3639-3657, 3700-3715, 3606-3629, 3803 | ✅ 已修 |

#### A.3.20 ui4｜UI 4 / 结果、记录与轮询（P1 6 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI4-01` | analysis_failed 时仍显示「分析已完成」/状态「已完成」，与红色「分析未完成」并存 | ui/index.html:5604（并 5601-5605、2136） | ✅ 已修 |
| `UI4-02` | 视频结果把「有风险帧数」写进「需要复核」指标，口径错位 | ui/index.html:5211（并 5203、1065） | ✅ 已修 |
| `UI4-03` | 轮询一次失败就丢弃仍在运行的任务句柄：无法恢复/停止，可重复发起付费任务 | ui/index.html:5036-5041、5177-5183、5323-5327（对照 app/server.py 5170-5262、5364-5384、5556-5643） | ✅ 已修 |
| `UI4-17` | 从「分析记录」点打开后桌面端停在场景分析页首，看不到已打开的结果 | ui/index.html:5362-5367（并 2070-2073、2091-2093） | ✅ 已修 |
| `UI4-18` | mock 分析：「未降级·尝试 0 次」的思考块与时间线「模型调用失败，已回退为规则默认等级」互相矛盾 | ui/index.html:5437-5441（对照 src/agents.py:1526-1526） | ✅ 已修 |
| `UI4-19` | 「最终判定：需人工复核」与单条原始 guard「auto_decision_allowed 是 · needs_human_review 否」并排，未说明哪个生效 | ui/index.html:5405-5431 | ✅ 已修 |

#### A.3.21 video｜视频 / 监控流（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `VID-01` | 监控流 API 接受任意 URL / 本地路径：内网探测（SSRF）+ 任意本地视频抓帧外读 | src/stream_ingest_r876.py:445-462,464-487,535-546; app/server.py:5435-5437,5470-5489,5492-5516 | ✅ 已修 |

#### A.3.22 w3_bridge｜持续学习 / YOLO 导出（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-BR-01` | 导出 YOLO 数据集的 data.yaml 写 path: .：换个工作目录训练就找不到 images/train | src/continuous_learning.py:298-304（生成 data.yaml） | ✅ 已修 |

#### A.3.23 w3_eval｜校准 / 评测 / 一致性 / 置信门（P1 10 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EV-01` | calibration._load_run 只读顶层目录，当前所有按会话分层的报告都读成 0 份 | src/calibration.py:212-213 | ✅ 已修 |
| `W3-EV-02` | calibration 以“有报告的样本”为总体：漏报标签被静默丢掉，标签外报告反被当成正常负样本 | src/calibration.py:248-264, 279-289 | ✅ 已修 |
| `W3-EV-03` | calibration._sample_confidence 把失败/空分析报告当 100% 置信，失败风险样本可拿 ECE=0、Brier=0 | src/calibration.py:222-233 | ✅ 已修 |
| `W3-EV-04` | toolkit.detect_objects 把实验室 YOLO 加载/推理失败当成“未发现任何物体”且 ok=True | src/toolkit.py:335-345 | ✅ 已修 |
| `W3-EV-05` | 置信门在 gateway decision=no_candidate 但 candidates 非空时无分支命中，候选被丢光并可能返回 clean no_candidate | src/abstention_confidence_gate.py:462-492, 512-541 | ✅ 已修 |
| `W3-EV-06` | 置信门候选帧只看 candidate.needs_human_review：guard.needs_human_review/violations 活跃时 frame 仍可为 rule_reentr… | src/abstention_confidence_gate.py:502-508 | ✅ 已修 |
| `W3-EV-07` | 置信门没有比对 gateway candidates 与 guard.risk_candidates：guard 列 A 却接受 gateway 的 B 候选且不报 mismatch | src/abstention_confidence_gate.py:471-481 | ✅ 已修 |
| `W3-EV-08` | 外部一致性主解读只按 κ 点差 &gt;0.05 就宣称“确实可传承”，无视自己报告的 CI 重叠；且把 CI 重叠等同于“噪声内” | src/external_agreement.py:322-327, 425-432 | ✅ 已修 |
| `W3-EV-09` | Fleiss κ 行校验是空操作（or True），缺票/未知 risk_type 仍被计入分母，返回有限但无意义的 κ；run_mode 也不校验模型返回标签 | src/external_agreement.py:148, 171, 175-198, 267 | ✅ 已修 |
| `W3-EV-10` | evaluate.load_predictions 先判白名单再判 status：被复核驳回的错别字 finding 仍计 invalid 并污染正常样本 FPR | src/evaluate.py:134-146 | ✅ 已修 |

#### A.3.24 w3_exp｜经验数据集 / few-shot / 消融（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EXP-02` | few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾 | src/experiment_fewshot.py:540-542、620、759-762、795-798、805-813、820-823；写死常量 N_TOTAL=43/N_NORMAL=25 在 73-74 | ✅ 已修 |
| `W3-EXP-03` | score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反 | src/experience_eval.py:188-199、221-227（missed 定义 226） | ✅ 已修 |
| `W3-EXP-04` | 消融的 full 其实只是 compact 截断包：16 条教训只有 8 条（6 条 misclassification 只留 1 条），meta 却记 16 条“全部纠错教训” | src/experience_ablation.py:119、145、288-330；src/experience_dataset.py:410-415（compact 截断） | ✅ 已修 |
| `W3-EXP-05` | evolution_v2._read_reports 不递归、用文件名而非 report.sample_id、不剥时间戳：传给它的“评测目录”常返回 0 份报告，闸门静默 hold | src/evolution_v2.py:59-80（glob 73、文件名取 id 78）；对照 src/evaluate.py:57-116、105-116 | ✅ 已修 |

#### A.3.25 w3_lab｜试剂 / 实验室物品 / PPE（P1 8 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-LAB-03` | 跨帧试剂按几何合并时旧名保留、source 却升级为 ocr_label，label_text 混入两个不同试剂名 | src/lab_items.py:187-191, 695-730, 797 | ✅ 已修 |
| `W3-LAB-04` | prelabel_clean 第一遍按默认 max_area=0.55 已经丢框，person 专用的 0.9 放宽永远不生效 | src/prelabel_clean.py:47-51, 55-58 | ✅ 已修 |
| `W3-LAB-05` | classify_labware 的 in_experiment 参数从未参与判断：in_experiment=False 的烧杯/试管也一律按实验器皿豁免 | src/labware_label_policy.py:26-36 | ✅ 已修 |
| `W3-LAB-06` | _named_match 反向包含仍在：「水」命中「双氧水」规则，「乙醇胺」被当作「乙醇」 | src/reagent_rules.py:52-59 | ✅ 已修 |
| `W3-LAB-07` | 用户库存里新增的试剂永远无法确认：OCR/VLM 确认链路只认内置 15 个试剂词表 | src/lab_items.py:419-428, 476-483, 514-517, 590-607 | ✅ 已修 |
| `W3-LAB-08` | 风险覆盖策略把 5 个已注册传感器融合类型全判成 unmapped：标 coverage_gap、禁自动判定、强制人审 | src/risk_coverage_policy.py:28-35, 52-68 | ✅ 已修 |
| `W3-LAB-09` | has_goggles 只要全图任意一个 goggles 框就否决 PPE 缺失：桌上闲置护目镜也能让高危实验的 ppe_missing 被降级 | src/ppe_zoom.py:68-96（调用 src/pipeline.py:500-518） | ✅ 已修 |
| `W3-LAB-10` | OCR 置信度没有下限：0.11 分的文本仍以 ocr_label 来源确认试剂，违背「标签不清不确认」 | src/lab_items.py:506-545（重点 536） | ✅ 已修 |

#### A.3.26 w3_misc｜区域 / 证据规则 / 登记表（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-MISC-01` | 中文「不确定/未知在通风橱1」不判 unknown，返回 0.85 置信的 fume_hood_1，可被传感器融合当同区佐证 | src/zone_registry.py:26-29,190-191,212-214 | ✅ 已修 |
| `W3-MISC-02` | R1 的 NEAR 词表不含乙醇/丙酮/易燃液体，「用酒精灯直接加热盛有乙醇的烧杯」被当「规范加热」降 uncertain | src/evidence_rules.py:18-20,50-52 | ✅ 已修 |
| `W3-MISC-03` | apply_rules 不看当前状态：已 rejected 的误报被「降级」复活成 uncertain 并 needs_human_review=True | src/evidence_rules.py:81-86,114-124 | ✅ 已修 |
| `W3-MISC-04` | 登记表子串匹配无词界：「硫酸」命中「硫酸铜/硫酸钠」，「乙醇」命中「乙醇胺」 | src/lab_memory.py:280-304（关键 292、298） | ✅ 已修 |

#### A.3.27 w3_shadow｜影子账本 / 传感器融合 / 预测（P1 6 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-SH-01` | frame_meta 深度限制直接把容器 str()：达到深度 6 的 mapping 内 forbidden 键不再过滤而泄漏 | src/autonomous_risk_shadow.py:152-190（关键 178-187） | ✅ 已修 |
| `W3-SH-02` | rollback_to 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，造成三份状态不一致 | src/shadow_evidence_store.py:643-728（关键 684-709） | ✅ 已修 |
| `W3-SH-03` | verify_ledger 默认 recover_tail=True 会先删掉损坏的 ledger 尾行再验链，篡改/损坏可得到 ok:true；rollback 也先 recover 再验链（r8… | src/shadow_evidence_store.py:116-148,301-309,643-665 | ✅ 已修 |
| `W3-SH-04` | 视觉融合把 candidate/warning 等未确认状态当作『强证据』，可把高传感器报警升为 confirmed | src/sensor_fusion.py:315-320,469-473,520-531；src/evaluate.py:43-47 | ✅ 已修 |
| `W3-SH-05` | 只要存在任意一个正常传感器事件，未关联的视觉风险就完全不再生成（inferred_risks 消失） | src/sensor_fusion.py:644-653,556-566 | ✅ 已修 |
| `W3-SH-06` | risk_forecast 仍只 glob 顶层报告并覆盖同名 sample：Web 会话子目录报告全部漏读，训练/评估静默当 0 样本 | src/risk_forecast.py:561-565,686-693；对照 src/evaluate.py:92-116 | ✅ 已修 |

> `server1` 路无 P1（7 条全为 P2），故 A.3 未单列该路；其条目见 A.4。

### A.4 P2 全部 334 条（按审计路分组，精简表）

> **统一状态：未逐项修 / 少量顺带。** P2 多数未逐项动，只有部分随修复批次顺带；本表不逐条判定或标注哪条已修，也未对原结论逐条复核。下表短标题上限 60 字（超出截为 59 字 + `…`），完整标题见 JSON；位置为修复前快照行号。P2 原条目仍是当时快照的审查结论。

#### A.4.1 agents｜规则/复核 Agent（agents.py）（P2 5 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `A-07` | 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence | src/agents.py:1450, 1458-1465；src/tools.py:92 | 未逐项修 / 少量顺带 |
| `A-08` | 障碍物不确定占位只写进 facts 不写进 result，后续任意补漏合并即丢失 | src/agents.py:897-925, 981-982, 1004-1005, 1016-1018, 1044-1050 | 未逐项修 / 少量顺带 |
| `A-09` | legacy 的 PPE 预检查被包在 tools 开关里：关工具就连 ppe_check 一起静默跳过 | src/agents.py:1206-1227 (esp. 1223)；configs/strategy_current.json:41；src/pipeline.py:151 | 未逐项修 / 少量顺带 |
| `A-10` | risk_policy_gate --show-policy-hash 只声明未实现，单独使用还报缺 --candid… | src/risk_policy_gate.py:332-347 | 未逐项修 / 少量顺带 |
| `A-11` | 主动关闭 analysis LLM 被 legacy 报告成“模型调用失败”，制造假故障审计 | src/agents.py:1524-1526, 1676-1680 | 未逐项修 / 少量顺带 |

#### A.4.2 bench｜成本预算 / benchmark（P2 17 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `MB-01` | 像素坐标最大分量落在 900–1000 被误判为 0–1000 归一化 | src/model_benchmark_r878.py:154-176,230-231 | 未逐项修 / 少量顺带 |
| `MB-02` | 合法空框 {"boxes":[]} 被判 parse_ok=false，parse_rate 被拉低 | src/model_benchmark_r878.py:855,864-868,896-898 | 未逐项修 / 少量顺带 |
| `MB-03` | 跨源 302 会转发 Authorization: Bearer（r883 仍存在） | src/model_benchmark_r878.py:756-768 | 未逐项修 / 少量顺带 |
| `MB-04` | 带 error 的响应即使含 usage 也被丢弃，费用估算退回默认 token | src/model_benchmark_r878.py:886-889,908-916; src/risk_benchmark_r887.py:605-627 | 未逐项修 / 少量顺带 |
| `MB-05` | run_with_pilot 把 pilot 图在全量里重跑，顶层 token 只算全量 | src/model_benchmark_r878.py:1012-1026,1037-1041 | 未逐项修 / 少量顺带 |
| `MB-06` | extract_json 命中第一个可解析对象就返回，示例块能冒充答案 | src/model_benchmark_r878.py:134-148; src/risk_benchmark_r887.py:196-208 | 未逐项修 / 少量顺带 |
| `MB-07` | 同一次评测的 cost_estimate 用经验每图单价，台账用假设 token 单价，两个 est. 对不上 | src/model_benchmark_r878.py:66-75,544-550,933-938 | 未逐项修 / 少量顺带 |
| `MB-08` | 并发/滞后建议只用成功请求的 latency，失败/超时请求的耗时被排除 | src/model_benchmark_r878.py:886-889,927-932 | 未逐项修 / 少量顺带 |
| `MB-09` | pilot 校准后的预估在花完全量钱之后才生成，没有中途确认/停点 | src/model_benchmark_r878.py:1011-1042 | 未逐项修 / 少量顺带 |
| `MB-10` | 非数值 latency_s 直接让整轮评测崩溃（r887 同处有保护） | src/model_benchmark_r878.py:843-845; 对照 src/risk_benchmark_r887.py:559-563 | 未逐项修 / 少量顺带 |
| `MB-11` | 传入 gt 比 images 短时 zip 静默截断样本 | src/model_benchmark_r878.py:824-828 | 未逐项修 / 少量顺带 |
| `AE-01` | 关闭时写下的 not_enabled 标记在重新开启后仍被 load_estimate 返回，页面显示“未开启” | src/accuracy_estimator_r890.py:826-844,769-770; app/server.py:4987-4990; ui/index.html:4807,4833 | 未逐项修 / 少量顺带 |
| `AE-02` | SQLite 读错误时返回/写入部分结果，describe_result 不提示 diagnostics.error | src/accuracy_estimator_r890.py:644-648,782-799,866-903 | 未逐项修 / 少量顺带 |
| `AE-03` | describe_result 无论 ci.level 是多少都写死“95% CI” | src/accuracy_estimator_r890.py:882-890,893-899,318-323 | 未逐项修 / 少量顺带 |
| `CT-02` | 有未知单价调用时 exceeded 永远 False，预算门对未定价模型天然放行 | src/cost_tracker_r885.py:588-608 | 未逐项修 / 少量顺带 |
| `CT-03` | 合法 JSONL 但 token 字段非整型时 summary("all") 崩溃，累计花费面板 500 | src/cost_tracker_r885.py:344-362,372-383,549-556; app/server.py:4936-4962 | 未逐项修 / 少量顺带 |
| `CT-04` | estimate_cost(prices={}) 忽略调用方显式空表，改读磁盘价格表 | src/cost_tracker_r885.py:311,333-340 | 未逐项修 / 少量顺带 |

#### A.4.3 evidence｜扩展危害 gate / facts 证据适配（P2 12 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-EV-02` | 扩展危害 gate：候选里的 null 占位会压掉 context 已给的事实（setdefault 把 None 当… | src/extended_hazard_policy.py:843-850 | 未逐项修 / 少量顺带 |
| `R896-EV-03` | save_policy 直接 write_text 覆盖可编辑 policy 文件：崩溃/磁盘满/并发保存会留下截断的… | src/extended_hazard_policy.py:539-545 | 未逐项修 / 少量顺带 |
| `R896-EV-05` | facts_v2_guard：confidence 用裸 float() 转换，NaN/Inf/越界值原样进入 nor… | src/facts_v2_guard.py:53-63,133-139,280-282 | 未逐项修 / 少量顺带 |
| `R896-EV-06` | fact_candidate_gateway：主 guard 的 class_checks cell 不是 Mappi… | src/fact_candidate_gateway.py:265-275（:268-270 _stub 对 cell 无 isinstance 保护） | 未逐项修 / 少量顺带 |
| `R896-EV-07` | fact_candidate_gateway：未知或大小写不一致的 primary risk_type 会跳过语义依据… | src/fact_candidate_gateway.py:315-317,368-390（_semantic_basis_reasons :142-184 无 rt 白名单；:147-149 objs 为空直接 return []） | 未逐项修 / 少量顺带 |
| `R896-EV-08` | fact_candidate_gateway._triage：human_triage 异常降级 fallback 完… | src/fact_candidate_gateway.py:244-262 | 未逐项修 / 少量顺带 |
| `R896-EV-10` | facts_v2_rule_adapter 无视 guard 的 conclusion_field_leak / ne… | src/facts_v2_rule_adapter.py:235-246（仅看 audit outcome 是否在 _EXCLUDED_OUTCOMES；:68-73） | 未逐项修 / 少量顺带 |
| `R896-EV-11` | active_evidence 的 token 预算重复计 prompt：charge_call(prompt_tok… | src/active_evidence.py:141-145,203-209 | 未逐项修 / 少量顺带 |
| `R896-EV-12` | active_evidence._call_with_timeout 超时后线程继续跑：daemon 线程不取消、晚到… | src/active_evidence.py:132-140 | 未逐项修 / 少量顺带 |
| `R896-EV-13` | active_evidence 的「每样本硬预算」只活在单次 run_active_evidence 内：同 samp… | src/active_evidence.py:89-91,179-182 | 未逐项修 / 少量顺带 |
| `R896-EV-14` | gateway 的语义依据门把「必要条件」当「充分条件」：ppe 只要 category=person，food 只要… | src/fact_candidate_gateway.py:157-184 | 未逐项修 / 少量顺带 |
| `R896-EV-15` | active_evidence.apply_rule_reentry 不校验 rule_id/risk_type/只升… | src/active_evidence.py:166-178 | 未逐项修 / 少量顺带 |

#### A.4.4 feedback｜反馈调优 / 自进化（P2 8 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `FB-04` | 时间戳字符串混用两种格式，「最新复核优先」会选错（旧 reject 压过新 confirm） | src/feedback_tuning_r891.py:1112（另 863） | 未逐项修 / 少量顺带 |
| `FB-05` | cases 加载只读 correct_risk_type，多标签 correct_risk_types 被丢弃 | src/feedback_tuning_r891.py:753-768；对照 257-292 | 未逐项修 / 少量顺带 |
| `FB-06` | record_review_case 把原始 events 行当成已解析 finding，复核案例丢失 origina… | src/self_evolution.py:252-253,288-298; src/human_review_loop.py:378-380,536-538 | 未逐项修 / 少量顺带 |
| `FB-07` | CLI 无子命令直接 AttributeError（Namespace 无 prefs） | src/feedback_tuning_r891.py:2154-2162 | 未逐项修 / 少量顺带 |
| `FB-08` | withdraw_review_feedback 未加 _locked，undo 与 promote 可交错 | src/self_evolution.py:411-424（对比 317,357,427） | 未逐项修 / 少量顺带 |
| `FB-10` | preferences 无 feedback_tuning_optin 默认项/白名单，update() 抛 KeyE… | src/preferences_r885.py:67-81,357-363,344 | 未逐项修 / 少量顺带 |
| `FB-11` | LLM 产出的 proposed_rules 未做字段校验就入库；keywords 类型不对让规则检索 Attribu… | src/self_evolution.py:594-606,791-795,1163-1179; src/tools.py:64-66 | 未逐项修 / 少量顺带 |
| `FB-12` | 正常否定句（未修改系统提示）被注入检测误报，一次命中就永久阻断整次 AI 草案、无隔离恢复 | src/feedback_tuning_r891.py:1221-1227,1801-1821 | 未逐项修 / 少量顺带 |

#### A.4.5 fusion｜时序 / 跟踪融合（twin）（P2 13 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `TW-03` | UTF-8 BOM 报告先按 utf-8 解码成功，json.loads 再拒绝，utf-8-sig 分支永远到不了 | src/twin.py:450-457,696-700 | 未逐项修 / 少量顺带 |
| `TW-04` | 用 round(duration/dt) 取步数，实际仿真结束时刻可早于或晚于声明的 duration_s | src/twin.py:917,927-929,991-994 | 未逐项修 / 少量顺带 |
| `TW-05` | 绕行被场地边界缩到 0.65m 后，对照表/twin.json 仍只标「偏移 1.30m」，实际偏移没有导出 | src/twin.py:777-784,982-983,1013-1015,1088-1098; scripts/run_twin_demo.py:95-105 | 未逐项修 / 少量顺带 |
| `BF-01` | WBF count_norm 用簇内框数而非不同来源数；同一来源的重复框被当作跨来源一致性奖励 | src/bbox_fusion.py:530-535,560-572 | 未逐项修 / 少量顺带 |
| `BF-02` | expand_boxes 裁剪到图像后不检查宽高，完全在画外的框会变成 x2&lt;x1 的负宽/负高框 | src/bbox_fusion.py:237-252 | 未逐项修 / 少量顺带 |
| `BF-03` | fuse_sources 对拼错的 method 不报错，静默落到 WBF，和 fuse() 的行为不一致 | src/bbox_fusion.py:1137-1167; src/bbox_fusion.py:589-600 | 未逐项修 / 少量顺带 |
| `BF-04` | add_user_model 读写配置共用固定 .tmp 名且无锁，并发添加会丢失更新 | src/bbox_fusion.py:1038-1055 | 未逐项修 / 少量顺带 |
| `BF-05` | 字符串 "false" 被 bool() 当 True：enabled/tested/count_norm 等开关反向… | src/bbox_fusion.py:732-733,1160 | 未逐项修 / 少量顺带 |
| `BF-06` | expand_boxes 接受 bbox 别名输入却只更新 xyxy，旧 bbox 值原样保留成过期坐标 | src/bbox_fusion.py:165,237-251 | 未逐项修 / 少量顺带 |
| `TR-02` | PPE 区的 bbox 重叠被塞进 center_inside，使同区其他中心点规则（含 restricted_are… | src/tracking.py:785-801,823-826 | 未逐项修 / 少量顺带 |
| `TR-03` | 全局 min_confidence 在 tracker/规则前先过滤，规则级低于全局的 min_confidence… | src/tracking.py:596-601,614-624,752-756,825-828 | 未逐项修 / 少量顺带 |
| `TR-04` | 超范围时间戳的 OverflowError/OSError 没被 update 捕获，破坏『不可用返回 Trackin… | src/tracking.py:76-94,737-740 | 未逐项修 / 少量顺带 |
| `TR-05` | load_tracking_config 固定 utf-8 读文件，带 BOM 的合法配置直接 JSONDecodeE… | src/tracking.py:466-471 | 未逐项修 / 少量顺带 |

#### A.4.6 llm｜LLM 调度 / 解析 / 提示模板（P2 9 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `LLM-05` | complete_json / 多图直连不擦除异常中的密钥，且 llm.py 错文仍原样回显 | src/dispatcher_llm_r884.py:678,684,755；src/llm.py:788-790,954-959 | 未逐项修 / 少量顺带 |
| `LLM-06` | 跨源 302 重定向仍把 x-api-key / Authorization 转发给新 host | src/llm.py:225-233,779-785,945-951 | 未逐项修 / 少量顺带 |
| `LLM-07` | 失败/解析失败尝试的 token usage 丢失，花费只记成功的那次 | src/dispatcher_llm_r884.py:583-590,663-671,733-748；交叉 src/model_dispatcher_r880.py:881-892 | 未逐项修 / 少量顺带 |
| `LLM-08` | build_vision_llm(settings=...) 只看传入 settings 选协议，构造时却重读全局配置 | src/llm.py:1022-1033（构造函数 694-708,882-897） | 未逐项修 / 少量顺带 |
| `LLM-09` | 显式 Anthropic 覆盖/位置参数仍走错协议地址 | src/llm.py:677-691,892-897,1029-1033 | 未逐项修 / 少量顺带 |
| `LLM-10` | get_llm 的 dispatcher 构造异常直接回 Mock，注释承诺的旧直连兜底未执行 | src/llm.py:1047-1063（异常分支 1053-1059） | 未逐项修 / 少量顺带 |
| `PT-02` | 容错读取跳过坏条目，下一次任意保存会把它从磁盘静默删除 | src/prompt_templates.py:157-172,224-229,459-471 | 未逐项修 / 少量顺带 |
| `PT-03` | 模板写入锁仅进程内 RLock，跨进程读改写会丢更新 | src/prompt_templates.py:46,239-265,459-471,485-493,526-547 | 未逐项修 / 少量顺带 |
| `PT-04` | 用户模板保存/复制后永远不进入分析流水线，模板库是孤岛 | src/prompt_templates.py:11-13；app/server.py:1818-1820；ui/index.html 模板说明 | 未逐项修 / 少量顺带 |

#### A.4.7 model｜模型调度器（dispatcher）（P2 16 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-MD-02` | bytes 图片一律写 .jpg 临时文件，PNG/WebP bytes 被标成 image/jpeg | src/model_dispatcher_r880.py:221-225, 522-524, 576-579 | 未逐项修 / 少量顺带 |
| `R896-MD-03` | 台账坏行不健壮：合法 JSON 非对象/非 UTF-8 让 read/verify/append 抛异常 | src/model_dispatcher_r880.py:659, 686-692, 700-704 | 未逐项修 / 少量顺带 |
| `R896-MD-04` | Dispatcher.describe() 含后端对象，JSON 序列化抛 TypeError | src/model_dispatcher_r880.py:994-1007 | 未逐项修 / 少量顺带 |
| `R896-MD-05` | 自定义后端返回残缺 dict 时 dispatch_vision 抛 KeyError，违背永不抛 | src/model_dispatcher_r880.py:860-892; 契约 16-17, 340-343 | 未逐项修 / 少量顺带 |
| `R896-MD-06` | 调度失败不回写 health、无短熔断：坏候选在整批任务里每次都被先撞 | src/model_dispatcher_r880.py:860-898, 812-820 | 未逐项修 / 少量顺带 |
| `R896-MD-07` | registry 的 last_health 被丢弃，构造出的后端全是 health='unknown'，健康排除/排… | src/model_dispatcher_r880.py:1159, 1167, 1172, 812-820 | 未逐项修 / 少量顺带 |
| `R896-MD-08` | 单候选没有同后端重试/退避，429 或超时一次即 human_review；注释却说重试策略归调度器 | src/model_dispatcher_r880.py:131, 482-483, 860-898 | 未逐项修 / 少量顺带 |
| `R896-MD-09` | 缓存 client 被并发共享，每调在对象上改 max_tokens/reasoning_effort 导致串限 | src/model_dispatcher_r880.py:380, 492-518, 534-537, 803 | 未逐项修 / 少量顺带 |
| `R896-MD-10` | require_key=True 只作用于 registry 分支，include_llm_settings=True… | src/model_dispatcher_r880.py:1113-1128, 1150-1153 | 未逐项修 / 少量顺带 |
| `R896-MD-11` | 台账哈希链无密钥、无外部锚点：删尾/整链重算后 verify_ledger 仍报 ok | src/model_dispatcher_r880.py:157-160, 669, 696-714 | 未逐项修 / 少量顺带 |
| `R896-MD-12` | r883 仍存在：默认 ledger 在 QA 目录且未 gitignore，落 text_preview 与绝对路径… | src/model_dispatcher_r880.py:121, 982, 985-989, 1006 | 未逐项修 / 少量顺带 |
| `R896-MD-13` | _is_local_url 用 host.startswith('127.')：127.evil.example 被判… | src/model_dispatcher_r880.py:1015-1020, 1063-1067, 808-810 | 未逐项修 / 少量顺带 |
| `R896-MR-02` | CallBudget.begin_call 不预留预估 token、无锁：并发/流水两次 begin 就能批过 120… | src/model_roles.py:1469-1505 | 未逐项修 / 少量顺带 |
| `R896-MR-03` | 失败回执里 per_call_token_cap_exceeded=True，但统计计数器不增加 | src/model_roles.py:1461-1463, 1524-1532 | 未逐项修 / 少量顺带 |
| `R896-MR-04` | 熔断没有冷却/半开：打开后只能手动 reset_circuit()；实现报告称有冷却 | src/model_roles.py:1421-1429, 1611-1617 | 未逐项修 / 少量顺带 |
| `R896-MR-05` | record_success/failure/timeout 不校验是否经过 begin_call，可 0 准入成功、… | src/model_roles.py:1509-1518, 1583-1587, 1595-1609 | 未逐项修 / 少量顺带 |

#### A.4.8 pipeline｜主流水线 / 时域融合（P2 9 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PIPE-04` | _temporal_fuse 把「2 个不同画面里出现 1 个」当「多数帧持续」加置信度，方向与去重降噪相反 | src/pipeline.py:770,794-831（794、819-822） | 未逐项修 / 少量顺带 |
| `PIPE-05` | AlertDebouncer 只按 camera 累计、不按 risk_type：跨风险一次性的 auto 候选也能凑… | src/mainpath_wiring_r884.py; src/mainpath_orchestrator_r788.py:wiring 618-649（619、622、631-632、871-872）; orchestrator 212-216,245-249 | 未逐项修 / 少量顺带 |
| `PIPE-06` | risk_judge_mainpath 对 auto_decision_allowed 不是 fail-closed：… | src/risk_judge_mainpath.py:93,198,241-249,250-262 | 未逐项修 / 少量顺带 |
| `PIPE-07` | 登记表更新后，池复用的 Pipeline 仍用 __init__ 时的 inventory_block 提示词（最长约… | src/pipeline.py; src/runtime.py; src/lab_memory.py:pipeline.py:88,322（对比 133）; runtime.py:168-176,108; lab_memory.py:181-182 | 未逐项修 / 少量顺带 |
| `PIPE-08` | 关闭人审产生的 record_only 线索在重新打开人审后全部回流 /api/events/review-queue | src/mainpath_wiring_r884.py; src/human_review_loop.py; app/server.py:wiring 395-400,427-441; human_review_loop 56-59,177-206,208-224; server 3876-3880 | 未逐项修 / 少量顺带 |
| `PIPE-09` | _decision_counts 把 analysis_failed 同时计进 human_review_requir… | src/mainpath_wiring_r884.py:453-461（关联 851-854） | 未逐项修 / 少量顺带 |
| `PIPE-10` | _temporal_fuse 按 (risk_type, location, rule_id) 聚合，同帧同类型同位置… | src/pipeline.py:749-761（752、757-758） | 未逐项修 / 少量顺带 |
| `PIPE-11` | rule_counts / ppe_zoom_hits / goggles_veto 只在 self 上累加，不重置不… | src/pipeline.py:400-405,487,508 | 未逐项修 / 少量顺带 |
| `PIPE-12` | _save_report 的 JSON/MD 直接 write_text 非原子（r883 P3-14） | src/pipeline.py:862-868 | 未逐项修 / 少量顺带 |

#### A.4.9 prefs｜偏好 / 通知 / 事件（P2 12 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PREFS-03` | 同一 track 的告警 resolved 后再触发：旧 alert 被覆盖丢失，_order 追加同 key → a… | src/alert_escalation.py:131-152,166-186,221-226,232-236 | 未逐项修 / 少量顺带 |
| `PREFS-04` | 默认告警通路没有升级/复诵：AlertEscalationManager 只在不可达的 replay orchestr… | src/mainpath_wiring_r884.py:18-21；src/mainpath_orchestrator_r788.py:144,277-285；src/alert_escalation.py:42-61 | 未逐项修 / 少量顺带 |
| `PREFS-05` | 排队等同项目并发名额时仍占着全局许可 → 其他项目被『全局并发上限』假超时 | src/runtime.py:188-206,288-302 | 未逐项修 / 少量顺带 |
| `PREFS-06` | preferences.update/set 的读-改-写无锁：并发保存会静默丢掉彼此字段 | src/preferences_r885.py:313-366 | 未逐项修 / 少量顺带 |
| `PREFS-07` | 偏好校验对坏输入抛 ValueError/KeyError（非 PreferenceError），/api/prefe… | src/preferences_r885.py:162-179,357-366；app/server.py:4892-4907 | 未逐项修 / 少量顺带 |
| `PREFS-08` | 事件 resolve 后还能再 confirm/reject：status 被改写但旧『处置记录』清不掉，详情页同时展… | src/events.py:399-436；src/human_review_loop.py:539-561；ui/index.html:3464-3470 | 未逐项修 / 少量顺带 |
| `PREFS-09` | import_report/sync_reports 的 imported 计数把被复核保护跳过的行也算成导入成功 | src/events.py:288-330,332-350 | 未逐项修 / 少量顺带 |
| `PREFS-10` | IncidentService 与 RiskLedger 两套带 SQLite 的持久状态机全仓零生产调用（只在 te… | src/incidents.py:1-22,318-617；src/risk_ledger.py:1-7,64-269 | 未逐项修 / 少量顺带 |
| `PREFS-11` | RiskLedger 连接默认 check_same_thread=True 且 put 无锁无事务：换线程就崩，并发… | src/risk_ledger.py:74-86,153-166,231-256 | 未逐项修 / 少量顺带 |
| `PREFS-12` | review-queue 遇到合法 JSON 的非对象行（123、[]、null）直接 AttributeError，… | src/main.py:153-173 | 未逐项修 / 少量顺带 |
| `PREFS-13` | human_review gate 有两份实现：preferences 的 apply_human_review_ga… | src/preferences_r885.py:381-477；src/mainpath_wiring_r884.py:289,424-447,575-602 | 未逐项修 / 少量顺带 |
| `PREFS-14` | model_policy 偏好没有任何消费者/UI 输入：文档称由调度层解释，实际全仓无人读 | src/preferences_r885.py:76,182-192；configs/ux_preferences.json 的 _notes.model_policy | 未逐项修 / 少量顺带 |

#### A.4.10 profiles｜模型档案 / 密钥 / URL（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-PF-04` | 仅补写默认端口 :443 被误判为换源站：旧 Key 被清空并停用，.bak 中旧 Key 也被抹掉 | src/model_profiles_r888.py:166-175, 962, 982-986, 1029-1030, 1044-1046 | 未逐项修 / 少量顺带 |
| `R896-PF-05` | 首次迁移失败也写空档案文件，修好旧配置后永不自动重试 | src/model_profiles_r888.py:686-690, 699-720 | 未逐项修 / 少量顺带 |
| `R896-PF-06` | 统筹调度 AI / orchestrator 用途只存不用，全生产代码无消费者（UI 已明示暂无消费端） | src/model_profiles_r888.py:5-7, 59；ui/index.html:1404；src/feedback_tuning_r891.py:1773-1786；src/dispatcher_llm_r884.py:255-285 | 未逐项修 / 少量顺带 |
| `R896-PF-07` | add_user_model(registry=[...]) 不修改调用方列表也不落盘，返回成功却静默丢注册 | src/model_gateway.py:216-225, 796-816 | 未逐项修 / 少量顺带 |
| `R896-PF-08` | check_health 只擦 detail，恶意 /models 把 Key 回显成模型 id 时进入 endpoi… | src/model_gateway.py:347-357, 440-452 | 未逐项修 / 少量顺带 |
| `R896-PF-09` | r883 仍存在：save_registry 固定 .tmp 且无锁；并发 add_user_model 丢注册/报… | src/model_gateway.py:189-199, 796-815 | 未逐项修 / 少量顺带 |
| `R896-PF-10` | r883 仍存在：_models_url 不处理 query/fragment，带参数 baseURL 拼出错误健康检… | src/model_gateway.py:255-275 | 未逐项修 / 少量顺带 |

#### A.4.11 review｜复核 / 编排（review）（P2 11 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `ORCH-02` | evidence_reused 的 bool() 把字符串 "false" 当 True，连续风险帧永不累计、告警链静… | src/autonomous_risk_orchestrator.py:664-669,695,1140-1141 | 未逐项修 / 少量顺带 |
| `ORCH-03` | 同一 frame_id/同一 timestamp 的重放被计成连续两帧，单次观察可凑满 debounce 出告警候选 | src/autonomous_risk_orchestrator.py:1101-1106,670-674,869-871 | 未逐项修 / 少量顺带 |
| `ORCH-04` | 损坏 ledger 头时 head_hash 返回全零 GENESIS 而 verify() 返回 None，外部锚点… | src/autonomous_risk_orchestrator.py:287-293,335-340 | 未逐项修 / 少量顺带 |
| `ORCH-05` | camera_id/track_id 用 :: 裸拼 key，跨相机轨道可碰撞共享 heat/debounce | src/autonomous_risk_orchestrator.py:869-871,1096-1099 | 未逐项修 / 少量顺带 |
| `SO-02` | 独立性口径冲突：裸 True 可当独立验证，与文件顶部“必须显式 dict 声明”相反 | src/second_opinion_review.py:18-19,262-283,500-501 | 未逐项修 / 少量顺带 |
| `SO-03` | 第二意见引擎无任何生产调用方/开关入口：默认关闭实际无处可开 | src/second_opinion_review.py:1-8,216-256；reports/fusion/second_opinion_review.md:30,37 | 未逐项修 / 少量顺带 |
| `HR-01` | 一次 undo 写入的 undo 行成为 latest，阻止对仍生效的先前复核继续 undo | src/human_review_loop.py:690-702,711-716 | 未逐项修 / 少量顺带 |
| `HR-02` | auto_evolve=False 时 submit/resolve 仍关闭 shadow queue，undo 却被… | src/human_review_loop.py:579-586,652,734-739 | 未逐项修 / 少量顺带 |
| `R883-P2-6` | 「待复核」三套口径仍不一致（list_pending、/api/events queue_count、summary.… | src/human_review_loop.py:208-242；app/server.py:3858-3867；src/events.py:375-376 | 未逐项修 / 少量顺带 |
| `R883-P3-11` | _next_ledger_index() 仍在锁外预测 review mirror 的 index 并写入 shado… | src/human_review_loop.py:307-312,325-327；src/shadow_evidence_store.py:80,105-114 | 未逐项修 / 少量顺带 |
| `R883-P2-12` | 自动 case/草案写路径无锁非原子；并发复核或反馈可丢 case 或撞版本号 | src/human_review_loop.py:386-392；src/self_evolution.py:153-158,679-684,783-784 | 未逐项修 / 少量顺带 |

#### A.4.12 rules｜风险规则 / 策略 gate（P2 11 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RULES-03` | OCR 已读到可读标签文本，label_precheck 说 missing 时仍 confirmed，OCR 反证被… | src/risk_rules.py:589-595, 713-741, 1692-1698 | 未逐项修 / 少量顺带 |
| `R896-RULES-04` | 显式 distance_verified=False 被可信 source 覆盖，距离未验证仍确认 high | src/risk_rules.py:984-985（使用点 :1320, :1326, :1386） | 未逐项修 / 少量顺带 |
| `R896-RULES-05` | 自相矛盾的事实被判 rejected（排除）而非 uncertain，踩自己声明的契约 | src/risk_rules.py:3-5（契约）, :1925-1926, :2047-2054, :1836-1839, :713-716 | 未逐项修 / 少量顺带 |
| `R896-RULES-06` | 孤立预检升格只取 group[0]，同容器后续行丢失；与正常挂接路径结论不一致 | src/risk_rules.py:799-817（尤其 :799, :802, :805） | 未逐项修 / 少量顺带 |
| `R896-RULES-07` | RULE_CARDS 的触发/排除文案与实现及测试相反（实验服缺失豁免、仅护目镜缺失降级） | src/risk_rules.py:159-160, 1565-1589（对照 tests/test_risk_rules.py:1213-1222, 200-225） | 未逐项修 / 少量顺带 |
| `R896-RULES-08` | 障碍物候选对象只查 id/kind/evidence，忽略 name/observation，通用 kind 时被直接… | src/risk_rules.py:2003-2008（对照洒漏分支 :2055 使用 name/observation） | 未逐项修 / 少量顺带 |
| `R896-RULES-09` | arbitrate_findings 在默认主流程没有输入：perception 从不带 arbitration，双源… | src/risk_rules.py:1090；src/pipeline.py:368-375；src/agents.py:1110-1117 | 未逐项修 / 少量顺带 |
| `R896-RULES-10` | ppe_checks 与 ppe_precheck.people 同时出现时同一人被评估两次，重复 finding 且… | src/risk_rules.py:1467-1474 | 未逐项修 / 少量顺带 |
| `R896-POLICY-03` | 用户确认的 7 类风险口径 profile 没有产品入口，也不进入默认 pipeline：改了主分析完全不变 | src/risk_policy_profile.py:3-5, :398-402；src/pipeline.py:341-350；src/risk_rules.py:65-66, :1390 | 未逐项修 / 少量顺带 |
| `R896-POLICY-04` | save_policy / CLI --out 直接 write_text 非原子覆盖，崩溃可留下半截 profile… | src/risk_policy_profile.py:560-569, :731-732 | 未逐项修 / 少量顺带 |
| `R896-POLICY-05` | 用户覆盖参数后 param_sources/default_assumption_notes 不更新，溯源仍称“def… | src/risk_policy_profile.py:620-633（对照 :348-368 的校验） | 未逐项修 / 少量顺带 |

#### A.4.13 runtime｜作业运行时 / 流式慢任务（P2 11 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RT-04` | _latencies deque 在锁外迭代 → RuntimeError，worker 线程可无声死亡 | src/job_runtime_r882.py:916,671-678,848,858,917-930 | 未逐项修 / 少量顺带 |
| `R896-RT-05` | max_frames 会先多取一帧：实时 iterator 到限后仍阻塞等下一帧 | src/job_runtime_r882.py:1218-1227 | 未逐项修 / 少量顺带 |
| `R896-RT-06` | FrameJob.from_any 的两元组 (t, path) 全部 frame_no=0，后续帧被当重复丢弃 | src/job_runtime_r882.py:141-154,1235-1264 | 未逐项修 / 少量顺带 |
| `R896-RT-07` | summary.dropped 只算 buffer，stop 清掉的 queue 丢帧不计入；对账缺 9 帧却显示 d… | src/job_runtime_r882.py:1324-1342,953-955 | 未逐项修 / 少量顺带 |
| `R896-RT-08` | 同一 JobRuntime 二次 run() 静默返回上一轮 frames，账目混在一起 | src/job_runtime_r882.py:1198-1210,750-777 | 未逐项修 / 少量顺带 |
| `R896-RT-09` | 连续流内存无界：_emitted、_result_times、_seen 全量保留 | src/job_runtime_r882.py:330,444,1080-1082,1274,1285,1321,1349 | 未逐项修 / 少量顺带 |
| `R896-RT-10` | on_progress 里调 stop() → close() join 当前线程抛 RuntimeError，被吞掉 | src/job_runtime_r882.py:955-963,1104-1116,853-857,1306-1309 | 未逐项修 / 少量顺带 |
| `R896-RT-11` | on_progress 可在多个 worker 线程并发调用，回调无串行化；快照可乱序 | src/job_runtime_r882.py:1282,1299-1309,853-857 | 未逐项修 / 少量顺带 |
| `R896-ST-02` | event_sink 队列 queue.Queue() 无上限：sink 慢时内存无界增长，仅有深度统计 | src/streaming.py:401,1021-1023,1067,505-519 | 未逐项修 / 少量顺带 |
| `R896-ST-03` | 异步慢任务乱序到达时，去重事件的 last_seen_at 可倒退 | src/streaming.py:996,1000-1004,877-897,963-968 | 未逐项修 / 少量顺带 |
| `R896-ST-04` | 源 URL 打不开时把含 user:password@ 的 RTSP URL 原样写入 source_error/de… | src/streaming.py:534-538,601-603,1048-1050,1072 | 未逐项修 / 少量顺带 |

#### A.4.14 server1｜服务端 API 1（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S1-01` | validate_llm_base_url 仅字面量判断，私网/回环可绕过（r883 P2-15 仍存在） | app/server.py:1302-1317 | 未逐项修 / 少量顺带 |
| `R896-S1-02` | _pending_review_count 与 EventStore 复核队列口径仍不一致（r883 P2-8 仍存在） | app/server.py:978-1001 | 未逐项修 / 少量顺带 |
| `R896-S1-03` | _sanitize_note 漏打码中文紧邻的盘符路径与 UNC 路径 | app/server.py:888-895 | 未逐项修 / 少量顺带 |
| `R896-S1-04` | config 不可读时用户模型仍可编辑（can_toggle=True），点击必然 409 | app/server.py:1169-1170,1194-1196 | 未逐项修 / 少量顺带 |
| `R896-S1-05` | 「我的模型」未按 runtime 规则过滤 capabilities / fusion_source，纯文本模型被当成… | app/server.py:1215-1291 | 未逐项修 / 少量顺带 |
| `R896-S1-06` | registry 用户模型的 kind 被改成 "user"、status 另算，可用性与 runtime 相反 | app/server.py:1270-1284 | 未逐项修 / 少量顺带 |
| `R896-S1-07` | 事件入库失败只在内存响应里，报告写盘后再塞 event_error；仅启动时 sync，重启前不自愈（r883 P2-… | app/server.py:1497-1498（联动 3808-3813, 3833-3836） | 未逐项修 / 少量顺带 |

#### A.4.15 server2｜服务端 API 2 / 模板 / registry（P2 12 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `S2-02` | registry 的 excluded 用户模型在融合页仍显示可启用、可调权，写接口也真的修改它，但运行时永远跳过 | app/server.py:2816-2917 | 未逐项修 / 少量顺带 |
| `S2-03` | /api/fusion_sources 把 registry 中运行时不会加载的用户模型也算作已启用，counts.e… | app/server.py:2405-2428, 2659-2664 | 未逐项修 / 少量顺带 |
| `S2-04` | 当前设置模型用子串匹配去重 registry/用户模型：把名字更长的另一个模型误当成“当前设置”，当前模型不会登记进融合 | app/server.py:2244-2254, 2448-2456 | 未逐项修 / 少量顺带 |
| `S2-05` | 多步回滚历史在切换 fusion_sources / model_registry 目标时被静默丢弃，之前的改动再也无… | app/server.py:2155-2182 | 未逐项修 / 少量顺带 |
| `S2-06` | 环境变量和本地配置里都已有 Key 时，仅勾选“允许此页配置覆盖环境变量”仍强制重新输入 Key | app/server.py:1673-1674 | 未逐项修 / 少量顺带 |
| `S2-07` | 仅由环境变量提供的“当前设置”模型被合成为 enabled 的来源并计入 counts.enabled，但尚未持久化，… | app/server.py:2441-2488, 2659-2664 | 未逐项修 / 少量顺带 |
| `S2-08` | 融合页免责声明写死“当前 config 默认启用 kimi_vlm”，kimi_in_default_fusion 也… | app/server.py:2634-2638, 2655 | 未逐项修 / 少量顺带 |
| `S2-09` | 换模型保存设置时内部把 fusion 配置写了两次，.bak 被后一次写前快照覆盖成中间态：旧模型和新模型同时 ena… | app/server.py:2292-2334 | 未逐项修 / 少量顺带 |
| `S2-10` | registry 用户模型同时有旧 weight 字段时，页面显示和历史权重读 weight_for_fusion，运… | app/server.py:1265-1269, 2878-2885 | 未逐项修 / 少量顺带 |
| `S2-11` | /api/settings/test 仍裸用 urllib.request.urlopen：不按内网直连策略绕代理，且… | app/server.py:1765 | 未逐项修 / 少量顺带 |
| `S2-12` | /api/twin 对非对象 JSON（如数组）直接 data.get，抛 AttributeError 返回 500… | app/server.py:1547-1549 | 未逐项修 / 少量顺带 |
| `S2-13` | Host/Origin 防护仍接受 Origin: null，且 prompt_templates/copy 仍允许无… | app/server.py:1522-1526, 1870-1872 | 未逐项修 / 少量顺带 |

#### A.4.16 server3｜服务端 API 3 / 版本 / 登记表（P2 8 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S3-03` | /api/alerts?limit=200 实际最多只返回 50 条；limit=0 反而返回 1 条 | app/server.py:3923-3939；src/mainpath_wiring_r884.py:531-555 | 未逐项修 / 少量顺带 |
| `R896-S3-04` | 网关“真实调度候选”预览忽略调度停用与尝试预算，fallback_chain 还列出不会被调用的候选 | app/server.py:3323-3392；src/llm.py:1052-1061；src/dispatcher_llm_r884.py:121-125,442-460；src/model_dispatcher_r880.py:799-830,853 | 未逐项修 / 少量顺带 |
| `R896-S3-05` | YOLO 纠错台账并发保存丢记录（30 线程只剩 2 条）——r883 P3-10 仍存在 | app/server.py:3987-3988,4001-4093；src/continuous_learning.py:123-132,134-174 | 未逐项修 / 少量顺带 |
| `R896-S3-06` | /api/inventory 的 aliases 含非字符串时抛 AttributeError，被当成 500 服务器… | app/server.py:4374-4390；src/lab_memory.py:124-125 | 未逐项修 / 少量顺带 |
| `R896-S3-07` | 通用/专用“待复核队列”仍是两套成员口径；加一个筛选反而会多出非待办事件（r883 P2-6 仍存在） | app/server.py:3853-3865,3869-3880；src/events.py:375-376；src/human_review_loop.py:208-242；ui/index.html:3264-3267 | 未逐项修 / 少量顺带 |
| `R896-S3-08` | 专用复核队列把“本页条数”当总数：超过 200 条永远显示 200，且没有分页/加载更多 | app/server.py:3869-3880；src/human_review_loop.py:208-242；ui/index.html:3284-3285 | 未逐项修 / 少量顺带 |
| `R896-S3-09` | /api/evidence/verify 的“去路径”清洗只删 key 不清值，错误 detail 可带回本机绝对路径 | app/server.py:3898-3921；src/shadow_evidence_store.py:414-424 | 未逐项修 / 少量顺带 |
| `R896-S3-10` | 非法 camera_id 被静默换成“本次上传独立 scope”，同一摄像头的连续帧防抖悄悄失效 | app/server.py:3736-3739；src/mainpath_wiring_r884.py:485-493 | 未逐项修 / 少量顺带 |

#### A.4.17 server4｜服务端 API 4 / 记录 / benchmark（P2 14 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S4-03` | 共享单例 CostTracker 的 execution bucket 被并发 start_execution 重置，… | app/server.py:4545-4553,4596,5155-5158,4952 | 未逐项修 / 少量顺带 |
| `R896-S4-04` | 视频/评测 job 响应泄漏本机绝对路径（只剥了 frame_path） | app/server.py:5251-5253,5391-5398 (上游 src/video_analyzer_r876.py:643-685) | 未逐项修 / 少量顺带 |
| `R896-S4-05` | 监控流「抓一帧」固定文件名：第二次抓取覆盖第一次，frame_url 永远相同 | app/server.py:5500-5515 (上游 src/stream_ingest_r876.py:1244,1299-1301) | 未逐项修 / 少量顺带 |
| `R896-S4-06` | /api/stream/snapshot 对非法 URL 回 500，而 probe 回 200、start 回 20… | app/server.py:5496-5506 (上游 src/stream_ingest_r876.py:1283,431) | 未逐项修 / 少量顺带 |
| `R896-S4-07` | 4 个 POST 端点不校验 JSON 顶层是 dict：传数组 → AttributeError 500 | app/server.py:4854-4856,5473-5475,5495-5497,5531-5533 | 未逐项修 / 少量顺带 |
| `R896-S4-08` | 视频/流/评测产物无任何留存上限或清理：内存 prune 不删盘，坏上传也永久落盘 | app/server.py:4555-4564,5297-5307,5554,5208-5244,5500-5502 | 未逐项修 / 少量顺带 |
| `R896-S4-09` | 历史索引 history_r893.jsonl 只写没读；三类 job 只存内存，重启后全部 404 | app/server.py:4531-4533,5229-5247,5269-5276,5400-5407,5660-5667 | 未逐项修 / 少量顺带 |
| `R896-S4-10` | PDF 缓存只按 report mtime + 原路径原地写：模板/图片变了仍给旧 PDF，失败/并发可留下坏文件 | app/server.py:5751-5765 (上游 src/report_pdf_r875.py:1167-1171,1123-1126) | 未逐项修 / 少量顺带 |
| `R896-S4-11` | 监控流「停止」在采集阶段完全无效，最多要等 36 秒；接口却先回 ok | app/server.py:5556-5610,5669-5678 | 未逐项修 / 少量顺带 |
| `R896-S4-12` | PDF「待人工复核」仍用 needs_review，不用 pending_review | src/report_pdf_r875.py:883,1344,1352-1353 (对照 641-643) | 未逐项修 / 少量顺带 |
| `R896-S4-13` | 时间线只按数组相邻判断连续，丢帧/时间跳变仍合并成持续风险 | src/video_analyzer_r876.py:486-518 (联动 src/stream_ingest_r876.py:1257-1258) | 未逐项修 / 少量顺带 |
| `R896-S4-14` | _box_to_percent 以 max&lt;=1.5 猜归一化：小图左上角像素框被画成全图 | src/report_pdf_r875.py:519-527 | 未逐项修 / 少量顺带 |
| `R896-S4-15` | PDF 的 resolve_report_image 仍接受报告里任意绝对路径图片并嵌入 | src/report_pdf_r875.py:390-425 | 未逐项修 / 少量顺带 |
| `R896-S4-16` | generate_pdf 先 unlink 旧 PDF，失败会丢上一份；盖章临时名固定 | src/report_pdf_r875.py:1167-1171,1123-1126 | 未逐项修 / 少量顺带 |

#### A.4.18 ui1｜UI 1 / 首屏、设置与豁免（P2 15 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI1-03` | 上传入口未在素材旁说明素材会发给哪个云端服务商 | ui/index.html:988-1020 (context-only: 1552) | 未逐项修 / 少量顺带 |
| `UI1-04` | 纠错表单允许「实际正常（误报）」+「高风险」等自相矛盾组合并原样入库 | ui/index.html:1320-1338 (cross: ui/index.html:5821-5823; app/server.py:4139-4228; src/self_evolution.py:166-185) | 未逐项修 / 少量顺带 |
| `UI1-05` | 纠错说明无 maxlength=500，服务端会拒绝但前端不提示长度 | ui/index.html:1340-1342 (compare 1261; app/server.py:4156-4157) | 未逐项修 / 少量顺带 |
| `UI1-06` | 纠错人没有可见输入框，填完说明后才被 window.prompt() 拦一道 | ui/index.html:1312-1346 (cross: ui/index.html:5809-5812) | 未逐项修 / 少量顺带 |
| `UI1-07` | 默认「只看待复核队列」与状态筛选互斥；「处理待复核」按钮不清旧筛选 | ui/index.html:1214-1234 (cross: ui/index.html:3261-3266, 3337, 3790-3793) | 未逐项修 / 少量顺带 |
| `UI1-08` | 顶栏面包屑在 390px 折成两行、320px 一字一行并溢出 55px 顶栏 | ui/index.html:116-121, 640, 661-712 | 未逐项修 / 少量顺带 |
| `UI1-09` | 11 个表单控件没有程序化可访问名称（label 未 for、也未包裹） | ui/index.html:1158-1202, 1314-1343 | 未逐项修 / 少量顺带 |
| `UI1-10` | 页脚/分组标题/placeholder 小字对比度 3.89 / 3.57 / 3.13，低于 4.5 | ui/index.html:100, 220, 228 | 未逐项修 / 少量顺带 |
| `UI1-11` | role=tablist 下直接放非 tab 的分组标题与 .nav-bottom 包裹层 | ui/index.html:875-891 | 未逐项修 / 少量顺带 |
| `UI1-12` | 试剂登记与纠错反馈的结果区没有 aria-live，读屏用户听不到成功/失败 | ui/index.html:1204, 1345 (compare 1238, 1268, 1309) | 未逐项修 / 少量顺带 |
| `UI1-13` | 监控流 URL 用 text 输入框且 placeholder 明示 user:pass@，明文密码停留在页面 | ui/index.html:1124, 1128 (cross: ui/index.html:5250-5252) | 未逐项修 / 少量顺带 |
| `UI1-14` | 首屏「当前 .env 模型 GLM-4V-Flash bbox 0.0000」等准确率是写死的，不会随配置更新 | ui/index.html:960-962 (cross: app/server.py:216, 263, 611-614) | 未逐项修 / 少量顺带 |
| `UI1-15` | 同一设置页对「统筹调度 AI」一次说可用、一次说没有消费端 | ui/index.html:1404, 1434 (also 1432) | 未逐项修 / 少量顺带 |
| `UI1-16` | 「模型评测」默认基准仍是已宣告作废的旧 GT 439，与 852 框准确率表不可比 | ui/index.html:1359, 1376 (also 1354, 962; app/server.py:5028-5032) | 未逐项修 / 少量顺带 |
| `UI1-17` | 没有跳转到主内容的 skip link，键盘用户每次要穿过 12 个导航 tab | ui/index.html:865-911, 918 | 未逐项修 / 少量顺带 |

#### A.4.19 ui2｜UI 2 / 总览、模型面板与版本（P2 10 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI2-02` | 融合开关/调权/回滚后网关摘要不刷新，同弹窗两个「已启用 N 路」/权重合计自相矛盾 | ui/index.html:2970-3043, 2785-2825 | 未逐项修 / 少量顺带 |
| `UI2-03` | 保存设置成功但 fusion_user_model 持久化失败被吞，仍提示「设置已保存」 | ui/index.html:2438-2450 | 未逐项修 / 少量顺带 |
| `UI2-04` | 设置表单无脏保护：切 tab 重新拉设置/迟到的 GET 回填会清掉已输入的 API Key 与模型 | ui/index.html:2368-2379, 2410-2411, 3193 | 未逐项修 / 少量顺带 |
| `UI2-05` | AI 透明快照加载失败仍显示旧快照且不提示；无并发序号；指引卡一直「正在检测」 | ui/index.html:2551-2556, 2504, 2513-2540 | 未逐项修 / 少量顺带 |
| `UI2-06` | 融合写操作忽略 audit_error，界面仍宣称每次改动都记审计 | ui/index.html:2983, 3013-3015, 3037 | 未逐项修 / 少量顺带 |
| `UI2-07` | 权重保存/展示按 2 位小数，服务端按 4 位存：0.333 实际存 0.333 却显示 0.33 | ui/index.html:3014-3015, 2616 | 未逐项修 / 少量顺带 |
| `UI2-08` | 开关值未变（changed=[]/applied=false）时仍提示「已写入…写前已备份」 | ui/index.html:2983 | 未逐项修 / 少量顺带 |
| `UI2-09` | 没有「清除已保存 API Key」入口：留空=保留，撤销凭据只能手改 config | ui/index.html:2410-2411 | 未逐项修 / 少量顺带 |
| `UI2-10` | loadModelRef 清空 fusionDraft：点刷新/重开弹窗会静默丢未保存的权重输入 | ui/index.html:2950-2952, 3054, 3819-3821, 3831-3834 | 未逐项修 / 少量顺带 |
| `UI2-11` | 测试连接/保存设置只禁用被点的按钮，两请求可并发、提示互相覆盖 | ui/index.html:2429-2431, 3809-3810 | 未逐项修 / 少量顺带 |

#### A.4.20 ui3｜UI 3 / 上传、分析与 bbox（P2 14 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI3-05` | runTwin 没有请求序号/报告绑定，也无防重：旧报告的推演结果可以写进新报告的 twinBox，连点会重复请求 | ui/index.html:4193-4229（清空点 2097, 2133） | 未逐项修 / 少量顺带 |
| `UI3-06` | 「确认并应用这条纠错」失败时，整张待确认卡被错误横幅替换，批准入口消失且无法原地重试 | ui/index.html:3745-3760, 3727-3743 | 未逐项修 / 少量顺带 |
| `UI3-07` | 待确认的 YOLO 纠错只在内存 state.bboxCorrection；切走 bbox tab 再回就清空，后端有… | ui/index.html:3540-3544, 3195, 3709, 3752（后端 app/server.py:3990-3999） | 未逐项修 / 少量顺带 |
| `UI3-08` | 列表「一键复核」与详情表单复核没有共享互斥，同一事件可同时在两条路径 POST，乱序响应把详情写回旧状态 | ui/index.html:3375-3387, 3504-3524 | 未逐项修 / 少量顺带 |
| `UI3-09` | openEvent 的响应还要求事件仍在当前筛选结果中，否则静默丢弃；打开失败也只写到列表顶部的 eventSumma… | ui/index.html:3414-3434 | 未逐项修 / 少量顺带 |
| `UI3-10` | 413 的专用人话错误映射是死代码：api() 对 413 抛的 Error 不带 status，最终落到「系统内部出… | ui/index.html:4328, 1998-2000（见 4341, 4357-4362） | 未逐项修 / 少量顺带 |
| `UI3-11` | 「三步开始」的折叠状态在已接入→未接入(或离线)时卡住：折叠着、展开按钮又被 hidden，三步与操作按钮再也展开不了 | ui/index.html:4377-4397, 356, 4368-4374 | 未逐项修 / 少量顺带 |
| `UI3-12` | 试剂登记成功后只清「名称/备注」，别名、存放位置、危害类别、形态、登记人全留着；登记下一条时会把上一条的别名/柜位一起… | ui/index.html:3158-3160, 3144-3153, 3110-3117 | 未逐项修 / 少量顺带 |
| `UI3-13` | 切换「服务商」下拉会无提示覆盖用户手填的 base_url / 模型名 / 图片格式 | ui/index.html:3864-3876 | 未逐项修 / 少量顺带 |
| `UI3-14` | 提示词模板编辑器的未保存内容会被「新建我的模板/编辑/复制」直接覆盖，关闭弹窗(Esc)无未保存提示 | ui/index.html:3995-4028, 4157-4163, 4138-4145, 4094, 4182-4185 | 未逐项修 / 少量顺带 |
| `UI3-15` | /api/analyze 没有超时、AbortController 或取消按钮；请求挂住时 runBtn 永久 dis… | ui/index.html:4498-4534, 2043-2049（api 1991-2011 无 timeout） | 未逐项修 / 少量顺带 |
| `UI3-16` | 事件列表无分页/加载更多，只拿后端默认 limit=200；超过 200 条后旧事件不可达且计数被截断不提示 | ui/index.html:3260-3271, 3287-3289（app/server.py:3849-3851, 3869-3873） | 未逐项修 / 少量顺带 |
| `UI3-18` | loadInventory 失败时只换列表文案，不清 invWarnings，旧相容性提醒留在「登记表读取失败」下面 | ui/index.html:3097-3104, 3131-3138 | 未逐项修 / 少量顺带 |
| `UI3-19` | YOLO 纠错提交/批准的响应没有帧/报告序号保护，切帧后旧帧的「待确认」卡仍会显示（且卡片不标帧名） | ui/index.html:3697-3725, 3745-3760, 3727-3742, 3800, 3571-3592 | 未逐项修 / 少量顺带 |

#### A.4.21 ui4｜UI 4 / 结果、记录与轮询（P2 17 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI4-04` | setInterval 轮询没有在途/代次保护，慢响应可把已完成界面回退或覆盖任务指针 | ui/index.html:5006/5022、5176、5315（并 5310-5322） | 未逐项修 / 少量顺带 |
| `UI4-05` | 编辑一个已停用的模型档案并保存，会静默重新启用它 | ui/index.html:4677-4678（对照 src/model_profiles_r888.py:1019-1027、1084） | 未逐项修 / 少量顺带 |
| `UI4-06` | 编辑档案时把 protocol 选回「auto」保存不会生效（该选项是死控件） | ui/index.html:4679-4680、4649（对照 app/server.py:4799、src/model_profiles_r888.py:988-1000） | 未逐项修 / 少量顺带 |
| `UI4-07` | 「我的分析记录」固定只取 50 条且无分页/加载更多，却把返回条数写成「共 N 条」 | ui/index.html:5335、5339（对照 app/server.py:5703-5721、src/report_pdf_r875.py:1401-1402） | 未逐项修 / 少量顺带 |
| `UI4-08` | 视频分析失败后，等待区仍停在「正在分析素材 / 分析结束后会自动显示结果」 | ui/index.html:5142-5147、5177-5183（并 2123） | 未逐项修 / 少量顺带 |
| `UI4-09` | 离线演示的「下载 PDF」仍可点，但打开的是不存在的后端 API | ui/index.html:5375-5379、2130（并 6044、2296） | 未逐项修 / 少量顺带 |
| `UI4-10` | 离线模式下面板 loader 的离线分支成了死代码：档案/评测/监控流/记录一直显示「正在读取…」 | ui/index.html:3193-3198（并 4590、4871、5237、5332、2274-2278） | 未逐项修 / 少量顺带 |
| `UI4-11` | 点了「停止采集」后，进度标题变成「—」：没有处理 server 的 stopping 状态 | ui/index.html:5301（对照 app/server.py:5669-5678） | 未逐项修 / 少量顺带 |
| `UI4-12` | refreshVersions 吞掉错误/不查 res.ok，失败时版本页把「未过闸门·不可晋升」当成事实显示 | ui/index.html:5875-5886、5889-5899 | 未逐项修 / 少量顺带 |
| `UI4-13` | 服务端 Markdown 下载失败时静默退化为前端简化版，用户不知道报告少了执行过程/工具证据 | ui/index.html:6007-6028 | 未逐项修 / 少量顺带 |
| `UI4-14` | 花费汇总失败被完全吞掉，顶栏花费药丸长期停留在旧值或「—」，15 秒轮询永不报错 | ui/index.html:4852-4859（并 905、2278-2279） | 未逐项修 / 少量顺带 |
| `UI4-15` | 评测基准配置读取失败后仍可勾确认并开跑：modelsLoaded=false 被当作「可用」 | ui/index.html:4887、4978-4980（并 4870-4875） | 未逐项修 / 少量顺带 |
| `UI4-16` | 「保存并测试连接」分支把保存警告（含旧 Key 被清除/档案被停用）丢掉了 | ui/index.html:4692-4699（并 4705-4712） | 未逐项修 / 少量顺带 |
| `UI4-20` | 花费药丸把 0 和小钱显示成六位小数（本次 est. $0.000000） | ui/index.html:4563-4567、4860-4866 | 未逐项修 / 少量顺带 |
| `UI4-21` | 评测完成（done）后标题仍写「评测运行中」，只有小字进度加「（完成）」 | ui/index.html:5004、5014-5028 | 未逐项修 / 少量顺带 |
| `UI4-22` | 新档案表单：预设不填名称；校验红条「请填写名称。」出现在卡片顶部、离名称框很远且换预设后不消失 | ui/index.html:4672-4676、4664-4671（并 HTML 1405、1411） | 未逐项修 / 少量顺带 |
| `UI4-23` | analyze 响应中的 event_error / markdown_warning 从未在 UI 显示：事件入库失… | ui/index.html:5512-5521、5586-5606（全文件无 event_error 字样；对照 app/server.py:3825-3836） | 未逐项修 / 少量顺带 |

#### A.4.22 video｜视频 / 监控流（P2 18 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `VID-02` | 只有用户名（无冒号）的 userinfo token 完全不脱敏；to_dict() 还返回原始 username | src/stream_ingest_r876.py:277-285,376-390,305-318 | 未逐项修 / 少量顺带 |
| `VID-03` | grab_frames 先开 capture、后建目录；mkdir 失败时 capture 永不 release | src/stream_ingest_r876.py:1200-1202,1212-1264 | 未逐项修 / 少量顺带 |
| `VID-04` | grab_frames(prefix=...) 不净化，../ 前缀可把帧写到 out_dir 外（CLI 暴露 --… | src/stream_ingest_r876.py:1111-1118,1244; scripts/stream_probe_r876.py:276,183 | 未逐项修 / 少量顺带 |
| `VID-05` | ffprobe 可读但 cv2 抽不到帧时 error 为空，前端只显示「请求失败（HTTP 200）」 | src/stream_ingest_r876.py:1058-1069,1048-1051; app/server.py:5488; ui/index.html:5257-5260 | 未逐项修 / 少量顺带 |
| `VID-06` | video_tracking 在引擎构造 / probe / reset 抛错时泄漏已打开的 VideoCapture | src/video_tracking.py:76,81-95,96-130 | 未逐项修 / 少量顺带 |
| `VID-07` | 离线视频分析没有取消 / 停止 / 总超时；线程池必须等全部帧跑完 | src/video_analyzer_r876.py:560-635,613,623,626; app/server.py:5280-5384 | 未逐项修 / 少量顺带 |
| `VID-08` | PDF 默认只列 8 条发现、6 条建议，截断无任何提示 | src/report_pdf_r875.py:788-789,811-818,921-970 | 未逐项修 / 少量顺带 |
| `VID-09` | analyze_video(fps=0) 在参数校验前先 1.0 / fps -&gt; ZeroDivisionError | src/video_analyzer_r876.py:588-590,136-142; scripts/video_analyze_r876.py:49 | 未逐项修 / 少量顺带 |
| `VID-10` | 容器 native_fps=0 时把帧序号当秒：逐帧取 120 帧却标成 0–119 秒 | src/video_analyzer_r876.py:199-206,170-171 | 未逐项修 / 少量顺带 |
| `VID-11` | measured_fps 用未取整 wall 算、wall_s 只留 3 位；快 mock 下两字段对不上且测试偶发失败 | src/video_analyzer_r876.py:638,660-665; tests/test_video_analyzer_r876.py:197 | 未逐项修 / 少量顺带 |
| `VID-12` | grab_frames(max_seconds=...) 不是硬上限：read() 可阻塞到 read_timeout… | src/stream_ingest_r876.py:1136,1146-1148,1205-1221,1260-1264 | 未逐项修 / 少量顺带 |
| `VID-13` | 时间线只按列表相邻判断连续；丢帧/时间跳变仍合并成持续风险（r883 P2-13 仍存在） | src/video_analyzer_r876.py:477-519; src/stream_ingest_r876.py:1257-1258,223-224,184-186 | 未逐项修 / 少量顺带 |
| `VID-14` | PDF「待人工复核」仍用 needs_review，未用 pending_review（r883 P2-7 仍存在） | src/report_pdf_r875.py:631-643,883,1344,1352-1353 | 未逐项修 / 少量顺带 |
| `VID-15` | _box_to_percent 仍以 max&lt;=1.5 猜归一化；小图/退化像素框被画成全图（r883 P3-4 仍存… | src/report_pdf_r875.py:519-527 | 未逐项修 / 少量顺带 |
| `VID-16` | resolve_report_image 仍接受报告里任意绝对路径图片并嵌入（r883 P3-5 仍存在） | src/report_pdf_r875.py:390-425,440-489 | 未逐项修 / 少量顺带 |
| `VID-17` | generate_pdf 仍先 unlink 旧 PDF 再打印；盖章临时名仍固定（r883 P3-6 仍存在） | src/report_pdf_r875.py:1166-1171,1123-1127,1093-1135; app/server.py:5755-5788 | 未逐项修 / 少量顺带 |
| `VID-18` | 帧目录默认按 stem / 秒级时间戳共用并 cleanup，同名/并发互删互覆盖（r883 P3-13 仍存在） | src/video_analyzer_r876.py:153-160,222; src/stream_ingest_r876.py:1095-1098,1201,1244,1300-1301 | 未逐项修 / 少量顺带 |
| `VID-19` | probe/pull_once 的「不抛异常」契约被畸形 URL / 非正超时打破；snapshot 最终 500 | src/stream_ingest_r876.py:929-930,1282-1283,1298-1303; app/server.py:5496-5506 | 未逐项修 / 少量顺带 |

#### A.4.23 w3_bridge｜持续学习 / YOLO 导出（P2 15 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-BR-02` | export_yolo_dataset 不是事务性的：中途失败留下非空输出目录，重试永远被 FileExistsErr… | src/continuous_learning.py:244-246, 270-286 | 未逐项修 / 少量顺带 |
| `W3-BR-03` | CorrectionRecord.from_dict 对缺失 correction_id 不补默认 ID，多条旧记录共… | src/continuous_learning.py:99（from_dict）与 :161-168（_set_status 按 id 查找） | 未逐项修 / 少量顺带 |
| `W3-BR-04` | ImageCropper.crop 直接把区域存成 JPEG，RGBA/P 等带透明通道的 PNG 会让裁剪工具必然失败 | src/tools.py:280-285（ImageCropper.crop） | 未逐项修 / 少量顺带 |
| `W3-BR-05` | CaseMemory.retrieve(limit=0) 返回全部匹配：matched[-0:] 等于 matched… | src/tools.py:131-136（CaseMemory.retrieve） | 未逐项修 / 少量顺带 |
| `W3-BR-06` | focused_review 的 _hit 对 explicit reagent/packaging/bulging/… | src/focused_review.py:173-187（_hit 的 4 个早返回）对比 :140-142, 163-165 | 未逐项修 / 少量顺带 |
| `W3-BR-07` | crop_ocr_reentry 同时给 bbox_xyxy 与 bbox_norm_xyxy 且没写 bbox_sp… | src/crop_ocr_reentry.py:81-84（_normalize_pixel_bbox） | 未逐项修 / 少量顺带 |
| `W3-BR-08` | OCR placeholder 过滤用整行子串匹配：标签 'Nonene' 因包含 'none' 被判占位符，真实 O… | src/crop_ocr_reentry.py:37-40（_PLACEHOLDER_TOKENS）与 :144-145 | 未逐项修 / 少量顺带 |
| `W3-BR-09` | independence_note 只在同名字段间比较：credential 与 credential_ref（或 h… | src/claim_disagreement.py:201-203（_IDENTITY_AXES）与 :214-224（逐 raw_key 比较） | 未逐项修 / 少量顺带 |
| `W3-BR-10` | independence_note 对非 Mapping 或只有 provider 的稀疏元数据也返回 indepen… | src/claim_disagreement.py:225-229 | 未逐项修 / 少量顺带 |
| `W3-BR-11` | pipeline_gate 用 bool(cfg['enabled'])：字符串 'false'/'0' 反被当成开启… | src/claim_disagreement.py:231-235 | 未逐项修 / 少量顺带 |
| `W3-BR-12` | AnalysisReport.summary().high_risk 把 rejected/simulated 的高… | src/models.py:174（summary high_risk） | 未逐项修 / 少量顺带 |
| `W3-BR-13` | apply_rule_reentry 采纳规则候选时，规则候选的默认 location='unknown' 会覆盖原… | src/second_opinion_facts_bridge.py:233（new.location 赋值）；对照 src/risk_rules.py:1055 | 未逐项修 / 少量顺带 |
| `W3-BR-14` | storage_sidecar._bbox_number 对超大整数调用 math.isfinite 抛 Overfl… | src/storage_sidecar.py:57-61（_bbox_number） | 未逐项修 / 少量顺带 |
| `W3-BR-15` | storage_sidecar.load_sidecar 没捕获 UnicodeDecodeError：非 UTF-8… | src/storage_sidecar.py:211-214（load_sidecar 读文件） | 未逐项修 / 少量顺带 |
| `W3-BR-16` | needs_human_review 被无条件计数为 hit，绕过 trigger_policy 先烧一次 Tier2… | src/selective_escalation.py:127-149（rc 追加 needs_human_review、hits += 1）与 :148-164 | 未逐项修 / 少量顺带 |

#### A.4.24 w3_eval｜校准 / 评测 / 一致性 / 置信门（P2 18 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EV-11` | 外部一致性实验的“逐模型预测分布”用全部成功调用计数，不按主结果的 complete-case ids 过滤，分母与… | src/external_agreement.py:385-389, 407-414 | 未逐项修 / 少量顺带 |
| `W3-EV-12` | evaluate 的 --names 不校验数量/唯一性：同名实验（或同为 reports 的目录）在 out-jso… | src/evaluate.py:664-676 | 未逐项修 / 少量顺带 |
| `W3-EV-13` | TOOL_MANIFEST 明说“没有 reason 的申请会被视为无效”，execute_all 却照常执行并 ok… | src/toolkit.py:49-50, 171-182 | 未逐项修 / 少量顺带 |
| `W3-EV-14` | read_text 的 min_score 只在第一次创建 OCR 引擎时生效，后续请求换阈值被静默忽略 | src/toolkit.py:268-275 | 未逐项修 / 少量顺带 |
| `W3-EV-15` | crop_region 对带 alpha 的 PNG 截图必崩：RGBA region 直接 save 成 JPEG | src/toolkit.py:209; src/tools.py:280-285 | 未逐项修 / 少量顺带 |
| `W3-EV-16` | toolkit 的通用 COCO 回退权重硬编码本机绝对路径，换机/… | src/toolkit.py:540-543 | 未逐项修 / 少量顺带 |
| `W3-EV-17` | execute_all 对单轮第 5 个及以后请求直接切片丢弃，既不执行也不反馈 | src/toolkit.py:167-183 | 未逐项修 / 少量顺带 |
| `W3-EV-18` | lab_yolo 专家路由路径完全不应用 HardOverrideMap，人工硬覆盖只在单模型路径生效 | src/lab_yolo.py:241-260, 375-390 | 未逐项修 / 少量顺带 |
| `W3-EV-19` | 低置信度复核队列只追加且到 1MB 就永久拒写，没有轮转/出队/去重；CLI 只能读，队列会变成废纸 | src/lab_yolo.py:288-299 (对比 src/main.py:153-174) | 未逐项修 / 少量顺带 |
| `W3-EV-20` | 专家路由在本 checkout 没有权重且所有分支 eager 加载：一个分支缺失会拖垮整个路由；回退后 _error… | src/lab_yolo.py:214-238, 362-366 | 未逐项修 / 少量顺带 |
| `W3-EV-21` | nms=False 不只关去重，还提前 return 一并跳过 generic vessel 抑制 | src/lab_yolo.py:312-313, 331-347 | 未逐项修 / 少量顺带 |
| `W3-EV-22` | Qwen3VLAdapter 构造 LLM 时丢弃 settings.provider，自定义 Anthropic 兼… | src/model_zoo.py:290-300; src/llm.py:678-692 | 未逐项修 / 少量顺带 |
| `W3-EV-23` | “统一多模型适配层”实际只有 Qwen 可用；其余 6 个注册适配器只是假设后端有模块级 predict 的骨架 | src/model_zoo.py:126-181, 259-327 | 未逐项修 / 少量顺带 |
| `W3-EV-24` | calibration 把 abstain 标签当风险正例，而 evaluate 明确排除；两套评测口径不一致 | src/calibration.py:255, 286, 310-312 | 未逐项修 / 少量顺带 |
| `W3-EV-25` | McNemar / paired_bootstrap 遇到不同长度输入静默截断到较短者，不报错也不按样本 ID 对齐 | src/calibration.py:148-152, 177-182 | 未逐项修 / 少量顺带 |
| `W3-EV-26` | calibration._load_run 静默吞掉损坏报告，并让 normalize 后的重名 sample_id… | src/calibration.py:212-218 | 未逐项修 / 少量顺带 |
| `W3-EV-27` | external_agreement CLI 不校验 --models/--limit：空 models 可产出全 N… | src/external_agreement.py:116-118, 355-361, 385-389 | 未逐项修 / 少量顺带 |
| `W3-EV-28` | 置信门对非 Mapping 的 violations/class_check 单元直接当空，畸形 guard 可得 c… | src/abstention_confidence_gate.py:393-400, 518-521 | 未逐项修 / 少量顺带 |

#### A.4.25 w3_exp｜经验数据集 / few-shot / 消融（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EXP-06` | record_correction 不更新 manifest.json：每次纠错后 manifest 的 sha256… | src/experience_dataset.py:808-840（对照 build() 的 manifest 写入 748-795、summary() 843-863） | 未逐项修 / 少量顺带 |
| `W3-EXP-07` | stratified_limit 不保证数量：--limit 1~5 实际返回 6 条，limit=16/20 返回… | src/experience_eval.py:76-103（配额 92-99、切片 100-103） | 未逐项修 / 少量顺带 |
| `W3-EXP-08` | experience_eval.render_markdown 写死「分母恒为 43」「全部 6 类」「43 张图里多… | src/experience_eval.py:342-346、401-402 | 未逐项修 / 少量顺带 |
| `W3-EXP-09` | evolution_v2._macro_f1 把 RISK_TYPES 写死成 5 类（漏掉白名单里的 packagi… | src/evolution_v2.py:36-43、226-244、265-276；对照 src/evaluate.py:41、293-303、344-346 | 未逐项修 / 少量顺带 |
| `W3-EXP-10` | few-shot 的配对 bootstrap 先丢掉所有失败行再算 CI/verdict，和表格 accuracy（失… | src/experiment_fewshot.py:847-891（860-868 过滤 ok、取交集）；对照 score()（experience_eval.py:195-198） | 未逐项修 / 少量顺带 |
| `W3-EXP-11` | experience_eval._verdict 的显著性闸门只看 accuracy CI：McNemar 显著仍写「… | src/experience_eval.py:525-537（对照 401 的说明、389-390 的调用） | 未逐项修 / 少量顺带 |
| `W3-EXP-12` | build_correction_records 文档承诺的 image_available 字段从未输出，纠错集也没… | src/experience_dataset.py:638-664（docstring 642-643） | 未逐项修 / 少量顺带 |

#### A.4.26 w3_lab｜试剂 / 实验室物品 / PPE（P2 9 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-LAB-11` | merge_frame_states 只按 phase 聚合：同帧两个 Homo 容器被并成一个，frames_see… | src/chemical_phase.py:79-94 | 未逐项修 / 少量顺带 |
| `W3-LAB-12` | KnowledgeBase.ensure_built 只监控 6 个来源中的 3 个，规则/dev 标注/视觉模型更新… | src/knowledge_base.py:252-265 | 未逐项修 / 少量顺带 |
| `W3-LAB-13` | ppe_zoom 模块文档写「默认 true」，enabled() 实际默认关闭：操作者放任配置时头部复核根本不跑 | src/ppe_zoom.py:9-11, 30-43 | 未逐项修 / 少量顺带 |
| `W3-LAB-14` | chemical_phase 的 available 只看权重文件是否存在；加载/推理错误被吞成 []，报告仍写 ch… | src/chemical_phase.py:22-24, 44-52（另 30-42） | 未逐项修 / 少量顺带 |
| `W3-LAB-15` | PPE 豁免函数接受 policy 参数但从不读取：传入自定义 policy 或改 JSON 都不影响豁免行为 | src/ppe_exemption_policy.py:21-25, 38-67, 75-113 | 未逐项修 / 少量顺带 |
| `W3-LAB-16` | visual_risk_types 对空列表/全非法配置静默回退到全部 7 个视觉类型：想关掉反而全开 | src/risk_registry.py:47-56 | 未逐项修 / 少量顺带 |
| `W3-LAB-17` | 跟踪事件「进入限制区域/区域停留」被统一映射成 spill_or_obstruction，用户看到的风险名会是「洒漏或… | src/risk_registry.py:30-36 | 未逐项修 / 少量顺带 |
| `W3-LAB-18` | 头部裁剪图落在共享固定临时目录且从不清理：人脸图长期残留、同名 stem 互相覆盖 | src/ppe_zoom.py:130-135（调用 src/pipeline.py:448-453） | 未逐项修 / 少量顺带 |
| `W3-LAB-19` | prelabel_clean 只对 person 放宽，不按文档放宽 lab coat；满框白大褂仍被 0.55 面积… | src/prelabel_clean.py:8-12, 55-58 | 未逐项修 / 少量顺带 |

#### A.4.27 w3_misc｜区域 / 证据规则 / 登记表（P2 17 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-MISC-05` | _NEGATIVE_RE 的单字「无/非」任意位置命中：「通风橱1，无异常」→ unknown | src/zone_registry.py:22-25,191 | 未逐项修 / 少量顺带 |
| `W3-MISC-06` | 中文数字解析 _chinese_number 对「十十号/二十十号」抛 KeyError，normalize_loca… | src/zone_registry.py:30-31,34-41,46 | 未逐项修 / 少量顺带 |
| `W3-MISC-07` | 精确匹配按 id→name→alias 三索引依次短路，同名跨索引冲突不判 ambiguous | src/zone_registry.py:194-199 | 未逐项修 / 少量顺带 |
| `W3-MISC-08` | post_arbitration 只有一个槽：多步后处理互相覆盖，早一步的 source/before/after 丢… | src/post_arbitration_audit.py:71-76,101-106,121-127；调用 pipeline.py:467-476→511-518 与 411→840-846 | 未逐项修 / 少量顺带 |
| `W3-MISC-09` | match_rule 只返回第一个命中规则，apply_rules 再按 enabled 过滤 → 启 R4/R5 时… | src/evidence_rules.py:47-66,82-85 | 未逐项修 / 少量顺带 |
| `W3-MISC-10` | apply_rules 非幂等：同一 finding 再过一遍会重复追加同一条 uncertainty 并重复计数 | src/evidence_rules.py:86,124 | 未逐项修 / 少量顺带 |
| `W3-MISC-11` | setdefault('bbox_xyxy') 保留已有的空/非法 bbox_xyxy，回填后两字段不一致 | src/evidence_geometry.py:71-81 | 未逐项修 / 少量顺带 |
| `W3-MISC-12` | 文档承诺支持 ppe_checks/spills/obstructions，代码只读 facts.items | src/evidence_geometry.py:3-5,57-64,75-77,88-90 | 未逐项修 / 少量顺带 |
| `W3-MISC-13` | evidence_geometry 无生产调用者，只在离线 dry-run 里生效 | src/evidence_geometry.py:50（全文件） | 未逐项修 / 少量顺带 |
| `W3-MISC-14` | facts 重复 instance_id 时静默取第一条，可能错配框 | src/evidence_geometry.py:58-64 | 未逐项修 / 少量顺带 |
| `W3-MISC-15` | EMPTY_STORE 浅拷贝共享 items 列表：一次删表后的 upsert 会污染全局并传染新登记表 | src/lab_memory.py:57-65,112,124,253 | 未逐项修 / 少量顺带 |
| `W3-MISC-16` | 删除后新增会复用 item_id；更新返回值又缺 item_id | src/lab_memory.py:251-257 | 未逐项修 / 少量顺带 |
| `W3-MISC-17` | load 不校验 items 元素；缺 name 的行读得进但 prompt_block 立即 KeyError | src/lab_memory.py:147-151,219,321-322 | 未逐项修 / 少量顺带 |
| `W3-MISC-18` | 可选字段用 x or old：空串清不掉 storage/hazard/notes | src/lab_memory.py:242-248 | 未逐项修 / 少量顺带 |
| `W3-MISC-19` | 文档说「别名互相包含就更新」，代码只做精确相等，重复条目录 | src/lab_memory.py:205-206 对照 219-220 | 未逐项修 / 少量顺带 |
| `W3-MISC-20` | prompt_block(limit=12) 硬上限：第 13 条起登记了也没有提示词效果 | src/lab_memory.py:315-339 | 未逐项修 / 少量顺带 |
| `W3-MISC-21` | 线程锁不跨进程：Web 请求与 CLI annotate 并发 upsert 仍会丢更新 | src/lab_memory.py:81-95,214-256；src/main.py:229-231；app/server.py:4353-4354 | 未逐项修 / 少量顺带 |

#### A.4.28 w3_shadow｜影子账本 / 传感器融合 / 预测（P2 12 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-SH-07` | evaluate_forecast 对 0 报告不报错：逐类 Brier/ECE 变 NaN，risk_coverag… | src/risk_forecast.py:600-635,645-655,710-722 | 未逐项修 / 少量顺带 |
| `W3-SH-08` | 训练/评估保存的 thresholds 在 RiskForecaster.forecast 中完全没用：上线预测恒用… | src/risk_forecast.py:348-355,372-390,394-420,600-603 | 未逐项修 / 少量顺带 |
| `W3-SH-09` | RiskForecaster.from_dict 不校验 weights 长度与 feature_names 一致，坏… | src/risk_forecast.py:260-267,296-299,394-396,494-502 | 未逐项修 / 少量顺带 |
| `W3-SH-10` | 训练/评估把 labels 缺失的报告当『全正常』负样本，没有覆盖率告警或跳过 | src/risk_forecast.py:561-587,686-693 | 未逐项修 / 少量顺带 |
| `W3-SH-11` | shadow 证据的 source.gate_auto_confirm_allowed 取的是 gate 的 conf… | src/autonomous_risk_shadow.py:318-323 | 未逐项修 / 少量顺带 |
| `W3-SH-12` | 帧级 auto_candidate 分支不校验 gate_frame==rule_reentry_required，与… | src/autonomous_risk_shadow.py:37-45,651-669（关键 661-663） | 未逐项修 / 少量顺带 |
| `W3-SH-13` | _lock 只是实例级 RLock，跨实例/进程无文件锁，并发追加会各自算同一个 next index（r883 仍存… | src/shadow_evidence_store.py:63-81,183-209,211-251,731-763 | 未逐项修 / 少量顺带 |
| `W3-SH-14` | orchestrator 导入失败时的降级哈希口径互相矛盾：append 用 sha(prev+record)，ver… | src/shadow_evidence_store.py:13-20,200-206,311-322 | 未逐项修 / 少量顺带 |
| `W3-SH-15` | verify_review_bindings 吞掉 audit 读取异常：损害触发后 ever_appended 变空… | src/shadow_evidence_store.py:393-408,496-518,636-639；verify_ledger 不调用 verify_audit（301-336） | 未逐项修 / 少量顺带 |
| `W3-SH-16` | withdraw mirror 在必填字段校验前 continue，缺 event_id/review_id 的撤回记… | src/shadow_evidence_store.py:427-436,598-625 | 未逐项修 / 少量顺带 |
| `W3-SH-17` | 模型阈值在训练集上按 F1 择优、无验证集/留出，之后又在测试集报告，指标有系统性乐观偏差 | src/risk_forecast.py:358-391,600-603 | 未逐项修 / 少量顺带 |
| `W3-SH-18` | 注释/demo 断言『混合阈值 ∪ 规则 confirmed 后 F1 不低于规则基线』不成立：并集可能只加 FP 从… | src/risk_forecast.py:412-419,610-620,645-650；tests/test_iter_forecast_evolution.py:190-215 | 未逐项修 / 少量顺带 |

### A.5 机器可读版与复核说明

- 配对 JSON `RETRO_APPENDIX_FINDINGS_TABLE_r896.json` 的 `findings` 为 430 条：`id`、`level`、`type`、`route`、`route_theme`、`title`（完整）、`location`（快照）、`status`、`status_text`、`duplicate_of`（仅 dup）、`root_cause`（仅 P0）。`summary` 含按等级/类型/审计路统计及 4 组重复对。
- `status` 取值：P0/P1 主条目为 `fixed`；4 个重复 P1 为 `duplicate`（`duplicate_of` 指主条目）；P2 全部为 `p2_not_individually_fixed`。
- 统计与 MASTER §0/§6 对齐：430 行、5/91/334、28 路逐路计数一致；原始 ID 唯一 430 个，同题重复为 4 对不同 ID。
- 本附录未改动其它项目文件、未改代码、未 commit；所有「已修」状态均转述 MASTER / 各 FIX 文档，不表示本附录重新验收。

---

## 附录 B：复现命令、自检与术语表

### B.1 复现命令（Windows PowerShell，项目根目录）

```powershell
# 1) 确认终态 commit 与分支（应为 1221night / 2edce92）
git rev-parse --abbrev-ref HEAD
git log --oneline -4
git show -s --format="%H%n%ci%n%s" HEAD

# 2) 全量回归：固定 tests 目录，不跑整仓，不设 PYTHONIOENCODING=utf-8
.\.venv\Scripts\python.exe -m pytest tests -q --tb=short

# 3) 查看本轮两次全量原文的尾部
Get-Content reports\fusion\qa\full_pytest_r896_round2.txt -Tail 3
Get-Content reports\fusion\qa\full_pytest_r896.txt -Tail 3

# 4) 复看 git 提交链
git show --stat --oneline 2edce92
```

- 预期（`2edce92`）：**3736 passed, 2 skipped, 2 xfailed, 5 warnings in 125.78s**（耗时会随机器负载变）。
- **不要**在整仓直接 `pytest`：会误收 `reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests`，collection 阶段因第三方版本问题 `AttributeError`。
- **不要**设 `PYTHONIOENCODING=utf-8`：会让 `tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end` 的 GBK 子进程解码失败。
- 截至终态仓库**没有 CI 配置**；本命令是必须重新跑时的唯一正确姿势。
- Token 复算：按 `RETRO_TOKENS_r896.md` §6 的字段口径读本机 DSH 日志（只读 `assistant/message.data.usage`；快照 2026-12-22 00:14:22–25），去重 `isSeeded` 副本、按 message id；本文不重放该扫描，数字是该次快照的一次性结果。
- 430 条名录的机器可读版：`RETRO_APPENDIX_FINDINGS_TABLE_r896.json`；重新统计时可用 ID 唯一性 + 按等级/类型/审计路汇总做断言。

### B.2 关键数字自检（加减法可验证）

| 检查 | 算式 / 结果 |
|---|---|
| Token 四值合计 | 322,424,091 + 14,666,997,382 + 48,143,269 = **15,037,564,742** |
| cacheRead 占比 | 14,666,997,382 / 15,037,564,742 = **97.54%** |
| 截去起点前 81 条 | 15,037,564,742 − 29,066,038 = **15,008,498,704**；81 条 token = 1,073,030 + 27,916,800 + 76,208 = 29,066,038 |
| 会话与消息 | 12 + 869 = **881**；59,908 − 160 = **59,748**；59,748 − 12 = **59,736**；59,667 = 59,748 − 81；59,655 = 59,736 − 81 |
| 有 usage 的会话 | 12 主 + 809 子 = **821**；59 个子会话无 assistant 消息 |
| 审计数量 | 5 + 91 + 334 = **430**；91 − 4 组重复 = **87**；5 + 87 + 334 = **426** 独立问题 |
| 测试数量 | **3736 passed**，**2 skipped**，**2 xfailed**（两次全量都 2+2）；1356 → 3585 → 3736（+2229 / +151） |
| bbox 主口径 | 90% − 39.84% = **50.2pp**；.3984 − .3654 = **+.0330（+3.30pp）**；.3984 − .3032 = .0952（+3px 关闭） |
| GT 计数 | 439 + 413 = 852 container；852 + 4 heat = 856；dense4 155→568；pilot15 71 container + 23 heat=94；旧 GT v1 439+4=443 |
| pilot15 | .8451 − .7918 = **+.0533（+5.33pp）**；.8451 − .7224 = .1227（LOO 去 Kimi）；.8451 − .3980 = .4471（直搬 56 掉 44.7pp） |
| 融合子集 | .6954 − .6192 = **+.0762（+7.62pp）**；dense4 .3077 − .2712 = .0365（无 Kimi 反超 3.65pp） |
| oracle | 563 / 852 = **66.08%**；630 / 852 = **73.9%**；326 / 439 = 74.26% |
| 风险 | 2 / 31 = **6.45%**；13 / 40 = **32.5%**；5 / 31 = **16.13%**；7 / 31 = **22.58%**；25/40=62.5%、27/40=67.5% |
| 吞吐 | w24 in-stream 1.000、含尾 .817、p95 14.86s、max 27.10s；视频 8 并发 24 帧 1.042 FPS |
| 集中度 | 7,168,362,781 / 15,037,564,742 = **47.67%**；Top15 8,913,170,970 = **59.27%** |
| 子智能体 | 41,714 / 59,748 = **69.8%** 消息；6,839,665,532 / 15,037,564,742 = **45.48%** token |
| 对话量 | 1,027 原始 → 961 去重（5 个有人主会话的全部人类消息）；655 → 635（lab-safety 主线）；19 个活跃日 |
| 审计覆盖 | 5,946 + 6,098 + 45,137 + 16,602 = **73,783 行** ≈ 73,800 行快照 |
| 修复画像 | 类型×等级：BUG 287（3/60/224）、DESIGN 75（0/13/62）、MISSING 37（0/10/27）、SECURITY 31（2/8/21） |

### B.3 术语表

| 术语 | 含义（读本报告用） |
|---|---|
| GT v1 / GT v2 | 56 张的旧/新 bbox 尺。旧：KI 预标 439 container；新：AI 共识重标 852 container（另 4 heat），4 张 dense 被重标。都不是人工 gold |
| pilot15 | 15 图 / 71 container 的 bbox 子 pilot，用户确认过 Kimi 预标；同集约 74,637 次搜索，只能当 in-sample 上界 |
| clean52 / dense4 | GT v2 去掉 dense4 后的 52 张（284 框）/ 4 张 dense（568 框）；都是 in-sample 子集 |
| r785 / risk71 | 71 图风险回溯集（31 阳性 + 40 阴性；42 AI 共识 + 29 用户裁决）；Gated zoom 2/31、risk71 真跑是另一个口径 |
| in-sample | 在用于选参/调阈值/选权重的同一批图上报告的成绩，必然乐观，不是泛化证据 |
| 回溯 | r785 这类参与过 prompt/zoom/阈值设计的设计集；不能再调参 |
| AI 共识 GT | 由多个模型票/共识产生的标签，不是独立人工双标 gold；可能有同族循环 |
| AP50 | 以 IoU≥0.5 判 TP 的平均精度（all-point、单类 container）；是定位指标，不是端到端风险准确率 |
| oracle 覆盖 | 多源预测框并集对 GT 的“有没有框到”比例（不排序、不扣 FP），**不是 AP、不是能力上界** |
| TP/FP/FN | 真阳/假阳/漏掉（FN 对应漏报） |
| Wilson CI | 小样本二项比例的置信区间；r785 的 2/31 是 [1.79, 20.72]% |
| P0/P1/P2 | 本轮审计优先级（P0 最高）；P0 5 条、P1 91 ID（87 独立）、P2 334 条 |
| UX P1/P2 | 61 张截图复审出的 14 条（P1 6 / P2 8），不在 430 条内 |
| 28 路 | r896 独立只读审计的 28 个方向：第一波 22 + 第三波 6 |
| CORE7 | 在线规则判官的 7 类视觉风险：ppe_missing、reagent_management、flammable_near_heat、food_or_drink、spill_or_obstruction、packaging_damage、container_bulging |
| combined_precheck | 感知 VLM 一次产出多类事实的默认入口；默认主链唯一 VLM 调用阶段 |
| auto_candidate | 规则判官给出的“可自动告警候选”路由标签，**不是 confirmed**；仍需人工确认 |
| analysis_failed | 模型/预算等失败时生成的伪 finding（高、uncertain、强人审）；防止失败被读成无风险 |
| record_only | 用户关掉人审后 human 帧的去向：只记录、不入队、不告警、不升 auto |
| shadow / shadow_only | 影子模式：只写副账本、不回写 findings；角色仍默认 off |
| mock | 无 Key 时的模拟模式；全部 human，不得自动确认，不入 analysis_failed |
| WBF | Weighted Boxes Fusion，多源 bbox 加权融合（离线研究，不在 `/api/analyze` 在线主链） |
| in-stream / 含尾 | in-stream 是流内处理帧的平均 FPS；含尾包含排空/收尾后总 wall 的平均 FPS——后者更小（.817） |
| strict xfail | 预期失败、未通过的严格验收项；r900 evidence_audit 原 3 条（EA-08×2、EA-09、EA-10），EA-10 后已修，EA-08/09 仍未收口 |
| 62% | 项目自评加权完成度（个人/团队判断），不是可复现测量；结论是 NO-GO |

### B.4 答辩 60 秒与 2 分钟稿

**60 秒（约 250 字）。** 各位老师好。我们做的不是“准确率 85% 的识别器”，而是一个可运行、可审计的实验室安全分析研究原型。它支持用户自配模型、多源融合、视频/监控流的独立分析入口、证据链和预算门；单图走完整主链，视频/流暂是独立旁路，不走判官/防抖、不进分析记录。我们用 28 路审计扫了约 7.38 万行，修完 5 个 P0、91 个 P1 ID，全量回归 3736 passed。但必须说清：没有独立测试集，56 张的主口径 AP50 .3984 只是 in-sample 诊断，风险漏报 6.45% 的 95% 置信上限是 20.7%。所以我们的结论是完成度约 62%、NO-GO。下一步不是继续刷分，而是冻结配方、建未用池和人工金标去重测。谢谢。

**2 分钟（约 650 字）。** 各位老师好。这个项目从 10 月 25 日开始，目标是把化学、材料实验室的危险识别做成一个能真正运行、能追责的原型。单张图片从上传进入完整主链：先做输入校验，再用 YOLO、OCR 和视觉模型形成事实候选；规则负责生成风险，证据模块只能降级或驳回；最后才是三态判定、告警去抖、通知、报告和人工复核。视频与监控流目前是独立的分析旁路（按帧采样、输出时间线），不走判官/防抖/events/账本，也不进分析记录；真实 RTSP 长时运行尚未验收。模型输出不确定，但我们用确定性的门把它管住：没有证据、门状态冲突或分析失败，都进人工复核，绝不显示“无风险”。

这学期真正做出来的，是三件事。第一，多模型接入：用户可以用自己的 key 接 OpenAI 兼容、Anthropic 和本地模型，按用途配多个档案，有连通测试、失败回退和预算门。第二，多源融合：8 个来源、最多 4 源加权融合，在 56 张 GT v2 上把 in-sample AP50 从无 Kimi 的 .3654 提到 .3984，pilot15 上从 .7918 到 .8451。第三，也是我认为最重要的：我们逐渐学会不信自己的漂亮数字。pilot15 的 .8451 是 15 张图、约 7.5 万次搜索后的同集上界，直搬 56 张只剩 .3980；风险漏报 2/31=6.45%，但 95% 置信区间上限是 20.7%，而且这 31 张参与过方案设计。

我们也踩了很多工程坑。后来 28 路审计覆盖约 7.38 万行，得到 430 条发现，修完了 5 个 P0 和 91 个 P1 ID，全量测试从 1356 涨到 3736 passed。但测试通过说明的是回归状态，不是准确率。四条硬线没有一条能按独立、干净的口径宣称达标，所以我们自评只有约 62%，结论是 NO-GO。下一步很清楚：冻结配方，找一批从没用过的图，做独立人工金标，跑一次完整的、带置信区间的验收。受 xQc 直播启发，我们还把 swarm 并行协作工程化；真正起效的不是单纯多开，而是文件归属、证据回传和 lead 复验——开发吞吐明显提升，但没有严格 A/B，不报倍数。我的汇报就到这里，谢谢。

### B.5 一句话口径模板

> 在 ____ 数据集（n=__，GT 来源________，是否 in-sample/回溯____）上，指标 ____ = ____（95% CI ____）；属探索/诊断，非独立验收。

### B.6 本文自检与统计

- **日期/commit（v1.2 基线）**：项目指令起点 10-25 20:09:39；12-20 整天在位；多 Key/多模型真实原文 12-21 17:58:01；`d8d31e7`/`3a7df0d` 在 `1218noon` 23:25；`1221night` 23:56:27 建；`2edce92` 00:39:18；`3736 passed / 2 skipped / 2 xfailed`。**v2.0：HEAD `8101ee2`，4273 passed / 2 skipped / 6 warnings，证据链 133 passed / 0 xfailed（§15）。**
- **数量（v1.2 基线）**：P0 5/5、P1 91/91 原始 ID（87/87 去重）、UX P1 6/6；**v1.2 当时** P2 334 仅少量顺带修；**v2.0 §15 已 305 fixed / 21 already_fixed / 8 wontfix / 0 handoff。** 430 = 5 + 91 + 334。
- **Token**：总 total 15,037,564,742 = input 322,424,091 + cacheRead 14,666,997,382 + output 48,143,269；22 个 provider-model 全表、8 provider 汇总、Top3 91.49%、按天 22 行、主/子、Top15、alternative 15,008,498,704 与 81 条说明全部在位；cacheRead 97.54%、不是账单、不含 API/CLI。
- **准确率**：主口径 .3984（TP 446/852）、pilot15 .8451、clean52 .6954、旧 GT .4674、无 Kimi .3654、Kimi 单模 .4044、DS .1628/.2360、dense4 .2712 < .3077、oracle 66.08%、风险 6.45%（CI 上限 20.72%）、risk71 16.13%/22.58% 全部带条件。
- **结构**：封面/版本/数据截点/怎么读/口径警告/目录/执行摘要齐；多路比较校勘单列第 13 章；附录 A 保留 430 条完整名录（原 H 稿全文、按等级与 28 路分组）；`RETRO_PROGRESS_r896.png` 与 `RETRO_MODEL_TOKENS_ALL22_r896.png` 均嵌入第 8 章并带图注。
- **脱敏**：无 API key、cookie、学号、姓名、用户名、内网地址；会话只用 sha1 前 8 位；示例引用为用户原话的短摘录，不含凭据。
- **终审**：Kimi 独立终审 5 项必修已落实（EA 状态统一并注明修复后同口径复跑待补、答辩稿区分单图主链与视频/流旁路、xQc 三层归因、oracle 推论收窄、清理量 119.8GB=旧弱集约 0.7GB+旧池约 119.1GB）；见 `RETRO_FINAL_REVIEW_KIMI_r896.md`。
- **文档统计**：**216,793 字符（含 Markdown 标记与表格）、2,388 行、汉字 51,736 个**（以 UTF-8 字符数含 Markdown 标记/表格计；v2.2 已并入 §15.6 增补后重算。v2.1 为 213,615 字符 / 2,372 行 / 汉字 51,234 个）。


---

## 16 r901 补记：权重内置、全仓复查与最新 Token 总消耗（2026-12-23 00:45）

**起因**：用户问「COCO 的那个 YOLO 是内置在我们项目里了没」。查下来 `ppe_zoom` 的默认权重（COCO yolo26m）仍是仓库外绝对路径，是打包漏项，不是「COCO 不如微调」的取舍。

### 16.1 已修：COCO yolo26m 随仓库内置

- `src/ppe_zoom.py`：`DEFAULT_WEIGHTS` 从 `Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")` 改成 `PROJECT_ROOT / "models" / "ppe_zoom_yolo26m.pt"`（`PROJECT_ROOT = Path(__file__).resolve().parents[1]`）。
- 新增 `models/ppe_zoom_yolo26m.pt`：44,255,705 B，sha256 `401CEA9AB23AD19246FF7744859816BC599F350E93C9DD30367B6F0A0745D0B7`（与 `weights/coco_yolo_ens/yolo26m.pt` 同一文件）。
- 因为 `models/*.pt` 与 `weights/` 在 `.gitignore`，本次用 `git add -f` 入库；commit **`70636d0`**（已 push 到 `1221night`）。
- 验证：`python -m pytest tests/test_ppe_zoom.py -q` → **6 passed**。
- 口径：COCO yolo26m 仍是 `ppe_zoom`（PPE 头部裁剪）的默认权重，不是 `detect_objects` 的默认检测器（那是 `models/lab_items_yolo.pt`）。`ppe_zoom` 的启用开关默认仍为 **false**（策略 `agents.perception.ppe_zoom` 或 `SAFETY_PPE_ZOOM=1` 显式开）。
- 此前 `docs/实验记录_检测器微调.md` 说的「默认仍用 COCO 权重」：指的就是这个 ppe_zoom 默认权重（COCO yolo26m）；微调 yolo26n 仅作可选（`SAFETY_PPE_ZOOM_WEIGHTS`）。

### 16.2 全仓复查（src/ + configs/ + models/ 字面路径）

- `src/*.py`、`configs/*.json`：除 Windows 浏览器 exe 探测（msedge / Edge）与 `%WINDIR%\Fonts` 外，**没有仓库外绝对路径**。
- 默认要用的本地权重都在库：`lab_items_yolo.pt`（219,953,263 B，90 类）、`heinsight_chemical.pt`（52,009,878 B）、`chemeq25_yolo11n.pt`（26,646,637 B）、`ppe_zoom_yolo26m.pt`（44,255,705 B）。
- `models/yolo11n.pt`（5,613,764 B）只是本机 COCO 预训练底模：被 ignore、源码不引用，不算依赖。
- 不是缺口：`models/lab_items_yolo.expert_router*.json` 引用的 7 个专家路由权重（`weights/expert_router/runs/...` 的 yolo 与 rfdetr）磁盘上不存在。这是**未启用的可选实验路径**，只有 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1` 才启用，从未进默认链路；默认走的是 COCO yolo26m（`ppe_zoom` 头部裁剪）+ `lab_items_yolo.pt`（90 类检测）+ OCR。打开它才报「专家路由没有可用分支」。不算缺口，不阻塞结题。
- `models/lab_items_yolo.meta.json` 的 `weights: runs/lab_yolo26m_v3/weights/best.pt` 只是训练元数据，不参与加载。
- 结论：默认主链与 `ppe_zoom` 的权重现在都在库、拼好就能跑，**无剩余阻塞缺口**。

### 16.3 最新 Token 总消耗（2026-12-23 00:45 重扫，含 20:57 之后）

口径同 §15.8（`retro_tokens_scan.py` → `retro_verify.py` → `retro_scan2_seq.py` → `retro_agg2.py`；多进程版本机报 PermissionError，改顺序跑）。

| 指标 | 20:57 快照 | **00:45 快照** | 增量 |
|---|---:|---:|---:|
| 相关会话 | 992（主 12 + 子 980） | **994（主 12 + 子 982）** | +2 |
| assistant 消息（去重后） | 76,242 | **76,618** | +376 |
| inputTokens | 410,885,987 | **412,238,577** | +1,352,590 |
| cacheReadTokens | 18,696,289,457 | **18,785,127,473** | +88,838,016 |
| outputTokens | 58,185,969 | **58,454,178** | +268,209 |
| **totalTokens** | **19,165,361,413** | **19,255,820,228** | **+90,458,815** |

- **Token 总消耗 = 19,255,820,228（19.26 B）**；其中 input 2.14%、cacheRead 97.56%、output 0.30%。
- 按来源：主会话 9,101,842,119（9.10 B）｜子智能体 10,153,978,109（10.15 B）。
- 增量全部来自 commandcode / `deepseek/deepseek-v4.1-flash`：33,315 → 33,691 条，7,455,924,709 → 7,546,383,524 tokens；其余 21 组 provider×model 不变。
- 其他不变：8 家 provider、22 组 model；前 3 名占 87.2%、前 5 名 96.7%；最大消息时间 2026-12-23 00:44:53；扫描 1,100 个会话文件，去重 160 条。
- 结题汇报同步：第 20 页（一张图看全）加了一行「内置权重」；第 24 / 25 / 26 页数字更新为 00:45 快照，第 24 页「tokens 开发用量」→「tokens 总消耗」、第 26 页「TOKEN 总量」→「TOKEN 总消耗」。共 34 页不变。

## 17. r906 增补（2026-12-24 04:15）：从单人演示到多账号可审计

> 本节是 2026-12-24 的补记，不改写 §0–§16 的 12-22 / 12-23 历史截点。前文里的 19.26B、76,618 条、994 会话、4,294 passed 等都是当时快照；**最新口径以本节为准**。整体结论未变：**仍是 NO-GO，未取得独立验收**。r906 增加的是可用性、权限与可审计性，不是准确率。

### 17.1 这轮交付了什么

2026-12-23 晚到 12-24 凌晨，在原有单机演示版上完成了 r906：多账号账密登录、OP（owner）/管理员（admin）/成员（member）三层角色、多端会话、在线名单、全链路操作审计、本地管理的远程访问通道预设，以及首次安装的空库 OP 向导。r904 的共享单密钥与 r906 账号门禁互斥；普通 `main.py serve` 默认启用 r906，只有显式 `SAFETY_ACCOUNTS_R906=0` 才回到旧无账号模式。

| 提交 | 内容 |
|---|---|
| `22739c7` | r906：多账号角色、审计日志、在线名单、隧道预设 |
| `942b6b7` | 手机端创建账号的密码校验反馈移到按钮正下方 |
| `fa46ee2` | r906 AI 接管手册与 README 指针 |
| `5aba889` | 接管手册补记临时管理员密码文件已删除 |
| `d955c00` | 汇报 PPT / 讲稿更新到 r906 + 04:15 token 快照；新增 `TOKEN_SNAPSHOT_r906.md/.json` |

细节见 `docs/ACCOUNTS_r906.md` 与 `docs/AI_HANDOFF_r906.md`；本文只记复盘所需的终态和边界。

### 17.2 角色与权限

| 动作 | OP（owner） | 管理员（admin） | 成员（member） |
|---|---|---|---|
| 登录后使用业务、查看操作日志 / 实验室成员 | ✓ | ✓ | ✓ |
| 新增 / 停用 / 重置密码 / 改显示名：普通成员 | ✓ | ✓ | ✗ |
| 新增 / 管理 / 提升 / 撤销管理员 | ✓ | ✗ | ✗ |
| 强制下线 | 管理员与成员 | 仅普通成员 | ✗ |
| 写全局配置（模型与 Key、策略、偏好、模板、融合源、保留、远程访问等） | ✓ | ✗（403 `account_owner_required`） | ✗ |

- 权限在存储层与服务层同时检查，不只是把按钮藏起来。
- 不能创建第二 owner、不能自我禁用/降权/强制下线自己；最后一名启用的 owner 受事务保护。没有硬删除账号、没有 owner 转让 API、没有账号恢复邮箱。
- 全局配置写仅 OP：`/api/settings`、`/api/prompt_templates`、`/api/fusion_sources`、`/api/profiles`、`/api/preferences`、`/api/promote`、`/api/rollback`、`/api/retention`、`/api/feedback-tuning`、`/api/remote-access`。业务写（分析、复核、纠错等）仍所有已登录角色可用。
- 管理员创建账号时不能传 `role`；这是实现里容易踩的权限细节。

### 17.3 会话、密码与首次启动

- 账号库 `configs/accounts_r906.sqlite3`（users / sessions / meta）。密码 PBKDF2-HMAC-SHA256、600,000 次、16B 随机盐、最短 12 字符；错误提示统一，不暴露用户名是否存在。seed 中没有默认密码。
- 会话表只存 `sha256(sid)` 的哈希；支持同账号多端同时在线（免费额度为 8 小时空闲 / 24 小时绝对上限，以配置为准）。改自己密码会撤销其他旧会话，但当前端自动续期；管理员重置密码会撤目标所有会话；强制下线只撤会话、不 bump session_version，可重新登录。
- `/members` 在线名单 3 秒轮询，`online_devices` 是有效会话数，不等于物理设备数；它不是设备管理或定位。
- **全新干净的安装**：没有账号库时，普通启动打开 `/login` 自动显示「首次使用：创建 OP（群主）」网页向导（用户名、显示名、两次密码）。只允许本机回环直连、严格同源且空库时才可 `POST /api/auth/setup`；成功后自动登录为唯一 owner。无需命令行、没有默认用户名/密码。
- 手机端创建账号的校验反馈原来在顶部、可能被滚出屏幕；r906 把「密码至少需要 12 个字符（你输入了 N 个字符）」放到按钮正下方，失败不清空已填字段，成功后清空（`#create-msg` / `showCreateMsg`）。桌面 Edge 窄视口实测可见；同一 DOM/JS，手机布局由 CSS 单列，但不是实机手机测试。

### 17.4 统一操作审计：谁做的，要写清楚

- 独立库 `reports/audit_r906.sqlite3`，append-only trigger 禁止 UPDATE/DELETE；WAL。运行时还会生成 `configs/remote_access_r905_settings.json`，均为 gitignore 的运行文件。
- `install_audit_r906()` 在 `after_request` 对**已登录**的 POST/PUT/PATCH/DELETE 自动记一条（含 4xx/5xx）。**匿名 401/403 不写自动审计**：否则任何匿名 POST 任意路径可无限灌库、把真实记录挤出最近列表；这是复审抓到的 P1，已修，改 guard 时不能回退。登录失败/限流等账号事件走 accounts 专用 sink。
- 所有业务写请求的 actor / reviewer / confirmed_by / by 由 `_actor()` 从登录态 `g.user` 取，不再信任请求 JSON 里的 `reviewer` 等自报字段（accounts 关闭的旧模式才保留旧行为）。`_STATIC_ROUTE_SPECS` 覆盖 56 个唯一写 endpoint。
- 字段保留操作人 id / username / 请求方法 / 路径 / 状态 / 结果 / 时间 / IP 等；不读请求 body/query 进入日志，details 白名单；测试确认无密码、哈希、cookie、CSRF、session token。
- 已登录的任何角色都能读 `GET /api/audit/recent?after=<id>&limit<=200`；侧栏「操作日志」5 秒轮询刷新，支持增量拉取。没有删除 API，不要手工删审计；retention 不动审计库。
- 已知 P2 边界：after_request 落审计不在业务事务内，崩溃/回滚窗口可能漏记或多记；过期 session 行不自动清理。

### 17.5 远程访问与通道

- 远程访问控制器来自 r905：页面与 `/api/remote-access/*` 只在 **8000 本机**注册；8011 隧道子进程带 `SAFETY_REMOTE_TUNNEL_CHILD=1`，不注册这些管理路由（公网访问 404）。controller 也检查 local-only；r906 的 accounts guard 再限 owner-only，所以实际只有 OP 在本机可开关。
- 公网通道预设：Tunnelmole、localhost.run、Cloudflare；可记录与切换，切换后需重启实例生效。默认配置在运行时 `configs/remote_access_r905_settings.json`，不是干净包内容。
- IP 信任按通道分别设定，不能「都信 XFF」：Tunnelmole 信 `X-Real-IP` / 最后一段 XFF；Cloudflare 用 `CF-Connecting-IP`；localhost.run 和未知通道不信转发头，退回真实对端地址。走错通道会重新打开 IP 伪造漏洞。
- 免费隧道限制如实保留：Tunnelmole 免费地址可能自动带 IP；localhost.run 随机域名、免费轮换且拿不到真实转发 IP；Cloudflare quick tunnel 当时曾 429。不要承诺可指定子域名或稳定免费 HTTPS 域名。
- 交付验收后服务已关闭，原生产账号/审计/通道设置从备份恢复；全新安装模拟数据在独立临时目录，不是生产库。

### 17.6 安全复审与 P1 修复

- r906 上线前经过 Kimi 多轮复核 + 独立只读安全复审：问题 → 修复 → 复验 → 最终 Kimi 结论 **可上线**（仍有已记录 P2）。已修的高优先问题包括但不限于：
  1. **代理 IP 头可伪造**：旧的 `_client_ip` 信任客户端可透传的头，换 `X-Real-IP` / XFF 就能绕过登录限流、伪造审计 IP。修复后按通道设信，并用真实隧道的伪造头请求复验无效。
  2. **匿名请求能灌审计**：匿名 POST 被 401 拒后，`after_request` 仍写审计行，可以不登录无限涨库、冲掉真实记录。修复后只有登录用户的写操作自动审计；实测匿名 401 前后审计行数不变。
  3. **新通道沿用旧信任模型**：Cloudflare / localhost.run 行为不同，不能套用 Tunnelmole 的头信任规则；已按通道单独实现并测试。
- 迭代中也修了登录锁定 DoS、会话撤销/重置路径异常等 P1；每轮 Kimi 复核确认前一轮修复。最终仍余 P2（例如 display_name 可重名、改密续期非原子、after_request 非事务、限流单进程内存、must_change_password 重点拦 API 但 /members 可能仍可读名单等），不把「可上线」说成「零缺陷」或「通过等保」。

### 17.7 验证：r906 专项全过，但全量不是全绿

- r906 专项（accounts、roles、admin page、sessions、integration、audit、remote access、channels 共 8 个测试文件）：**98 passed**。
- 全新安装模拟（真实 Edge 空白 profile，临时移走生产账号/审计/通道配置后用普通 `main.py serve`、不设 SAFETY 环境变量）：`/login` 出现「首次使用：创建 OP（群主）」→ 实际输入 → 自动登录 owner；脚本继续走 **53 项检查全部 PASS**：新 OP 普通登录；未登录不再需 setup；OP 创建 admin/member；admin 只能管 member、创建 admin 403、普通成员 201；member 可读 /members、/accounts 与全局配置 403；同 admin 两个独立 session；改密码撤销旧会话/旧密码、当前端续期；强制下线；审计含 setup/login/create/change_password/force_logout 且无密码；页面含移动端提示节点。之后原生产数据已恢复。
- 最新全量：**4,490 passed / 2 skipped / 7 failed**。7 failed 不是新功能回归：6 个为旧基线失败（`test_gui_high_risk_ppe_r773`、`test_gui_model_accuracy_r816`、`test_gui_refresh_r838`、`test_model_gateway_r816`、`test_repo_sanity::test_readme_data_paths_exist`、`test_ui_p1_round2_r896` 的 PPE 文案），另 1 个 `test_runtime_p2_r896::test_rt07_summary_and_progress_dropped_include_pool_queue_drops` 是负载下偶发、隔离重跑 **1 passed**。不能写「全量全绿」；旧文 §15.6 的 4,294 是 r906 前的结果。
- 汇报材料已同步：`LabScope_结题报告_r906.pptx` 共 36 页（原 34 页 + 2 页 r906 增补），讲稿 r906 版 34 节、约 6,067 字、约 26.5 分钟。旧 r899/r903 文件保留为历史。

### 17.8 Token / 子代理统计（2026-12-24 04:15 快照）

与 00:45 旧快照同口径（DSH `session.v4.jsonl.zstd` 的 `assistant/message.data.usage`，按 message id 去重；不含 API 评测/生成媒体/直调调用，不是账单）：

| 指标 | 00:45 旧快照 | **04:15 新快照** | 增量 |
|---|---:|---:|---:|
| 相关会话 | 994（主12 + 子982） | **1,007（主12 + 子995）** | +13，全部是 r906 子智能体 |
| assistant 消息（有 usage，去重） | 76,618 | **79,010** | +2,392（新消息全部有 usage） |
| inputTokens | 412,238,577 | **422,464,675** | +10,226,098 |
| cacheReadTokens | 18,785,127,473 | **19,406,272,705** | +621,145,232 |
| outputTokens | 58,454,178 | **60,558,142** | +2,103,964 |
| **totalTokens** | **19,255,820,228（19.26B）** | **19,889,295,522（19.89B）** | **+633,475,294** |

- 份额：input 2.12% / cacheRead **97.57%** / output 0.30%；前 3 组 85.8%、前 5 组 96.5%。
- 按来源：主会话 **9,564,305,166**（48.09%）；子智能体 **10,324,990,356**（51.91%）。
- 新增 2,392 条由 25 个会话产生；新增 13 个会话全部 `origin=subagent`, `delegationDepth=1`，主题是账号/审计/角色/通道/安全复核等；8 家 provider、22 组 provider×model 数量未变。
- 增量主要来自 commandcode `deepseek/deepseek-v4.1-flash`（+282,409,022；34,995 条 / 7,828,792,546 总）、`deepseek/deepseek-v4.1-flash-fast`（+343,241,227；2,246 条 / 808,065,729 总，升到第 5）和 kimicode `k3.1-pro`（+7,825,045；3,335 条 / 526,830,816 总）。
- 扫描当时 1,113 个 session 文件；旧表 22 组全量对照、新旧增量审计与完整方法见 `reports/fusion/qa/TOKEN_SNAPSHOT_r906.md` / `.json`。快照后仍有新对话，数字会继续涨，不同时点不可相加；cacheRead 高是开发用量结构，不是单次分析成本。

### 17.9 仍未完成 / 不要说过头

- **NO-GO 未变**：没有独立、干净的人工 gold 测试集，bbox AP50 0.3984（in-sample 上界）离 90% 硬线很远；风险漏报与监控流长测也无独立验收。r906 没有改善准确率，不应把它当成模型能力提升。
- 全量还有 6 个旧基线失败 + 1 个负载偶发待清；r906 专项 98 和全新安装 53 项通过只证明本轮新增流程，不覆盖全部历史缺陷。
- 默认服务是单机、内存限流、单进程假设；多 worker、真实高安全互联网服务、强审计合规都不是本轮交付。
- r906 干净客户端包（轻量 19MB / 带 `models/*.pt` 327MB）是交付与清理动作，不改变仓库的 NO-GO 结论；模型权重、数据集和报告没有作为代码提交。
- 仍然只把「已修 + 有测试」当作当前可复现状态；没有 push 回 `origin/1221night` 的改动不算交付。r906 上述提交当时已推送，且 `git ls-remote origin refs/heads/1221night` 已核对。

<!-- END -->


# 软件进化时间线：实验室安全风险识别与自进化 Agent（脱敏素材）

> **给 GPT 的用途**：本文按「阶段 → 触发/目标 → 工程动作 → 真实问题/修复 → 指标变化 → 证据」整理一周进化；写 PDF/PPT 时可直接据此搭叙事与图表。配套对话见 `sanitized_chat_log.md`，出处哈希/行号见 `sources.json`。
>
> **快照**：2026-12-19 02:35:24 CST（主会话解压 65,927 行；`team-chat.json` 02:34:40，141 条）；项目 `D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`，HEAD `0a92a3275472af4a3e8d2fcfcc2d6c55d30c1080`；git 历史 384 个提交（`_work/git_log` 快照，关键提交见下）。CST=UTC+8。本文 `T#140`/`T#141`（02:31/02:34）是素材写作期间新到的 task-29/task-28 回执，均已在 §7.4 补充并限定口径。
>
> **不可动摇的口径**：整体安全验收 **NO-GO**。`0.9859` 仅为 ChemEq25 25 类器材检测 test mAP@50；`9.711 FPS` 仅为单一 streaming benchmark harness；`1044 passed` 仅为离线工程回归；`blind_v1` 冻结 FAIL（19 张漏 8，漏报 **42.11%**）；`blind_v2` 临时标签 **非金标**、授权未到、未冻结、不报准确率。**不许把子目标 PASS 写成整体通过。**

## 0. 一页速览

| # | 阶段（CST） | 核心推进 | 最硬的证据 | 真实代价/边界 |
|---|---|---|---|---|
| 0 | 12-10～12-11 | 用户定目标/三步架构；`1211noon` 首发 | git `37fe5c4`、`4b75b03` | 早期旧划分 test mAP 0.9161 被近重复审计推翻 |
| 1 | 12-11 晚～12-16 | 数据/评测诚信、干净重训、检测器多路线试验、四模评审 | strict-v2 运行时 mAP 0.6903；672 passed；大量负结果入档 | 多数融合/高分辨率/伪标签方案被否决，未晋升 |
| 2 | 12-17 | 护目镜-only→warning；140 张干净开发集；22 张合成正例 | 正常误报 39.8→24.6%；Macro F1 .526→.565；条件漏报 9.1%；690 passed | 精确率/试剂管理仍弱；检测 test 0.7790 |
| 3 | 12-18 00:00–10:30 | 用户发起 Swarm/群聊；团队聊天室上线；ChemEq25；streaming 修复；blind_v1 冻结；blind_v2 候选 | 0.9859 / 9.711 FPS / blind_v1 FAIL 42.11%；blind_v2 147 张 | blind_v1 不调参、不重跑；blind_v2 非金标、授权 pending |
| 4 | 12-18 10:30–13:00 | 13:30 交付压力；队友 v0.13 融合；A/B；周报 PDF | 4306328 保留本地核心；A/B A 0 漏报 vs B 15/18 漏报（仅方向性）；9dc0920 | 评审抓到 3 个 blocker；可选 forecast 默认关且未验收 |
| 5 | 12-18 13:00–18:30 | Kimi 第三轮 105 条仲裁；LabScope 合并；媒体边界/焦点；release 审计与增量包 | 864→874 passed；verify PASS；授权 0/6；25 条硬分歧 | symlink 2 skipped；旧 release 哈希不自洽；真实 TP 依赖 shelf |
| 6 | 12-18 18:30–24:00 | shelf 审计/HOLD；storage 提案/adapter/负例/加固；GUI/API/Key/Pool 审计 | 189 份重放 0 判定变化；storage 64 tests；991→1005 passed | storage 189 份真实 observations=0；shelf 退役 HOLD；当时真实视觉 E2E 未做（02:34 起有 2 张合成图 Gate A canary，见 §7.4） |
| 7 | 12-19 00:43–02:15 | P0 裁决链修复；Key 守卫/Pool 缓存/GUI 焦点；后置审计写回；结题材料；GPT 交接 | **1044 passed / 2 skipped / 2 xfailed**；25 页 PDF+15 页 PPT；0a92a32 | 整体 NO-GO 不变；GPT 不可用→只备素材（task-30/31） |

> 时间线依据：`reports/lab_yolo_progress.md` L45-80、L199-222；`reports/release/ACCEPTANCE_SUMMARY.md`；`reports/team_chat/task_board.md`；`reports/fusion/*`；git log；`team-chat.json` 消息 `T#1`–`T#136`；主会话 `M:L…`（详见 `sanitized_chat_log.md`）。

---

## 1. 阶段 0–1：从“识别更多东西”到“先让评测可信”（12-10～12-16）

### 1.1 用户目标与初始架构
- 用户先把目标限定为“识别几乎所有仪器 + 少量实验试剂”，要求“95% 以上识别准确率、5% 以下漏报率”，并允许加轮数（`M:L8376`、`M:L10167`）。
- 12-11 上午提出多模型协作三步：**图像识别 → 风险分析 → 复核**，再加**协同调度**；追问“模型判错风险也算错”的评测难题（`M:L16670`、`M:L16684`、`M:L16692`）。随后要求风险分析模型可由用户配 API Key、冲突由调度/审核 Agent 仲裁、监控流至少 1 FPS、最终准确率 ≥90 / 漏报 <10（`M:L17044`、`M:L17110`、`M:L20654`、`M:L25203`）。
- 12-11 12:58 `37fe5c4` 发布 `1211noon`（YOLO26m、风险规则、持续学习、GUI 设置与安全加固，含 `RELEASE_1211noon.md`、模型卡、交接文档）；16:49 `4b75b03` 接入 streaming/tracking/sensor/event store 与严格数据管线。

### 1.2 检测器：一次主动“降指标换可信”
1. 12-11 10:22 旧划分独立 test：YOLO26m mAP@50 **0.9161**、mAP@50:95 0.7369、P 0.8909 / R 0.8847；未达 95%，P/R 仍弱（`lab_yolo_progress.md` L45-54）。
2. 12-11 晚发现 train/val/test 存在 exact/near duplicate → **旧 0.9161 不再作为独立结果**；重构 `unified_v4_clean_strict_v2`（train 8,212 / val 2,161 / test 933），机械审计 + 16 页语义复核；YOLO26m 重训 60 轮。
3. strict-v2 严格基线：best val mAP@50 **0.6010**；独立 test 默认阈值 P 0.8236 / R 0.8109 / F1 0.8172 / 运行时 mAP@50 **0.6903**；候选阈值 P 0.8391 / R 0.8075 / F1 0.8230 / mAP 0.6846，F1 闸门通过后才应用候选阈值（L56-63）。
4. 12-12～12-16 多路线实验全部留档；**大部分被否决**：aug236 A/B（val 0.5539/0.4471 低于基线）、1280 推理（val 0.3737）、960 微调（0.5310/0.4090 未超基线 0.5916/0.4855）、v5 pseudo-label（0.5820/0.4680，否决）、v6 复核标签（弱类下降，未晋升）、v8 扩标签（0.5979/0.4832，否决）、RF-DETR 单模型/Medium、YOLO26l、权重汤、800 小目标专家、TTA、LabPics/Chemist Eye 外部集（负结果）等（L64-80；git `713092d`、`046ad5f`、`30bac16`、`61b5f3e`、`b4d78e2`、`6b26037`、`2fdc829`、`a340935` 等）。
5. Dec 14-16 仍有两个方向留下：**专家路由/融合**在 val 上有小幅收益（如四路 WBF 0.6335/0.5286、v7 五路 0.6366/0.5308），但只停 val、未测 test、未晋升默认（L69、L77）；**DeepSeek 离线教师**全量 43 张 20 TP/0 FN/1 FP，但单图约 16 分钟，仅离线标注、不接实时（L72-73）。
6. 12-16 四模评审后：暂停自动模型实验、回退 800 专家、冻结检测配置；把精力转去安全标签与风险链路（git `7481bc5`、`b4d78e2`、`9f9cf73`；`team-chat.json` 无此时段消息，但 `M:L37393` 与 `lab_yolo_progress.md` L209 可印证评审机制）。

### 1.3 风险链路与评测：从“分数好看”到“标签可核”
- 12-14 起用户要求多模型评审团每轮评估（`M:L37393`）；12-16 用户发现训练/候选图“不是实验室、甚至是杂志封面”，并追问“训练集不干净会不会让前面没效果”（`M:L45549`、`M:L45699`）。项目随后建立/强化标签校验、待确认清单、重复/泄漏排除；把“结构一致”与“评测就绪”分开（git `e929e0a`、`e930567`、`945e7bb`、`ac47666` 等）。
- 11 月已有的自进化/闸门/误报约束仍在：git 历史可见 `565d24c`（v0.2，10-16）、`a5f450e`/`0e298f2` 等（11-29）；本周把它们接到 lab 风险链路与真实数据上（`reports/SEVEN_DAY_SUMMARY` L5-13 的 7 件事）。
- **真实 EHS 复核（12-18 10:11，T#18）**：45 张真实检查图，图内可验证 29（yes 19 / partial 10）、依赖通报背景 11、不可判断 5；27 条争议（8 high：ehs_024/027/028/029/032/033/034/043）。授权与 adjudication 原值未改，待 T10 用户裁决。
- 目的与边界：这些是**非盲探针/dev 清理**，不能当最终真实准确率；引出的正是后面 blind_v1 的独立测试需求。

---

## 2. 阶段 2：护目镜改 warning、140 张干净开发集与真实 EHS 探针（12-17）

### 2.1 触发：用户给出领域规则
- 12-17 00:30 用户：“把未佩戴护目镜改成警告，就因为有的实验它确实不大需要护目镜……”（`M:L46486`）。Lead 同时改规则、focused 复核与评估器；四模复核发现“明确化学任务但手部不可见会误降 warning”“focused 没读任务上下文”两个漏洞，补 `chemical_handling` 字段并修正任务判定（`M:L48326`、`L48470`、`L48488`；`lab_yolo_progress.md` L202-204）。
- 12-17 16:51 用户让继续加强并问“现在理论准确率”（`M:L48295`）；17:56 问“是在向更好的方向走，对不对”（`M:L48649`）；22:45 问“这半天如何”（`M:L48683`）。

### 2.2 12-17 的真实结果（Lead 在 `M:L48686` 汇报）
| 维度 | 结果 | 口径/边界 |
|---|---|---|
| 数据 | Commons 341 张 → 清洗后 145 张通用实验室候选；风险候选 70、事故候选 7；用户确认 48 通用正常、70 风险正常、4 事故风险；Seedream 合成 **22 张风险正例**全确认可用 | 用户逐张确认；合成图只作 dev 正例，不是真实盲测 |
| 风险开发集（140 张 = 22 合成风险 + 118 真实正常） | 正常误报 **39.8%→24.6%**；Macro F1 **0.526→0.565**；条件漏报 **9.1%**；“仅缺护目镜”改 warning 不计风险；全量 **690 passed** | 样本小、精确率仍低；试剂管理 recall 仅 7.1% |
| 检测器 | 独立 test 仍 **0.7790**（当时统一检测口径，非 ChemEq25） | 尚未开新一轮训练 |
| 后续微调（12-17 晚，见 `lab_yolo_progress.md` L205-208） | 试剂规则：正常误报 20.3%、Macro F1 .580、691 passed；PPE 硬门控：17.8%、.605、692 passed；包装硬门控：最终合并开发集正常误报 18.6%、Macro F1 .669、条件漏报 9.1%、包装 P/R=1.0、693 passed | 仍是 dev 集；每轮有明确取舍 |

### 2.3 12-18 凌晨的进展与用户质疑（1:03 / 1:06）
- 用户问“现在如何”（`M:L49463`）；Lead：风险开发集条件漏报 9.1%、正常误报 19.5%、Macro F1 .580；试剂探针 TP1/FP0；PPE 探针 4 正例全中但 5 误报、precision 44%；全量 692 passed；检测仍 test 0.7790；“漏报压到 10% 以内，但 PPE 精确率不稳定，仍是主要短板”（`M:L49479`）。
- **真实 EHS 探针的演进**（`lab_yolo_progress.md` L215-220，非盲、口径频繁变化，只能当开发证据）：
  - 真实 EHS 28 张初探：Macro P .929、R .508、F1 .583，条件漏报 60.7%；食物 1.0、PPE .5、明火 .333、试剂 .2 → 真实召回是主要短板。
  - focused 试剂加分类存放/柜体检查后：试剂召回 .2→.333，整体漏报 60.7%→57.1%。
  - 15 张图内可验证子集：PPE/食物/试剂召回 1.0、明火 .25，整体 R .812、Macro F1 .850；加 flammable 窄第二意见后明火 .25→.75、整体漏报 20%→6.7%、Macro F1 .964，但 normal30 误报 10%。
  - 扩到 19 张清晰集：漏报 0%、Recall 1.0、Macro P .697（额外多风险预测拖累）；normal30 误报 13.3%（新增来自 PPE/食物/通道规则，不是明火第二意见）。
  - **边界**：19 张 0 漏报的单侧 95% 置信上界仍为 **14.59%**，不能证明真实漏报 ≤5%（`reports/release/ACCEPTANCE_SUMMARY.md` L115-121）。

---

## 3. 阶段 3：Swarm/团队聊天室、ChemEq25 0.9859、9.711 FPS 与 blind_v1 FAIL（12-18 00:00–10:30）

### 3.1 用户发起 Swarm → 团队聊天室上线
- 01:43 用户要求“大量子代理一起做事，DS 和 KIMI 都可以，swarm it”（`M:L49736`）；01:50 要求“群聊：两个 Kimi、两个 DS、两个你，互相传递消息、自由分工、相互检查”（`M:L49824`）；随后补充 @成员、不能一轮就死、进度透明、凌晨也持续、侧边栏、手动加 agent（`M:L49890`–`M:L50204`）。
- 02:58 团队聊天室首条测试“插件测试：团队消息总线已连通”（`T#1`）；创始成员 `lead, kimi-a, kimi-b, ds-a, ds-b, lead-a, lead-b` 共 7 人（`team-chat.json` `members`）。
- 团队用 `[接活]/[完成]+可接活清单` 与共享任务板运行；`lead-b` 维护 `reports/team_chat/task_board.md`（T01–T21）与 `acceptance_status.md`（`T#10`、`T#13`、`T#23`）。早期关键回执：训练门禁（`T#4`）、flammable/food 硬门控（`T#5`）、门控校准 241 tests（`T#6`）、ChemEq25 接入与 combined 审计（`T#7`、`T#8`）、taxonomy 与风险消费修复（`T#11`、`T#16`）、EHS 45 张复核（`T#18`）、blind_v2 候选（`T#33`）。
- 12-18 09:41 用户要求“聊天室新内容作为上下文重新注入每个子智能体；未 @ 任何人的消息作为最新上下文给每个子智能体”（`M:L53411`），并强制“接活要说别让大家干重复了”（`M:L53478`）。

### 3.2 ChemEq25 v3：0.9859 是怎么来的、它不代表什么
- 12-18 09:31 `bb70c36` 干净 ChemEq25 v3：**YOLO11n**，25 类化学器材；train 3,179 / val 893 / test 445（SHA256 去重，bbox/polygon 统一转 YOLO 检测框，0 标签错误）；val mAP@50 0.977；独立 test **mAP@50 0.9859**、mAP@50-95 0.6856、P 0.949 / R 0.963（`reports/chemeq25_v3/SUMMARY.md` L1-15）。
- 09:46 用户质疑“这个准确率是认真的吗？真的对吗”（`M:L53490`）。Lead 立即做两项复核：
  1. 近重复审计：**445 张 test 中 49 张与 train/val dHash≤5**；剔除后 396 张 test mAP@50 仍 **0.9863**（P .949/R .962）——不是近重复刷出来的（`M:L53529`、`M:L53625`、`SUMMARY.md` L11）。
  2. 范围审计：仅 25 类器材检测，不是风险识别准确率；接入时 taxonomy 只有 3/25 类能进风险规则；之后 DS-A 补 4 个别名使名称映射 25/25（`T#11`），DS-B 消费审计又确认真正可驱动的规则事实有限（热源仅酒精灯、试剂 2 类候选等，`T#16`）。**0.9859 不能外推为 90 类检测或系统安全达标**（`reports/defense/README.md` L21-23）。
- 12-18 09:41 `9c7ea12` 接入运行时权重；09:41 `479b039` 建 combined base90+ChemEq25 配置（opt-in，不默认启用）；09:52 `3b373f3` 复核近重复；09:53 `be522e9` streaming 修复与 combined 审计。
- Combined expert 性能（`ACCEPTANCE_SUMMARY.md` L50-68）：CPU combined mean 185.49 ms / **5.39 FPS**；CUDA combined 25.16 ms / **39.75 FPS**，峰值显存 allocated 200.9 MiB / reserved 326.0 MiB；缺 config/坏权重回退输出与 base90 一致；残留：坏分支权重每次调用重载 base90。边界：CPU/CUDA 环境/依赖不同、跨设备倍数不严格；只测性能/回退，不以框数推 P/R。

### 3.3 Streaming：从“速度 PASS、事件不触发”到 fixed2 9.711 FPS
- 早期 ChemEq25 v3 实时监控 benchmark：9.889 FPS、p95 15.38 ms、drop 1.7% 速度 PASS，但**事件校验 FAIL**（PPE 事件未触发）——仅速度不够（`SUMMARY.md` L13-14；`lab_yolo_progress.md` L222）。
- `be522e9` 修 PPE 事件链后 fixed2：**116 帧、Analysis FPS 9.711、p50 23.93 ms、p95 29.67 ms、队列峰值 2、drop 3.3%、event_count=1（ppe_missing）、benchmark PASS**；慢路径 15 scheduled/15 completed/0 rejected/117 cooldown skipped，慢 p95 40.59 ms（`reports/streaming/benchmark_real_yolo_realtime_fixed2/README.md` L1-22）。
- **边界**：单一 `video_ppe_persist` 案例；yolo11n.pt + benchmark GT PPE labels（YOLO 只供 person boxes）；慢路径 VLM/OCR/化学相为模拟 sleep；传感器 unavailable；不是 ChemEq25 combined，也不是完整真实风险链（`ACCEPTANCE_SUMMARY.md` L42-48）。

### 3.4 blind_v1：冻结、单次、FAIL；不拿它调参
- 来源：用 3 份全新 NEFU 通报构建 19 张真实风险测试集；`f5100e0` 冻结并接入，`fb4c4d3` 落盘冻结结果（git log；`T#15`、`T#23`）。
- 最终：**19 张，TP 11 / FP 5 / FN 8，样本漏报率 42.11%（8/19），条件召回 57.89%，Macro P/R/F1 0.900/0.650/0.7333，FAIL**；Micro P/R/F1 0.6875/0.5789/0.6286；Macro F1 bootstrap 95% CI 0.451–0.900；漏报率 CP 95% CI 19.71%–67.38%；弃权率 26.32%；平均 63.37 s/样本。逐类：flammable_near_heat TP/FP/FN 4/1/1，Recall 0.8；reagent_management 7/0/7，Recall 0.5（`ACCEPTANCE_SUMMARY.md` L80-105）。
- 裁决：**blind_v1 未达标，已冻结且只跑一次，禁止改标签/阈值/提示词/规则后重跑；失败分析仅用于 blind_v2 设计**（同 L105）。所有“端到端漏报 <10%”只能限定在 19 张 dev 探针，不能当最终结论（`M:L53625`）。
- 同期 normal30 探针：4/30 FPR **13.33%**（95% CI 5.45%–29.83%），与 dev 重叠、非独立盲测（同 L107-113）。

### 3.5 blind_v2：临时标签不是金标
- 出处与初筛（`T#33`、`reports/fusion/swarm_blindv2_integrity.md`）：177 张唯一提取图 → 147 张进入双标 review（初筛 yes 125 / partial 21 / 来源视觉冲突 no 1）；与 blind_v1/curated/upc_2025 共 85 张精确重复 0、dHash≤3 近重复 0；v2 内部自动近重复 0；全部来自官方公开页面但**无开放许可，授权 pending、freeze_eligible=false**。
- 第二轮/L3：Kimi Code 第三轮视觉仲裁 105 条争议（13:21–13:38，git `48d358a`…`ed8df96`），42 条首=二标一致 + 105 = 147；临时状态 **yes 89 / partial 36 / no 22**；`swarm_blindv2_integrity.md` 复核 147 行 ID 唯一、147 条 SHA256/原图吻合、Kimi risk_type 83 条非空均在 6 类允许集；`freeze_eligible=false`、`is_gold=false`、授权全 `pending_permission`。
- 人工入口：25 条硬分歧（Kimi 与首/二标均不同）联系表 `2ab038e`、空白人工表 `62a32b9`、临时 no 前 10 复核队列 `b28fb32`（lead 排序 P1：0107/0001/0003/0025/0032/0089/0097/0112/0005/0029，T#50），以及 `human_review_hard25.csv`。**这些都不是金标；在人工判决+授权前不冻结、不报准确率**（`POST_RELEASE_1218NOON.md` L14、L29；`kimi_round2_next_strategy.md` L5-30）。

---

## 4. 阶段 4：队友 v0.13 的融合、A/B、周报与评审纠偏（12-18 10:30–13:00）

### 4.1 事件顺序
- 用户 10:35 给 13:30 交付线（`M:L54143`）；10:38 要七天总结（`M:L54181`）；随后 11:50 让拉队友最新版 (M:L54568)，11:54–11:59 提示继续并更换 Kimi Code Key（值脱敏）；12:02 要融合 + go work；12:06 要测试二者、把队友核心作备选；12:10 要求 13:30 前更准、误报更低；12:29 要一周 PDF、并指定 `1218noon` 分支（`M:L55727`–`L55794`）。
- 队友 `origin/1211noon@30c1e9e` 是 v0.13（规则证据门控 + 提示词事实协议 + 风险预测/校准/自进化 v2）；我方稳定核心是 `v0.9-rules-fast` 规则/提示词/策略。
- 12:01 `4306328` 合并新模块/证据，**保留本地 `risk_rules.py`/`agents.py`/`strategy_current.json`**；`FUSION_STATUS.md` L4 记录：直接替换曾导致 **123 个测试失败**，所以采用“逐特性评估、开关化、shadow A/B”。
- 12:05 `d74605d` 接可选 `RISK_FORECAST_ENABLED`；12:26 `a08097a` 加安全护栏并记录 A/B；12:28 `6e26ab2` 一周 release 包；12:34 `9dc0920` 7 页中文周报 PDF；随后 `652e63d` 修正 A/B 口径（分母/混杂）。

### 4.2 两条线的真实对比（`reports/fusion/AB_MEASUREMENTS.md` L3-39）
| 核心 | 真实 EHS clear dev（19） | normal dev（30） | 结论 |
|---|---|---|---|
| A = 当前稳定核心 | 19/19 有效、**0 漏报**、Macro P/R/F1 0.867/1.000/0.900 | 30/30 有效、FPR **10.0%**（3/30）、alert 4/30、abstain 8/30 | 保留为默认 |
| B = 队友 v0.13 core 候选 | 18/19 有效（1 失败）、**15 漏报**（有效 83.3%；失败计无发现约 84.2%）、Macro F1 0.173 | 27/30 有效（3 失败）、FPR **3.7%**（1/27，分母不同不可比） | 备份为 `backup/teammate-v0.13-core` / tag `candidate-v0.13` / `candidates/v0.13` |

- 关键 caveat：两套 dev 都参与过迭代、各跑一次、非盲、无逐类 CI/显著性；A 用 `base64`、B 用 `data_uri`（未控混杂）；B 自报 43 样本 Macro F1 0.891 / FPR .080 / miss .023 是**另一数据集**，不能并列；**只能作方向性工程证据，不证明 A 更优，不替代 blind_v1**。可选 forecast 开关未被这次 A/B 验证。
- 更硬的反证：DS-A 回放 blind_v1 facts 发现 v0.13 会产生 **17/19 假 spill**；v0.13 的 86 条/等未整文件吸收。DS-B 的跨审又找出 `risk_068` 同时存在 `present` 与 `missing/detached` 的冲突未归一化，必须先修冲突、重放 140 facts 无新增 normal FP 后才可谈“未确认试剂身份门窄豁免”（`T#34`–`T#37`、`T#39`）。

### 4.3 评审抓到的三个 blocker（`reports/fusion/final_review.md` L9-18、L20-90）
- **B1 口径错配**：README/ITERATION_REPORT 把只在队友 v0.13 核心测得的 0.321→0.891、FPR 0.44→0.08 写成“本轮融合成果”，但 HEAD 的策略仍是 `v0.9-rules-fast`，核心规则/提示词未采用 v0.13 → 文档必须标明“候选分支成绩、未在本 HEAD 复测、不是验收”。
- **B2 发布证据不在 HEAD**：`reports/release/` 当时整目录 untracked；`verify_release.py` 实跑 FAIL、13 项哈希不符；文档还停留在 776 passed。后续以 `6e26ab2`、旧包归档与新 `reports/release_next/` 区分处理。
- **B3 可选 forecast 的 mock 语义错误（仅在 `RISK_FORECAST_ENABLED=1` 时）**：mock/simulated 候选被 `_rule_confirmed_types` 纳入 `rule_confirmed`，`probabilities.ppe_missing=0.1172` 被抬成 0.85、`overall_level=high`、`predicted_risks=[ppe_missing]`。修复后：模拟 LLM 即使 env=1 也跳过；异常写 `config.risk_forecast_error` 且原报告仍保存；默认 off；新增 `tests/test_risk_forecast_integration.py` 5 个用例（`a08097a`、`reports/fusion/swarm_forecast_tests.md` L8-36、L56-71）。**该可选路径从未做真实视觉/端到端验收，`rule_confirmed` 只是展示标签，不是安全门。**

### 4.4 12-18 上午的 release 审计与增量候选包
- `release-auditor` 只读审计（`reports/release/RELEASE_AUDIT.md` L9-24、L28-78）：B1 旧 zip 哈希/内容不一致（6 文件不匹配、25 项、插件 0）；B2 旧 GitHub 同步脚本会纳入 61,569 文件/2.51GB（含 `.venv`、`data`、`reports` 及被忽略的凭据承载文件名）→ 必须改显式 allowlist；B3 回滚文档依赖不存在的 tracked diff、策略未批准；B4 `pip check` 缺 httpx。
- 后续处理（可写为“部分缓解、未全部关闭”）：旧包 `reports/release/` 明确归档，不再当 HEAD 证据；`release-readiness` 撤回“旧包/850 与 HEAD 混淆”的旧缺陷；`release-next` 构建 `reports/release_next/`，绑定冻结代码 `b0ac939`（打包时 HEAD `98d0807` 仅文档增量），26 release files/17 evidence/28 SHA/11 语义检查/0 failures，verify PASS；874 passed、2 skipped、2 xfailed、dirty=true；补丁仅含 `app/src/ui/tests`。**旧包与同步 allowlist、依赖一致性没有在快照内看到彻底修复证据；最终候选包仍是 NO-GO、非验收。**

### 4.5 周报 PDF（用户 12:29 的“一周调试流程”要求）
- `9dc0920` 生成 7 页中文周报（`reports/release/` 下 PDF），Lead 在 `M:L55958` 前后发用户：“周报 PDF 已发你……已推到 1218noon，commit 9dc0920，没有推 1211noon-opt”。这只是周报；后来 12-19 的 25 页结题报告是另一份（task-22）。

---

## 5. 阶段 5：Kimi 仲裁、LabScope GUI 合并、边界/焦点修复与可发布口径（12-18 13:00–18:30）

### 5.1 Kimi Code 与 blind_v2
- 用户 13:19 指定两点切 Kimi K3.1 Pro 主导（`M:L56499`）；13:21 要求继续跑优化。Kimi Code 第三轮逐批处理 105 条争议（`48d358a`→`ed8df96`，13:38 完成）。
- Kimi 额度/429/上下文等问题导致部分任务中断（`T#84`：Kimi 429 的 task-11/12 由 lead 接盘）；用户也质疑“kimi 额度有没有消耗”（`M:L54551`、`M:L54560`、`M:L58867`）。团队并非无障碍自动跑完：有模型限流、上下文耗尽、内存压力（用户 14:44 提醒清内存 `M:L58970`；23:34 团队消息记录“内存 4.1GB，限 3 路轻量” `T#106`）。
- 14:08–14:10 `40a9788`/`3dd9d0b`：Kimi Code 对 no-input FN 分桶的复查认为 focused 触发已覆盖；不是新盲测、不调阈值。

### 5.2 LabScope GUI 的冲刺（真实浏览器，而非只看源码）
- 15:13 `65c90c2` 合并队友新版 GUI：LabScope 分析工作台、上传校验、事件复核筛选。15:30 用户要求拉队友分支 GUI 合并（`M:L59913`）；之后：
  - 15:34 `4f4534f` 无效上传被拒时保留上一份报告；`b5446a8` 记录合并与验证。
  - 15:54 `4229046`：报告媒体与 YOLO 纠错只读 `reports/uploads`，原图越界拒绝；旧测试图迁到 uploads；事件复核刷新保留详情；861 passed。
  - 17:18 `81ad30f`：统一 stage dropzone（移除重复监听）、tabpanel hidden/aria-hidden/tabIndex 同步、事件详情打开聚焦/关闭回焦；864 passed；真实浏览器 detailFocused/openerFocusRestored 通过、390px 无横向溢出（由 `lab-scope-a11y` 实改、`server-compat-review` 兼容回执，`T#43`–`T#47`）。
  - 18:09 `e423f21`：真实 DragEvent 行为验证（preview drop 与 replaceFile 按钮 drop 各调用 1 次 `setFile`，`dropExactlyOnce=true`；`T#51`、`T#52`）；`c3c987d` 记录视频上传行为与 frames 边界审计（`T#61`）。
  - 27 条硬分歧/临时 no：联系表、空白表、复核队列（`2ab038e`、`62a32b9`、`b28fb32`）；另外 `b28fb32` 含 LabScope visual smoke。人工标签仍未回填。
- **媒体/frames 越界（task-6）**：`T#63` 修 `media/correction/frames` 列表统一 `_resolve_report_frame_source`；根 junction 从双 200 改为 404/400，列表空，合法帧 200；四类恶意文件名 400；`3d0f32c`；`tests/test_server_api.py` 28 passed + 2 skipped；全量 874 passed / 2 skipped / 2 xfailed。2 skip 是 Windows 文件 symlink 权限（WinError 1314），task-7 待有权限环境复验；**不是全部通过**。

### 5.3 release 口径与授权
- `T#58`/`T#60`：只认当前 `e423f21/864`；旧包 813 与 POST 850 按归档/增量区分；NO-GO 不变；旧包不作为 HEAD 证据。
- `T#69`：6/6 官方公开渠道，0/6 授权专用渠道，0/6 已授权；所有材料仍 `pending_permission`，不冻结；用户需自行发函/裁决。`reports/fusion/blind_v2_authorization_contacts.md` 是公开渠道登记，不是授权书。

### 5.4 规则加固：斜杠状态、未确认试剂窄豁免
- 12-18 上午已落地：slash 状态归一化（`79782e4`）、未确认试剂 open/sealed 被吞修复（`f860eb2`、`cb2bee8`）、orphan 复用归一化（`a3b7ace`）、默认关闭窄豁免 `186978a`；Kimi/DS 跨审要求不用 blind_v1 调参数（`POST_RELEASE_1218NOON.md` L7-10）。
- 口径：`SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION` 默认 off，必须同时满足 trusted `label_precheck` + complete/all_sides + region visible + GHS false + conf≥0.7 + container evidence + not fuel-like；open/unconfirmed 默认仅 `RR-REAGENT-OPEN-001 uncertain`；**并非新盲测验证**（同 L8-9；`FUSION_STATUS.md` L10）。

---

## 6. 阶段 6：Shelf/Storage 的证据、审计与 HOLD（12-18 18:30–24:00）

### 6.1 shelf 快通道：保留 + 冻结 + 审计，不是退役
- **裁决**（`shelf_fastpath_decision.md` L7-36）：保留 `placement=="shelf"` 快通道，本次不删除、不加 `label_check_complete/ocr_complete` 硬门、不降 confirmed。独立复算 189 份既有报告：
  - clean 140：禁用 shelf 后 changed 0；normal30：changed 0；real EHS 19：changed **1**（仅 `ehs_023_nefu_20250708_p04_016` 丢 confirmed `reagent_management`）；合计 188 不变、0 gained、1 lost。
  - 推算 real final2：reagent TP 4→3、FN 0→1、recall 1.0→0.75；总 TP 19→18、样本漏报 0→5.26%；micro F1 .8444→.8182。**保留召回不等于认可机理**：ehs_023 标注是未分类存放，focused 反证 has_label_issue=false、has_storage_issue=true；shelf 承担的是 material TP。
  - 根因：`risk_rules.py` 的 shelf 分支在常规 `checked` 分支之前直接 `add_label("confirmed")`，依赖 orphan 升格；因此规则卡“需完整标签检查”与实现例外不一致（L38-48、L50-63）。
- **可审计影子**（`T#79`；`af36f39`）：189 份内存影子 decision_changed=0，仅 ehs_023 audit_changed=1（needs_human_review false→true），confirmed 数 35/6/14 不变；字段 `fastpath=shelf_visible_region`、`label_check_complete=false`、`needs_human_review=true`、human_review_reason/prompt、evidence_caveat、orphan_adopted/precheck_item_id=1/linked_item_id=null。
- **实现与 UI**（`4fa50e6`、`cbc78ac`；`shelf_audit_implementation.md` L7-50；`shelf_audit_ui.md` L3-20）：字段贯通 `RiskFinding`/agents/arbitration 输入快照；仅严格三条件（fastpath + label_check_complete===false + needs_human_review===true）在报告 UI 显示人审提示，普通 finding 不显示，confirmed 状态/样式不变；23 单元+1 集成，全量 898 passed；UI 后 900 passed，真实浏览器 `shelfAuditShown=true`、`normalFindingHasNoShelfAudit=true`。
- **退役 HOLD**（`T#78`；`shelf_fastpath_retirement_review.md`；`32eb20e`）：storage 仅有提案、无结构化实现/验收，不得退役；正式 atomic cutover 需 clean 140/140 changed=0、normal 30/30 changed=0 且新增 FP=0；real EHS 19/19 输出 changed=0、TP19/FN0、reagent TP4/FN0、FP≤7，且 ehs_023 由 storage 证据支撑；否则回滚 shelf。

### 6.2 storage：设计—adapter—负例—加固—影子（没有任何一条等于“已验收”）
1. **提案**（`fb94bc5`，`T#74`）：标签与存放分轴；专用 `storage_precheck` 来源、同区共同存放、直接混放、无可见隔离 + 堆积/袋装混放才可 confirmed；`storage_issue=true`/自由文本/OCR 空/示例 inventory 不能单独确认；additive shadow → atomic cutover。
2. **纯函数 adapter**（`2d8b833`，`T#88`、`T#89`；`storage_sidecar_adapter_impl.md`）：`load_sidecar` 校 schema/ID/SHA/尺寸/bbox/来源，重复 ID/越界/非法字段整份拒收；`normalize_tri_state` 只认 JSON true/false/`"unknown"`；`observation_id` 确定性；`observation_to_fact` 只增 `storage_observations` 不覆盖；`sidecar_summary`。43 tests，全量 943 passed。**default shadow/off，未接主流程、未改规则输出。**
3. **负例探针**（`T#93`；`storage_negative_probe.md` L8-20）：`observation_to_fact({}, obs)` 与列表形式都接受 `source="vlm"`/任意 ID/无 zone；`load_sidecar` 同记录拒收 → 旁路成立。独立 `storage-schema-review` 确认 BLOCKER（`T#94`）。
4. **统一校验修复**（`b3c9c2c`，`T#95`）：`observation_to_fact` 必须提供 image_sha256/source_image/image_size 上下文，单条/列表统一走 `_normalize_observation`；重复 ID、显式 None、不可信 source/check_type、unknown zone 拒绝；只增 facts、不接主流程；sidecar tests 43→53。
5. **轻量复核残留**（`T#105`）：`unknown area`/`未知区域`/`N/A`/`看不清` 可过；空白 `source_image`；120 vs 120.0 不同 ID 双计；未声明字段透传 → `466a2cf` 统一收紧（location 语义黑名单、strip、数值归一、字段白名单）；sidecar **64 passed**（`storage_adapter_semantic_hardening.md` L7-17）。
6. **Additive shadow**（`T#103`；`storage_additive_shadow.md` L1-24）：`src/reagent_storage_rules.py` + 扫描脚本；189=140+30+19 全部扫描，**真实 storage_observations=0、invalid 0、shadow candidates 0**，报告 `not_evaluated_no_real_sidecar`；shelf baseline 189/189；定向 91 passed、全量 991 passed。**零计数不是验收通过。**
7. **Provenance 设计**（`T#104`）：真实 sidecar 只能由受控 runner 从真实图片当次专用结构化模型响应机械生成；签名 run manifest 绑定图像 SHA/尺寸、raw response/payload/sidecar 摘要、run/model/prompt/schema 版本；authorized release 才可进入可信规则；禁止从 focused JSON/CSV/storage_issue/evidence/hit 生成确认事实；189 份不得回填。**仅设计，未跑模型、未改 src。**
8. **真实预检 pilot（task-29）于 12-19 02:31 完成**（`T#135`、`T#140`；详见 §7.4）：3 张真实 EHS 试剂柜图（不在 189 dev/blind_v1）实调 `glm-4v-flash` → 3/3 有效 `storage-sidecar-v1`、3 条真实 observation；三态字段完整率 24/24（complete≠correct）；shadow candidates=0，3 条都 not_confirmed，failed_conditions 为 `mixed_storage_observed` 与 `accumulation_or_bagged`（模型均判 false）——未调 prompt/规则追候选，零候选≠无风险；首轮 3 图被 HTTP 400（code 1210，max_tokens 2048 超出 GLM [1,1024]）拒收，改 1024 后成功。产物 `reports/fusion/storage_pilot_report.md`（255 行）+ runs；manifest **未签名**，只是 pilot 审计、非 provenance_verified/release。**189 份 dev 的 storage_observations 仍为 0、仍 `no_real_storage_sidecar/not_evaluated`；shelf 仍 HOLD；不得写“storage 验收通过”。**

### 6.3 GUI/API/Key/Pool 审计链（从截图到 P0 修复）
- `gui-screenshot-cdp`（`T#119`；`gui_screenshot_review.md` L10-21、L32-47）：Edge 159 headless+CDP、file:// 离线演示；桌面 1440×1000 0 越界/0 裁切、22 个交互节点 hit-test 全中、首屏=整页；手机 390×844 无横向溢出、按钮完整、整页 1253；抽屉/设置模态/Esc/方向键正常；blocker=0；但发现 F-01（面板无焦点环、手机 Tab4 scrollY 0→161）、F-02（触控偏小）、F-03（负 margin 假阳性）。**截图仅离线演示态，不代表真实在线分析输出。**
- `api-settings-smoke`（`T#121`）：23/23 不变量通过；发现 G1 掩码/空 Key 换 base_url 把旧 Key 绑定或发送；G3 env Key 被保存写入 config；G4 无 Kimi preset、测试连接硬编码 temp=0；G5 Pool 缓存旧 LLM 300s。`api-onboarding`（`T#118`）：单一 OpenAI Chat Completions 视觉接口，仅 data_uri/base64（url 过期）；测试连接只发文本 Reply OK，通过≠视觉可用；Key 回显脱敏但明文落盘；Kimi Code（api.kimi.com/coding/v1，temp 0.6）≠ Moonshot 开放平台；Kimi 预设未经真实视觉流水线验收。
- `orchestration-design` + `pipeline-role-audit`（`T#113`、`T#122`）：默认 perception 主 VLM 只产 facts、`evaluate_risk` 唯一判定、analysis/review 默认不调用 LLM、统筹是代码顺序而非 LLM planner（73 份报告 tool_calls=0、148/148 findings selected_source=rules、model_calls 3–6/样本）；发现 focused 旁路、R1/R2 实关、后置改判不回写；本地 qwen2.5vl:3b 单图 9.46s/5.26GB、PPE/风险 null，不得终判或独立复核；forecast 只后处理不改 findings。
- Lead 修 `override_env`（`8aaca00`，`T#114`；`settings_override_fix.md`）：默认 false 保持 env 优先；用户勾选后才页面配置接管；新增真实生效提示与 Kimi Code preset（`https://api.kimi.com/coding/v1`、`k3.1-pro`、`data_uri`）；17 settings tests、全量 1005 passed；无真实 Key 改动。**仍是单套共享模型配置，无 per-role。**

---

## 7. 阶段 7：P0 裁决链、Key/Pool/GUI 加固、1044 回归与结题（12-19 00:00–02:15）

### 7.1 用户要求“下一步/结题”
- 00:35/00:38 用户明确要结题 PDF+PPT+真实演示截图，讲开发问题与解决，重点写 teamwork/swarm（`M:L63726`、`M:L63737`）；Lead 给出时间线 12/20 冻结 → 12/22 初版 → 12/23 定稿、最晚 12/24，并列明未达标项（`M:L63750`）。
- 01:47 用户追问“这就结题了吗，所有问题和后续环节的问题都解决了吗？后续没有更好的多agent方案了吗？”（`M:L65318`）；Lead 明确“工程结题 ≠ 验收达标”，列出已解决/未解决/更好的多 Agent 方向（`M:L65381`）。
- 01:56 用户要求“把没解决的做了，不能宣称的去做，更好的下一步 123 并行”；01:58 指定后续详细聊天记录+进化过程 PDF/PPT 交给 GPT；02:03 GPT 不可用，先发 build_v2、把剩余活派下去（`M:L65452`、`M:L65478`、`M:L65554`）。02:05–02:06 Lead 派 6 路（task-25～31；`T#130`–`T#136`）。

### 7.2 P0 修复链（关键交付）
| 修复 | 根因 | 修复内容 | 验证/证据 |
|---|---|---|---|
| focused_review 旁路（F1/F4） | `review_image` 在仲裁/规则/复核之后直接 `extend`；非 PPE 命中直接构造 `confirmed`/0.85、`arbitration={}`、`needs_human_review=false`、硬编码 `source=commandcode` | 只产出 `uncertain`/`second_opinion`/`severity=uncertain`、`needs_human_review=True`、完整 `arbitration`（`selected_source=focused_second_opinion`、`independent_verified=False`）；evidence_chain 记录实际 provider/model/base_url（不记 Key）；默认仍 off | `50eb060`；`p0_arbitration_fixes.md` L10-14；`focused_review_audit.md` L14-25、L80-102；真实管线内存探针；189 dev shadow R1/R2 命中 0 |
| R1/R2 实际关闭（F2） | `strategy_current.json` 的 `evidence_rules: []` 覆盖了 pipeline fallback；模块默认 R1/R2/R4/R5、pipeline fallback R1/R2、配置三者不一致；单测不传 enabled 掩盖 | 配置改 `["R1","R2"]`；`DEFAULT_RULES=("R1","R2")`；pipeline 用 DEFAULT_RULES；统一口径 + 契约测试 | `50eb060`；`p0_arbitration_fixes.md` L16-20；189 份影子 R1/R2 命中 0（无判定变化） |
| 降级不回写（F3） | `apply_rules` 只改 status/severity/review_verdict/uncertainty；不碰 arbitration/rule_status/rule_facts/快照 | 命中后写 arbitration（保留 input，改 review_opinion/selected_source/reason，post_arbitration.before/after）；同步 rule_status=uncertain、confidence≤0.49、needs_human_review=True 与 `config.rule_findings` 快照 | `50eb060`；`p0_arbitration_fixes.md` L22-35；定向 166 passed |
| 后置改判审计断链 | evidence_recheck、ppe_zoom 重入/第二意见、goggles veto、跨帧 time_fusion 可改状态/追加，未统一写 arbitration | 新增 `src/post_arbitration_audit.py`：`downgrade_with_audit`/`ensure_post_arbitration_audit`/`annotate_post_arbitration`；接入 5 条路径；不改业务条件，默认 off 路径保持 | `f942752`；`post_arbitration_audit_fix.md` L8-40；新增 8 tests；全量 **1044 passed / 2 skipped / 2 xfailed** |
| 设置 Key 端点滥用（G1/G2/G3） | `"********"` 是 truthy；校验层把掩码映射回旧 Key；换 base_url 可把旧 Key 绑定/发出；env Key 可能被写入 config | `_placeholder_api_key`、`_saved_llm_settings`；占位 Key + 换 base → 400，保存不落盘、连接测试零 urlopen；显式新 Key 才可换端点；占位保存只用同 base 的 config 旧 Key，不把 env Key 写盘；override_env 占位 400 | `6516fb8`；`settings_security_hardening.md` L11-55、L57-75；`test_gui.py` 37 passed；全量 1033→1036 |
| Pool 复用旧 LLM 300s（G5） | `PipelinePool` 缓存键不含 LLM 配置；保存后池内旧 pipeline 仍服务 | 生效配置摘要（provider/base_url/model/image_format/key hash/override_env）SHA-256 入缓存键；明文 Key 不入键/日志/stats；旧摘要实例退休：空闲即 close，使用中/创建中在请求结束后 close；并发探针 641 请求 0 异常 | `6516fb8`；`pipeline_pool_llm_cache.md` L9-70；`tests/test_runtime.py` 16 passed |
| GUI 焦点/触控 F-01/F-02 | `.panel:focus{outline:none}` 清掉焦点环；手机聚焦大面板自动滚 161px；触控 55×19.2 / 17×25 偏小 | 保留 tabindex 契约；`:focus:not(:focus-visible)` + `:focus-visible` 3px 青环 + 外晕；`#panel-result{scroll-margin-top:240px}`；`换一组` 71×39.2、手机 `#help` 44×44；负 margin 吸收不改布局 | `6516fb8`；`gui_focus_touch_fix.md` L7-13、L50-60；真实 Edge 探针；全量 1036 passed（随后 1044） |
| storage adapter 旁路 | `observation_to_fact` 未复用 `_normalize_observation`；单条/列表/显式 None 入口校验不一致；元数据残留 | `b3c9c2c` 统一校验 + 图像上下文 + 重复 ID/None/unknown zone；`466a2cf` 语义白名单、location 黑名单、strip、数值归一；64 sidecar tests | `storage_negative_probe.md`、`storage_adapter_semantic_hardening.md`；`T#93`–`T#105` |

### 7.3 最终回归与既有结题材料
- `f942752` 后全量：**1044 passed, 2 skipped, 2 xfailed, 3 warnings in 27.94s**（`reports/defense/report/pytest_full.txt`；`reports/defense/README.md` L9、L21）。2 skipped 是 Windows 文件 symlink 权限；2 xfailed 为既有 strict-xfailed，非本次失败。
- `0a92a32`（01:50）：既有结题报告 PDF **25 页 / 15,335,279 bytes / SHA-256 `0087A830CAF351A26FB405A1C66FD256FA4AE476DBF21E6B464BDA264A5929EE`**；PPT **15 页 / 16:9 / 624,060 bytes**；11 书签、3 张真实 Edge 截图、1044 pytest 原始日志、verify FINAL PASS；口径：NO-GO、0.9859/9.711 子目标、blind_v1 FAIL 42.11%、blind_v2 非金标、EHS 19 与 normal30 仅探针（`reports/defense/README.md` L1-24；`reports/defense/report/README.md` L7-37；`reports/defense/ppt/讲稿大纲.md` L9-29）。
- 这份既有 PDF/PPT 是“工程结题”材料；用户 01:58 要的“**详细聊天记录 + 软件进化过程**”PDF/PPT 留给 GPT（task-30），本素材是它的输入（task-31）。

### 7.4 素材写作期间的新回执（02:18–02:34，`T#137`–`T#141`）

> 这两项完成于主会话快照之后、团队聊天室 02:34:40 快照之前；是**补充动态状态**，不改变整体 NO-GO。指令见 `T#137`–`T#139`：`second-opinion-impl`（shadow-only 第二意见引擎）、`roles-registry-finish`（model_roles 测试/registry 文档）、`real-vision-canary-finish` 在快照时仍在进行，未见完成回执，**不能称已完成**。

**task-29：storage 真实预检 pilot（候选/shadow-only，非 189 验收，shelf 仍 HOLD，未提交 git；`T#140`）**
- 正式 run `sp-20261218T182234Z-2d663adf`：3 张真实 EHS 试剂柜图（不在 189 dev/blind_v1），`glm-4v-flash`（host `open.bigmodel.cn`，base64）→ 3/3 有效 `storage-sidecar-v1`、3 条真实 observation；经现有 `load_sidecar` + `evaluate_storage_shadow` 复核。
- 8 个三态字段完整率 **24/24 = 100%**（true 12/false 12/unknown 0；confidence 均 1.0；**complete≠correct**）。Shadow candidates=0；3 条均 not_confirmed，failed_conditions=`[mixed_storage_observed, accumulation_or_bagged]`（mixed=false、disordered=false、bagged=false）；未调 prompt/规则追候选；**零候选≠无风险**。
- 试错：首轮 `sp-20261218T182125Z-d8409488` 3 图全被 HTTP 400（code 1210，runner 初始 `max_tokens=2048` 超出 GLM [1,1024]）拒收，0 sidecar、拒绝留证；改 1024 后正式轮成功。累计图片尝试 6、正式轮成功 provider 调用 3、有效 sidecar/obs 3/3、被拒项 3。
- 产物：`scripts/storage_precheck_pilot.py`；`reports/fusion/storage_pilot/runs/...`（raw/content/payload/sidecar/shadow/manifest `storage-pilot-run-manifest-v1` **未签名**）；`reports/fusion/storage_pilot_report.md`（255 行）；README。完整性复核 44/44；Key/Bearer/Authorization 扫描 0 命中；未改 src/主流程/189 报告/blind_v1；HEAD 仍 `0a92a32`、未 commit。
- **保留声明**：189 `storage_observations` 仍 0、仍 `no_real_storage_sidecar/not_evaluated`；未签名 manifest 仅 pilot 审计，**非 provenance_verified/release**；shelf 保留并继续 HOLD。可接活：人审 3 份 sidecar（尤其 mixed/bagged/disordered=false 与 confidence=1）、获批后独立新 run、签名 manifest+release registry、runner 请求/重试埋点、189 additive/cutover 复评仍 HOLD。

**task-28：real-vision canary 低量实跑与收尾（≤2 张合成样例；未跑 blind_v1、未提交、未打印 Key；`T#141`）**
- `overall PASS`、`flow PASS`、**Gate A 2/2 PASS**、退出码 0、端到端 **50.7 s**。直连探针 ok（HTTP 1/1、parse_ok、2427 ms、1685 tokens）；Pipeline 2 张均 `mode=api`、LLM=`OpenAICompatibleVisionLLM/api`、`report.model_calls=3+3=6`、`analysis_errors=[]`、HTTP 6/6、wall 33.4 s / 14.6 s、findings 5 / 1（facts 非空可解析、报告 JSON 可解析、风险输出存在）；合计 HTTP **7/7**、重试 0、失败 0、tokens **22,272**（prompt 20,398/completion 1,874，usage 缺失 0）；无 429/401/timeout。
- 识别观察（informational，**非完整 Gate B**）：正例 `synth_flammable_near_heat_02` 命中 flammable_near_heat 且 confirmed（0.99）；正常对照 `synth_confuse_04` 仅 1 条 rejected、无 confirmed/warning → expected_match。**onboarding §6 的完整 5+2 Gate B 未运行，不能声称识别验收通过或准确率。**
- 改动：仅 `scripts/real_vision_canary.py` 1 行真 bug 修复（`_resolve_synthetic_images` 对带后缀 bare 文件名补查 `data/synth/`；修复前默认 dry-run 报“合成样例不存在”，修复后 `preflight_ok=True`）；其余未改。报告：`reports/fusion/real_vision_canary.json`（30,060 B）、`reports/fusion/real_vision_canary.md`（147 行）、`reports/fusion/real_vision_canary_work/`（7 文件）；9 个产出文件真实 Key/凭证形态扫描 0 命中；工作日志 UTF-16→UTF-8。可接活：获批后跑完整 Gate B、人审 2 张 report（5+1 条）、独立复核、dry-run 预检例行化、决定是否提交脚本。
- **结论边界**：这证明了“现有 Pipeline 对 2 张合成图能真实走通 API 通路（Gate A）”并改正了一个样例名解析 bug；**不是** 5+2 识别验收，**不是** 盲测准确率，也**不改变**“真实风险验收 NO-GO”。非智谱真实视觉 E2E、文本连接测试的真实视觉 payload 验证仍待做。

---

## 8. 问题 → 诊断 → 修复 → 证据（汇总表，供 GPT 做“问题与解决”章）

| ID | 时间 | 问题/症状 | 诊断（根因） | 修复/处置 | 证据（commit/报告/测试） | 结局 |
|---|---|---|---|---|---|---|
| P01 | 12-11 | 旧检测 test mAP 0.9161 看似达标 | train/val/test exact/near duplicate；指标被泄漏抬高 | 旧结果作废；strict-v2 干净划分重训；calibrated threshold | `lab_yolo_progress.md` L45-63；`9292716` | 主动降到 0.6903；后续另建 ChemEq25 干净 25 类 |
| P02 | 12-16～17 | 训练/候选图片脏、非实验室/杂志封面；误报高 | 数据来源不合规、与任务域不符；护目镜-only 被当风险；缺任务上下文 | 清洗候选 + 用户确认；建 140 张干净 dev（22 合成风险+118 正常）；goggles-only→warning；补 `chemical_handling`；四模复核两漏洞 | `M:L45549`、`M:L45699`、`M:L46486`、`M:L48326`–`L48488`、`M:L48686`；`lab_yolo_progress.md` L199-204 | 39.8→24.6% FP，Macro F1 .526→.565，条件漏报 9.1%，690 passed；但精确率仍低 |
| P03 | 12-18 09:46 | 用户质疑“0.9859 准确率是真的吗” | 0.9859 是 25 类器材检测且 test 有 49/445 近重复；被误读为风险准确率 | 近重复剔除复测 0.9863（396 张）；拆清口径（非风险、非 90 类）；taxonomy/消费审计 | `M:L53490`、`M:L53529`、`M:L53625`；`chemeq25_v3/SUMMARY.md` L8-12；`T#7`、`T#11`、`T#16` | 0.9859 成立但有明确边界；不能当整体准确率 |
| P04 | 12-18 | 端到端真实漏报仍高 | blind_v1 19 张冻结单次：TP11/FP5/FN8，42.11%；reagent recall 0.5、flammable 0.8；19 张 dev 0 漏报/watch 探针不等于真实泛化 | **不调参、不重跑**；结果冻结；失败分析只供 blind_v2 设计；blind_v2 人工双标/仲裁/授权 | `ACCEPTANCE_SUMMARY.md` L80-105；`T#23`；`f5100e0`、`fb4c4d3`、`1a536f5` | FAIL / NO-GO（未解决的真实泛化问题） |
| P05 | 12-18 | 速度/事件之前假通过：9.889 FPS 但 PPE 事件未触发 | 事件校验缺陷与速度分开；GT PPE labels/sensor 限制 | 修 PPE 事件链；fixed2 116 帧 9.711 FPS、event_count=1、PASS | `SUMMARY.md` L13-14；`benchmark_real_yolo_realtime_fixed2/README.md`；`be522e9` | 速度+事件 harness PASS；非完整风险链、传感器 unavailable |
| P06 | 12-18 | 队友 v0.13“整文件融合”失败、指标宣称错配 | 直接替换导致 123 tests 失败；v0.13 在 blind facts 17/19 假 spill；v0.13 成绩非 HEAD 成绩；mock forecast 语义错误 | 保留 A 核心；只并入模块/证据；B 备份；A/B 同 dev 集；forecast 默认 off + 模拟跳过/异常降级；文档标注候选/非 HEAD | `FUSION_STATUS.md` L4；`AB_MEASUREMENTS.md` L3-39；`final_review.md` L9-18、L67-90；`4306328`、`a08097a`；`swarm_forecast_tests.md` | A 默认、B 备份；forecast 未验收（非验收成绩） |
| P07 | 12-18 | 旧发布包不可交付、同步清单危险 | 旧 zip 25 项/插件缺失/6 文件哈希不符；同步脚本 61,569 文件；回滚无 known-good；依赖缺 httpx | 旧包归档；新建 `release_next` 绑定冻结 commit；verify PASS；明确 dirty 与 NO-GO | `RELEASE_AUDIT.md` L9-24、L36-78；`release_next/VERIFICATION.md` L1-33；`T#71`、`T#73` | 部分缓解：增量包 verify PASS；旧包 allowlist/依赖未见彻底修复 |
| P08 | 12-18 | 上传无效却丢旧报告、拖放重复触发、事件刷新丢详情、焦点丢失 | 客户端未保留上份报告；drop 监听重复；loadEvents 隐式 close；tabpanel 契约与焦点环冲突 | 4f4534f 保旧报告；81ad30f 统一 drop/tabpanel/焦点回焦；e423f21 真实 DragEvent 单次；4229046 事件详情保留；6516fb8 焦点环/scroll-margin/热区 | `T#40`、`T#42`、`T#47`、`T#52`、`T#59`、`T#126`；`gui_focus_touch_fix.md` | 真实浏览器 PASS；864→1036 tests |
| P09 | 12-18 | 媒体/frames 越界：根 junction 可读、恶意帧名 | `_resolve_report_source`/frame 路径校验不统一；未限制直系子文件 | 4229046 仅 uploads；3d0f32c 统一 `_resolve_report_frame_source`；junction 404/400、合法帧 200、恶意名 400 | `T#63`、`T#64`；`server_api_negative_review.md`；`tests/test_server_api.py` 28 passed+2 skipped | 关闭 junction 主要路径；symlink 权限项 skip/task-7 |
| P10 | 12-18 | 设置页“保存成功但没生效” | env 优先覆盖页面配置，UI 仍提示生效；无实际 key_source 展示 | `override_env` 显式开关（默认 false 保 env 优先）；按实际生效提示；Kimi Code preset | `settings_override_fix.md` L7-20；`8aaca00`；17 tests、1005 passed | 解决来源可见性；仍是单模型共享配置、Kimi 预设未真实验收 |
| P11 | 12-18 | `********` 掩码 Key 换端点可将旧 Key 绑到新 base_url；env Key 被保存 | `"********"` truthy；validate_llm_settings 把掩码回填旧 Key；保存用 env Key 兜底 | 占位 Key 守卫；换 base 必须显式新 Key；同 base 占位才用现有生效 Key；不把 env Key 写 config | `settings_security_hardening.md` L11-55；`T#121`、`T#125`；`6516fb8`；37 GUI tests | 修复并加 20 条参数化回归；未用真实 Key 测试 |
| P12 | 12-18 | 改模型设置后仍用旧 LLM（最长 300s） | PipelinePool 缓存键不含 LLM 配置 | 生效配置 SHA-256 入键；旧实例退役；并发请求安全关闭 | `pipeline_pool_llm_cache.md` L9-70；`T#124`；`6516fb8`；16 runtime tests | 修复；641 并发探针 0 异常 |
| P13 | 12-18 23:44～00:02 | focused_review 可直接 confirmed；R1/R2 实关；降级审计断链 | focused 在仲裁后追加、自评 confirmed；`evidence_rules=[]` 覆盖 fallback；apply_rules 只改顶层 | `50eb060`：focused 只只读第二意见+人审；R1/R2 显式开启；统一写回 arbitration/快照 | `focused_review_audit.md` L14-25；`p0_arbitration_fixes.md`；`T#120`、`T#122`、`T#127`；189 影子命中 0 | 修复；默认 focused 仍 off；不改变 189 份 dev 判定 |
| P14 | 12-19 01:00 | 后置改判未回写仲裁 | evidence_recheck/ppe_zoom/veto/temporal 在仲裁后改状态但缺审计 | `f942752` 统一 helper，写 source/before/after/reason；不改判定条件 | `post_arbitration_audit_fix.md` L8-40；8 新 tests；1044 passed | 修复；默认关闭路径仍非生产验收 |
| P15 | 12-18 23:12 | storage `observation_to_fact` 可绕过 source/id/zone/图像校验 | 单条/列表入口未统一 `_normalize_observation`；上下文缺失；校验漏洞 | `b3c9c2c` 统一校验+上下文+重复/None 拒绝；`466a2cf` 语义白名单/归一；64 sidecar tests | `storage_negative_probe.md` L8-20；`T#93`–`T#105` | 旁路关闭；真实 sidecar=0，未验收、不接主流程 |
| P16 | 12-18 18:31 | shelf 快通道被指“不满足完整标签检查却 confirmed” | 规则卡 vs 代码例外；ehs_023 真实依赖；禁掉会丢 1 个真实 TP | 保留快通道并冻结边界；加审计字段+人审提示（不改判定）；storage 纠偏设计+additive 验收门；退役 HOLD | `shelf_fastpath_decision.md` L7-36；`shelf_audit_implementation.md`；`shelf_audit_ui.md`；189 重放 0 判定变、仅 1 audit 变 | 风险已知且可见；未退役；storage 0 观测 |
| P17 | 12-18 下午 | 未确认 open/sealed 试剂风险被吞；斜杠标签状态误读 | negative 集合未含 missing/detached；`present` 与 `missing` 冲突；未确认身份门过严/过松权衡 | slash 状态归一化 `79782e4`；open 候选默认 uncertain `f860eb2`；窄豁免默认 off `186978a`；orphan 归一 `a3b7ace` | `POST_RELEASE_1218NOON.md` L7-10；`FUSION_STATUS.md` L10；`T#34`–`T#37` | 规则更稳；窄豁免无新盲测验证、不得外推 |

---

## 9. 指标变化账本（写图表时请按“口径列”照抄限制）

### 9.1 检测器（注意：三套不同数据/模型，不能连成一条“总体准确率曲线”）
| 指标 | 数值 | 数据集/范围 | 证据 |
|---|---|---|---|
| 旧划分 YOLO26m test mAP@50 | 0.9161（P .8909/R .8847；mAP@50-95 .7369） | 90 类统一数据旧划分；**发现近重复后作废** | `lab_yolo_progress.md` L45-54 |
| strict-v2 重训运行时 mAP@50 | **0.6903**（默认阈值 P .8236/R .8109/F1 .8172） | 干净划分 test 933；不是旧 0.9161 的延续 | 同 L56-63 |
| 专家/融合 val 最佳（未晋升） | 四路 WBF 0.6335/0.5286；v7 五路 0.6366/0.5308 | val，仅研究；未测 test | 同 L64-80 |
| ChemEq25 v3 test mAP@50 | **0.9859**；mAP@50-95 0.6856；P .949/R .963 | **仅 25 类化学器材**，YOLO11n，test 445；train 3179/val 893；0 标签错误 | `chemeq25_v3/SUMMARY.md` L3-12 |
| ChemEq25 剔除近重复后 test | **0.9863**（P .949/R .962） | 396 张（剔除 49 张 dHash≤5）；证明非重复刷分 | 同 L11；`M:L53529`、`M:L53625` |
| Combined expert 微基准 | CPU 5.39 FPS；CUDA 39.75 FPS；fallback PASS | 75 张 warm；CPU/CUDA 环境不同；仅性能/回退，不是风险验收 | `ACCEPTANCE_SUMMARY.md` L50-68；`T#26` |

### 9.2 Streaming 与风险开发
| 指标 | 数值 | 口径/边界 | 证据 |
|---|---|---|---|
| 早期实时 benchmark | 9.889 FPS、p95 15.38 ms、drop 1.7%，但 event validation FAIL | 速度 PASS、PPE 事件未触发；不可当整体通过 | `chemeq25_v3/SUMMARY.md` L13-14 |
| fixed2 | **9.711 FPS**、p50 23.93 ms、p95 29.67 ms、drop 3.3%、event_count=1、PASS | 116 帧单一案例；yolo11n + GT PPE labels；慢路径模拟；sensor unavailable | `streaming/benchmark_real_yolo_realtime_fixed2/README.md` L10-18 |
| 140 张干净 dev（首轮） | 条件漏报 4.5%、正常误报 39.8%、Macro F1 0.526 | 140 张；22 合成风险+118 正常；非盲 | `lab_yolo_progress.md` L202 |
| 140 张（warning 修正） | 正常误报 **24.6%**、Macro F1 **.565**、条件漏报 **9.1%**、warning 率 24.3%、690 passed | 同上，仍是 dev | 同 L204；`M:L48670`、`M:L48686` |
| 12-18 01:06 状态 | 条件漏报 9.1%、正常误报 19.5%、Macro F1 .580；PPE 探针 precision 44%（4 正中 5 误报）；692 passed | 开发集；检测仍 test 0.7790 | `M:L49479` |
| 真实 EHS 19 张清晰集 | 漏报 0/19、Recall 1.0、Macro P .697；normal30 FPR 13.33%（4/30） | **非盲探针**、迭代过；漏报 0/19 的 95% 单侧上界 14.59%；不能证明 ≤5% | `ACCEPTANCE_SUMMARY.md` L107-121；`lab_yolo_progress.md` L219-220 |
| blind_v1（冻结单次） | **TP11/FP5/FN8；漏报 42.11%；条件召回 57.89%；Macro P/R/F1 .900/.650/.7333；FAIL** | 19 张真实风险；不可再调参/重跑；漏报 CP 95% CI 19.71–67.38%；弃权 26.32%；63.37 s/样本 | `ACCEPTANCE_SUMMARY.md` L80-105 |
| blind_v2（临时） | 147 张；临时 yes 89/partial 36/no 22；25 硬分歧 | **非金标**、授权 pending、freeze=false、不报准确率；6/6 渠道 0/6 获授权 | `swarm_blindv2_integrity.md` L4-10；`T#33`、`T#69` |
| real-vision canary（02:34，task-28） | 2 张合成图：Gate A 2/2 PASS、flow PASS、HTTP 7/7、tokens 22,272、50.7 s；正例 confirmed(0.99)，正常对照 expected_match | **只验证真实 API 通路**；完整 5+2 Gate B 未跑；合成样例，不是识别验收/准确率；不改 NO-GO | `T#141`；`reports/fusion/real_vision_canary.md`（147 行） |
| storage pilot（02:31，task-29） | 3 张真实 EHS 试剂柜图 → 3/3 有效 sidecar、3 obs；三态完整率 24/24；shadow candidates=0；首轮 3 图 HTTP 400 后修正 max_tokens | 仅 pilot/shadow-only；manifest 未签名；189 份仍 0 观测、`not_evaluated_no_real_sidecar`；shelf HOLD；非验收 | `T#140`；`reports/fusion/storage_pilot_report.md`（255 行） |

### 9.3 工程回归（选摘，非连续单调；不同提交/工作树/并行合并）
| 时间/提交 | 计数 | 来源 |
|---|---|---|
| 12-11 初始接入 | 223 passed | `lab_yolo_progress.md` L33 |
| 12-15 PPE 位置修正 | 672 passed | 同 L75 |
| 12-17 warning 修正 | **690 passed** | 同 L204；`M:L48670` |
| 12-18 01:06 | 692 passed | `M:L49479` |
| 12-18 上午合并/门控 | 709 → 749 → 753 passed | `lab_yolo_progress.md` L210-222 |
| 12-18 09:46 | 766 passed / 2 xfailed | `M:L53625` |
| 12-18 10:03–10:12 | 767 → 776 passed | `T#11`、`T#16` |
| 12-18 11:xx–12:xx | 813 → 842 → 844 → 849/850 passed | `FUSION_STATUS.md` L8-10；git `5beaf97`、`51d1188`；`POST_RELEASE_1218NOON.md` L8 |
| 12-18 15:54–17:18 | 861 → 864 passed / 2 xfailed | `T#42`、`T#47` |
| 12-18 18:25–18:38 | **874 passed / 2 skipped / 2 xfailed** | `T#63`、`T#64`、`T#71`；`release_next/VERIFICATION.md` L27-29 |
| 12-18 22:23–23:08 | 898 → 900 → 943 passed | `shelf_audit_implementation.md` L36；`shelf_audit_ui.md` L18；`storage_sidecar_adapter_impl.md` L20 |
| 12-18 23:30 | 991 passed | `T#103` |
| 12-18 23:59 | 1005 passed | `settings_override_fix.md` L18；`M:L63750` |
| 12-19 01:01 | 1036 passed / 2 skipped / 2 xfailed | `T#127`；`gui_focus_touch_fix.md` L13 |
| **12-19 01:10 后（最终）** | **1044 passed / 2 skipped / 2 xfailed / 3 warnings in 27.94s** | `post_arbitration_audit_fix.md` L33；`reports/defense/README.md` L9、L21；`pytest_full.txt` |

> 说明：`passed` 是离线 pytest 数量，不是安全验收；2 skipped = Windows symlink 权限 WinError 1314；2 xfailed 为既有 strict-xfail（非新失败）。旧包/旧提交的数字不能移作当前 HEAD。

---

## 10. 失败、未解决与人工依赖（必须写进 GPT 版，不能只讲成绩）

### 10.1 未解决/未达标
1. **真实风险泛化不达标**：blind_v1 冻结 FAIL（42.11% 漏报），整体 NO-GO；盲测缺人工金标与授权，不能用 dev/probe 代替；blind_v2 临时 yes 89/partial 36/no 22 不是金标。
2. **blind_v2 未冻结**：147 张均 `freeze_eligible=false`、`is_gold=false`、授权 `pending_permission`；25 条硬分歧、临时 no 10 条需人工；6 家机构 0/6 已授权。
3. **shelf 仍 HOLD**：ehs_023 的标签机理错配是已知风险；storage 真实 sidecar 0、observations 0；必须先 additive shadow→atomic cutover 全门通过才可谈退役。
4. **storage 未接生产**：adapter/规则影子/设计完成；`reports/fusion/storage_additive_shadow.md` L3-4 明确 189 份 `no_real_storage_sidecar`、`not_evaluated_no_real_sidecar`、真实 observations=0。task-29（02:31）新增 **3 张真实 EHS 试剂柜图的 pilot**（3/3 有效 sidecar、3 obs、完整率 24/24、shadow candidates=0、manifest 未签名、未接主流程）；这不等同于 189 份验收，也不解除 shelf HOLD；不得写“已完成 storage 验收”。
5. **streaming 边界**：只有 1 个 benchmark case；GT PPE labels；慢路径 VLM/OCR/化学相 simulated；传感器 unavailable；CUDA 在 streaming 不可用；不是完整真实链。
6. **真实视觉 E2E / 识别验收仍未完成**：task-28（02:34）只完成 **2 张合成图的真实 API 低量 canary**（Gate A 2/2、flow PASS、输出可解析；正例命中和对照 expected_match 仅 informational）；完整 onboarding 5+2 Gate B 未跑；连接测试只发文本 `Reply OK`，通过≠视觉可用；Kimi Code 只是预设、未做真实视觉流水线验收；非智谱真实视觉 E2E 未完成。
7. **模型角色仍是单模型共享**：`self.llm` 服务多子调用；无 per-role、无独立性校验；本地 qwen2.5vl:3b 实测不适合终判/独立复核（9.46s/图、5.26GB、PPE/风险 null）；forecast 默认关、未验收；`rule_confirmed` 只是展示名，不是规则来源的严格审计/安全门。
8. **可选后置路径不是生产验收**：evidence_recheck/ppe_zoom/goggles veto 默认仍 off；候选 focused 默认 off；默认路径已有审计写回，但未做真实模型在 blind/dev 上的新验收。
9. **发布与平台限制**：旧 `reports/release` 哈希/zip 不自洽，只宜归档；`release_next` 是 dirty 工作树、冻结 `b0ac939` 的候选增量包（verify PASS ≠ 验收）；2 个 symlink skip 待 WinError 1314 有权限环境复验（task-7）；旧 GitHub 同步清单 allowlist 风险在快照内未见彻底关闭；`pip check` 依赖问题未见最终修复证据。
10. **团队协作本身的失败模式**：Kimi 额度/429/上下文中断；内存紧张（4.1GB 时限制并发；用户要求清内存）；子 Agent 私聊不同步/未在群聊发可接活清单被用户批评；`autocomplete_audit` 发现 @ 候选 12 PASS/8 FAIL 的交互缺陷（未在快照内确认全部修复）；这些限制使“全自动 swarm”成为神话——实际是 Lead 持续派活、催办、接管与最终验收。
11. **无显著性/无成本对照**：A/B 是 dev 单次方向性证据（不同 image_format）；未做逐 Agent token/成本或串行/并行对照，**不报“提速 N 倍”**；offline/edge file:// 截图不代表在线结果。

### 10.2 人工依赖（用户要做/才能推进）
- **blind_v2 人工判决**：25 条硬分歧（`bv2_xxxx` 编号，是/部分/否/无法判断）+ 临时 no 前 10；只能用户/人类专家做，Kimi/模型不能代替金标；Lead 在 `M:L65641` 给出口径：只看画面，不按常识猜；反光/阴影不算泄漏；“像试剂”不能当试剂；看不清不硬判。
- **来源授权与争议裁决**：6 家机构需用户自行确认有权部门/发函/留回执；EHS 45 张中 27 条争议（8 high：ehs_024/027/028/029/032/033/034/043）待用户裁决；授权前不冻结、不作验收。
- **提交/答辩决策**：Lead 建议按真实结果提交并答辩（工程结题），整体 NO-GO；若用户要求“必须漏报达标才算结题”，则需先拿到 blind_v2 人工标签+授权并跑一次，时间不由 agent 决定（`M:L65381`）。
- **预算/资源/模型选择**：Kimi 额度、DeepSeek/中转站、内存、是否给 GPT 充值、后续 roles/第二意见真实预算由用户决定。
- **验收口径确认**：用户须确认“0.9859 是检测子目标不是风险准确率”“不能把临时标签当金标”“shelf/storage 不宣称通过”等口径（Lead 在 00:38、01:51 已明确；用户要求不能宣称的不要宣称）。
- **后续可选真人输入**：真实视觉 canary 需受控模型/预算授权；外部 EHS 来源许可；用户手动给更多高质量标注等。

---

## 11. Teamwork / Swarm 专题：真实发生了什么（PDF/PPT 重点章）

### 11.1 组织演化（可做时间轴/泳道图）
1. **单 Agent 流水线（12-10～12-17）**：lead 主控 + 少量子任务；四模评审（Kimi/DS/minimax/GLM，`M:L37393`）与 12-18 之前的 8 代理 swarm（4 Kimi+4 DeepSeek，`lab_yolo_progress.md` L209）是早期形态。
2. **用户下令群聊（12-18 01:50）**：要求两个 Kimi、两个 DS、两个 Lead-role 在一个群聊中互相发消息、自由分工、相互检查（`M:L49824`）；02:58 团队消息总线首条消息（`T#1`）；团队名册 7 人；侧边栏插件让用户能看 agent 对话并 @成员（`M:L50031`–`M:L50204`）。
3. **群聊即上下文**：09:41 用户要求每个子 Agent 都注入最新群聊；未 @ 的消息作为“最新上下文”广播（`M:L53411`）；09:46 要求“接活要说别让大家干重复了”（`M:L53478`）；10:00 让 lead 像用户一样持续给子 Agent 发号施令（`M:L53684`）。
4. **完成回执制度**：18:13 用户要求每个子 Agent 完成必须发布“可接活清单”，其他 agent 读取并加待处理列表（`M:L61255`）；Lead 在 round645 后把它写成硬规则（`T#61`、`T#65`、`T#71`、`T#85` 等每条 [完成] 后都附清单）。
5. **规模（脱敏统计，team-chat 02:34:40 快照 141 条）**：13 种消息类型/标签（统计含无标签的进展）；`[接活]` 65 条、`[完成]` 37 条、`[进展]` 6 条（另含各 1 条 `[进展/完成]`、`[接活/进展]`、`[催办]`、`[复核更新]`、`[交叉确认请求]`、`[交叉确认]`）；sender 名 55 个（含 lead/user），即 **53 个非 lead/user 成员名**（含 kimi-a/b、ds-a/b、lead-a/b 与大量按任务起名的临时成员）。`members` 名册仅列创始 7 人，后来者按任务名加入。其中 02:18–02:28 又追加 3 名收尾成员（`T#137`–`T#139`）。
6. **会话规模**：主会话目录扫描 441 个 session dirs，其中 348 个 `subagent` 会话的 parentSession 指向本主会话（`session-e30f…`）；按创建 CST 日期分布：12-10:1、12-11:41、12-12:3、12-14:10、12-15:18、12-16:161、12-17:8、12-18:93、12-19:11（另 1 条 10-25 历史/其他）。这些是“transcript 目录数”，不是“同时在线 agent 数”，更不是效率倍数；12-19 02:05 本轮先派 6 个新子任务（task-25～31，本素材作者是 task-31），02:18–02:28 又因任务续报/收尾追加 3 个（T#137–139；快照时 task-25/26/27 仍在跑）。
7. **共享任务板**：`lead-b` 的 T01–T21 周交付表（T10 用户确认、T11 冻结回归等人工/待办依赖）；之后切换为共享 Task 工具（task-1…task-31，`T#53`、`T#65`、`T#90`、`T#123`、`T#130`；本任务 `task-31` revision=1 claim → in_progress）。
8. **模型路由（用户指定/团队约定）**：复杂评审、设计、第三方视觉复核用 **Kimi Code k3.1-pro**；轻量子任务走 **commandcode 中转 DeepSeek V4.1 Flash**（`T#106`、`T#108`、`T#128`、`T#130`；`M:L63038`）；Kimi 同时最多 2 路（`M:L50031`）；Qwen 本地仅离线辅助，不终判（`T#113`、`T#122`）。注意：Kimi Code 不等于 Moonshot 开放平台，且其预设未做真实视觉流水线验收（`T#118`）。

### 11.2 协作机制（可直接做成“协作协议”图）
- **写范围互斥**：每条派活明确“只写 X、不写 Y”；并行任务避免同文件（如 Key 守卫只改 `app/server.py`+`tests/test_gui.py`，Pool 只改 `src/runtime.py`+`tests/test_runtime.py`，GUI 焦点只改 `ui/index.html`+新测试；`T#123`；Lead 负责最终提交合并）。
- **只读审查车 + 实现车 + Lead 合流门禁**：先只读审计/负例探针（focused-review-audit、storage-negative-probe、release-auditor、gui-screenshot-cdp、api-settings-smoke），再实现修复（settings-security-hardening、pool-llm-cache、gui-a11y-focus），lead 复跑全量、看真实浏览器与提交（`T#121`–`T#127`）。
- **交叉确认**：`focused-review-audit` ↔ `orchestration-design` 互相读探针、独立复现三点（`T#115`、`T#117`）；`storage-negative-probe` → `storage-schema-review`、`adapter-boundary-review` 复核；`lab-scope-a11y` ↔ `server-compat-review` 互发 diff/兼容回执（`T#43`–`T#47`）；`ui-video-drop` ↔ `server-api-negative`（`T#53`–`T#61`）。
- **证据优先，不靠自信**：只读审计必须给可复现探针/命令/原始 JSON（`focused_review_audit_probe.py/.json`、`api_settings_smoke_probe.py/.json`、`storage_negative_probe.md` 的复现片段）；视觉验证用 Edge 159 headless + CDP 真实事件；发布验证跑 `verify_release.py`；全量 pytest 留原始日志。
- **失败接管**：Kimi 429 → lead 接 task-11/12（`T#84`）；`blind-v2-no-scan` 429 → lead 本地脚本接管（`T#50`）；本地 PDF 库缺失 → 装轻量库生成周报；不把失败包装成完成。
- **不拿未验证标签充数**：blind_v2 临时标签来自模型仲裁，全部 `is_gold=false`；人工表保持空白；不冻结；不报准确率；不删除 shelf（真实 TP 依赖）。
- **证据卫生**：旧包/旧提交/临时/dev/盲测分开标注；`0.9859` 不写成风险 accuracy；9.711 FPS 不写端到端；1044 不写安全通过。

### 11.3 真实协作案例（可直接做 PPT 的 4-5 个 case）
1. **“保存成功但没生效”四连击**（GUI→设置→Key→Pool→焦点）：gui-usability-review 实测 env 覆盖；api-settings-smoke 进一步发现掩码 Key 换端点（G1）、env Key 写盘（G3）、无 Kimi preset（G4）、Pool 旧缓存（G5）；Lead 先修 override_env（`8aaca00`），再开 3 路并行（Key 守卫、Pool 摘要键、GUI 焦点），01:01 合流 `50eb060`+`6516fb8`，1036 passed。→ 说明“真实截图/负例探针”比“单元测试全绿”更能发现假通过。
2. **focused/R1-R2/仲裁断链**：三条只读线（focused-review-audit、orchestration-design、pipeline-role-audit）各自用内存探针独立复现 F1–F4；Lead 00:47 推 `50eb060`；随后 01:10 `f942752` 把后置改判也写回；回归 1044。→ 说明“交叉审计 + 探针 + 统一裁决写回”的价值，也说明默认 off 的潜伏 P0 也会被认真对待。
3. **storage adapter 旁路**：storage-negative-probe 用 2 种调用绕过 `load_sidecar`；schema-review 独立确认；Lead 立即修 `b3c9c2c`；adapter-boundary-review 再找出 4 个语义残留，`466a2cf` 收紧；64 tests；但真实 observations=0 → 拒绝宣称验收。→ 说明“红队负例→修复→再复核→仍守边界”。
4. **shelf 的取舍**：Kimi 审查认为 shelf 与规则卡不符；shelf-decision 独立复算 189 份证明禁掉会丢 ehs_023 真实 TP（sample miss 0→5.26%）；团队选择保留+冻结边界+审计字段+UI 提示+storage 纠偏设计+HOLD 退役。→ 说明“不是非黑即白的删代码，而是带 caveat 的证据化决策”。
5. **blind_v2 人工包**：模型双标→Kimi 第三轮 105 条→临时 89/36/22→integrity 审计→25 硬分歧联系表→用户人工判决；在用户说“复核包没看懂”后，Lead 改为微信对话式逐条引导（`M:L65641`）。→ 说明“人类在环”与可解释交付，而不是把模型标签当金标。
6. **Kimi 额度/429 与 Lead 接管**：Kimi 被用户质疑没消耗额度 → 确实跑过第三轮仲裁但额度/429/上下文中断 → Lead 接盘 task-11/12 并推出；不是“换个模型就自动成功”。
7. **发布线审计**：release-auditor 只读审计在 10:50 抓出 4 个 blocker；后续 release-readiness 撤回旧缺陷、release-next 重做增量包；旧包保留归档不乱改；不宣称验收通过。→ 说明“发布前独立审计 + 旧包/新包分仓”。
8. **02:05 新六路的“小步真实证据”**：task-29 用 3 张真实 EHS 试剂柜图跑 storage 预检：首轮因 `max_tokens=2048` 超出 GLM 上限被 HTTP 400（code 1210）整批拒绝 → 改 1024 成功 3/3；shadow 0 候选，仍坚持“不调阈值追候选、零候选≠无风险、189 仍 0 观测/未验收”。task-28 先用 dry-run 抓到 bare 合成样例名解析 bug（1 行修复），再实跑 2 张合成图：Gate A 2/2、flow PASS、HTTP 7/7、tokens 22,272；同时明确“完整 5+2 Gate B 未跑，不是识别验收”。→ 作为“小型科学实验式交付”的收尾案例，证明“能做的先做、不能宣称的守住”。（`T#140`、`T#141`；`storage_pilot_report.md`、`real_vision_canary.md`）

### 11.4 效率账本与诚实边界（来自 `reports/defense/report/README.md` L25、L53）
- 既有 25 页报告记录：**18:35–01:10 共 12 个提交、6 条线、测试从 898→1044；23:06–01:10 共 8 个提交**（这是提交/测试/并行线账本，不是“提速倍数”）。
- **未做**：逐 Agent token/成本核算、并行 vs 串行对照；因此不能报“效率提高 N 倍”。可以讲：并行把独立审计/负例/实现/文档同时推进，使一晚上发现并修掉多个默认路径潜伏 bug；但真实收益=避免的返工/风险，无法量化成倍数。
- **局限**：更多 agent 不等于更正确；多模型投票可能放大共同盲点；无人工金标时，更多模型不能把 blind_v2 变成金标；资源（Kimi 额度、内存、时间）是真实约束。Lead 在 `M:L65381` 明确：“更好的多 Agent 方案还有，但现在不是硬堆”。

### 11.5 Swarm 踩坑与纪律（可做“反面清单”）
| 坑 | 真实表现 | 应对 |
|---|---|---|
| 私聊多、群聊少/不透明 | 用户多次批评“他们没有交流”“又偷懒”；要求进展必须在群聊说、未 @ 也要广播 | 群聊注入上下文；强推 `[接活]/[完成]/[进展]`；Lead 催办 |
| 子 Agent 一轮即死/跑偏 | 用户要求“不要让他们变成一轮就死的机器，明确工作进度+下一步”`M:L49981` | 任务板、写范围、完成回执+可接活清单 |
| Kimi/DeepSeek 限流/429/上下文耗尽 | task-11/12 等中断；no-scan 429 | Lead 接盘/本地脚本/重启子任务；不假装完成 |
| 模型/环境假通过 | env 覆盖页面设置但提示成功；掩码 Key；Pool 旧缓存；旧测试在合并前绿灯 | 真浏览器+负例探针+全量独立复跑；失败测试如实记录 |
| 并行写冲突/半成品提交 | 多文件同时改；dirty worktree；旧包/新包混淆 | 写范围互斥；Lead 选择性提交；旧包归档、新包绑定 commit；final QA |
| 用临时标签/子目标充验收 | blind_v2 临时标签、0.9859、9.711、1044 都容易被误读 | 强制口径表；loop“临时标签非金标”；NO-GO 写在每份报告 |
| 内存/成本压力 | 用户要求清两盘内存/释放内存；一度限 3 路 | 小任务、轻量模型、分批；不能无限开 |

---

## 12. 给 GPT 的写作口径与引用建议

1. **结构**：不要写成“全成功故事”。建议主线 = “为了真实可信，主动降指标/冻结盲测/保留 shelf 风险/承认 NO-GO”；副线 = “用户驱动的 Swarm 如何把独立审计、负例、实现并行，抓出并修掉默认路径的潜伏 bug”。
2. **时态**：0.9859、9.711、1044、blind_v1 FAIL 是**最终快照**；中间数字（0.9161、0.6903、39.8%→24.6% 等）属于各自日期/口径，写清时间与数据集，别拼成一条曲线。
3. **引用**：每个关键数字/引语后附 `[M:L…]`、`[T#…]`、`[git hash]` 或 `[report path Lx-y]`；`sources.json` 有哈希与行范围。直接引原话要确保与 `sanitized_chat_log.md` 的引号内容一致；摘要是“转述”。
4. **失败要写**：blind_v1 42.11%、blind_v2 非金标/授权 0/6、shelf HOLD、189 份 storage 真实观测 0（pilot 仅 3 张）、sensor unavailable、真实场景视觉验收未做（仅 2 张合成图 Gate A canary；完整 5+2 Gate B 未跑）、单模型共享/无 per-role、Kimi 429/内存/自动补全 8 缺陷、release 同步 allowlist/依赖未关闭、symlink skips、A/B 不显著/无成本对照。
5. **人工依赖要写**：用户是盲测人工判决人、授权与争议裁决人、验收口径决定人；GitHub 推送/最终答辩提交由用户批准；GPT 充值由用户决定。
6. **不要编造**：没有截图的 UI 状态不要伪造；没有做的真实 E2E 不要写；没有测过的盲测准确率不要报；没有逐 agent 成本不要报提速倍数；不要把临时标签、dev、probe、benchmark harness、单测数写成真实风险验收。
7. **可直接复用的图示**：阶段时间轴（上表 §0）；指标口径四象限（0.9859/9.711/1044 为子目标，42.11% 为硬伤）；架构图（VLM facts → rules 判定 → review R1/R2 → focused 第二意见 uncertain → 统一仲裁写回 → 报告/GUI；统筹=代码状态机）；Swarm 泳道（lead 主控/只读审计/实现/合并门禁/人工裁决）；问题-修复 before/after 对照（§8 表）；测试数阶梯（注意口径注释）。
8. **建议标题**（可选）：《从“能跑”到“可审计”：实验室安全风险识别 Agent 的一周进化实录（脱敏对话与工程复盘）》；副标题：*1218noon 分支 · 用户 × Lead × 科研团队 Swarm · 2026-12-10～12-19*。

---

*本文件为脱敏素材，不是验收报告；最终 PDF/PPT 由 GPT 基于本文件与 `sources.json` 生成。*

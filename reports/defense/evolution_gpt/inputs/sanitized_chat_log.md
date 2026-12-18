# 脱敏对话素材：用户 × Lead × 科研团队

> **用途**：这是给 GPT 写「详细聊天记录 + 软件进化过程」PDF/PPT 的**原始素材**，不是最终报告，也不是逐字全量转录。最终叙事、排版与成品由 GPT 完成。
>
> **项目**：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；分支 `1218noon`；素材快照 HEAD `0a92a3275472af4a3e8d2fcfcc2d6c55d30c1080`（2026-12-19 01:50 CST）。
>
> **素材快照时间**：2026-12-19 02:35:24 CST（Asia/Shanghai）主会话解压后 65,927 行；`team-chat.json` 快照 02:34:40 CST，共 141 条消息。DSH 主会话是活文件，仍在追加；本文件引用的行号在 02:16→02:35 两次快照间已逐项核对稳定（追加只发生在文件尾部），`T#1`–`T#136` 在 136→141 条间稳定；`T#137`–`T#141` 为 02:18–02:34 的新增回执。会话哈希、团队聊天哈希、报告哈希与引用行范围见 `sources.json`。
>
> **脱敏**：已去除 API Key、cookie、token、手机号、邮箱、RPC/会话内部标识及无关个人事务；不收录系统提示、工具参数/返回原文、与项目无关的闲聊。用户原话中涉及凭据的消息只保留“更换了 Kimi Code API Key（值不录）”。
>
> **证据边界**：本素材内的数字均来自原始会话、团队聊天、git 或已有报告；`0.9859` 仅为 ChemEq25 25 类器材检测子目标，`9.711 FPS` 仅为单一 streaming benchmark harness，`blind_v1` 为冻结单次 FAIL（漏报 42.11%），**整体安全验收始终是 NO-GO**。blind_v2 人工标签尚未冻结，临时标签**不是金标**。

## 0. 读法、角色与口径

- **U = 人类用户**：项目负责人、最终裁决者；在微信主会话中下达目标/验收/方向指令，并亲自做部分图片标注与 blind_v2 人工判决。
- **L = Lead（主 Agent）**：对用户负责的统筹与实现者；在团队聊天室中派活、写范围、验收、推送。其最终答复在主会话 `assistant/message` 的 text 块，或其本人在团队聊天室的 `[接活]/[完成]` 消息。
- **Team = 子 Agent 团队**：最初 7 名成员（lead、kimi-a、kimi-b、ds-a、ds-b、lead-a、lead-b），之后扩展为多名临时科研成员（如 focused-review-audit、storage-schema-review、defense-report-pdf 等），完成即回执并发布“可接活清单”。
- **出处记法**：
  - `M:L<行号>`：主会话 `session-e30f7eec-e30f7eec-a1d3-4de5-82d0-8e4f1b025925/session.v4.jsonl` 解压后行号（最终快照 65,927 行；全路径见 `sources.json`，本文件只写 session 前缀）；
  - `T#<序号>`：`team-chat.json` 的 `messages` 数组从 1 开始计数；同时给出 CST 时间与成员；
  - `git <短哈希>`、`<相对路径> Lx-y`：项目提交或报告行范围。
- **时间**：全部为 **CST（UTC+8）**；跨日以 CST 为准（原会话时间为 UTC，已换算）。
- **“原话”**：引号内是逐字摘录；长消息用“…”表示省略；与其无关的脏话/口语只保留有协作语义的部分。未加引号的是脱敏摘要，GPT 不应把摘要当逐字引语。

## 1. 前史：目标、架构与验收线是怎么被用户定出来的（12-10 → 12-16）

| 时间（CST） | 角色 | 对话要点 / 原话（有省略） | 出处 |
|---|---|---|---|
| 12-10 22:17 | U | 识别目标：“尽量做到能识别出几乎所有仪器以及少量的实验试剂”。 | M:L8376 |
| 12-11 02:27 | U | 验收线雏形：“为了达到95%以上的识别准确率和5%以下的漏报率可以加大轮数”。 | M:L10167 |
| 12-11 09:47–09:51 | U | 提出多模型协作三步：“图像识别、风险分析还有复核……或许还可以再多一个用来协同调度”；并追问风险判断“如果模型判断的风险那一笔不是正确的，那他也算是出错了，这个怎么办”。 | M:L16670、M:L16684、M:L16692 |
| 12-11 10:39 | U | 风险分析模型“用户可以自己配置，使用apikey的配制方式，要能改，交给gui的修复子agent”。 | M:L17044 |
| 12-11 10:41 | U | “把改完后的项目打包，包括yolo等一起上传github，新建分支（1211noon）”。 | M:L17071 |
| 12-11 10:45–10:46 | U | “两者冲突时改调度agent仲裁”“还有审核agent仲裁”——调度/仲裁/复核的角色分工由用户提出。 | M:L17110、M:L17126 |
| 12-11 15:51 | U | “最后要尽量实现对监控流至少一秒一帧持续分析”。 | M:L20654 |
| 12-11 21:41 | U | “不管如何你最后要做的是准确率90以上，漏报10以下”。 | M:L25203 |
| 12-15 07:48 / 09:51 | U | 提出“先用一个模型给物品分大类，每个大类擅长的模型再去仔细识别”；“既然路由专家了，要不要给每个大类特化一个专家？” | M:L32360、M:L33490 |
| 12-16 00:19 | U | 要求多模型评审团：“每次做完一轮把结果发给kimi k3.1pro ds minimax m4 GLM 5.4，让他们分别评估一次，总结结果给你一次，然后你学习一下尝试改进”。 | M:L37393 |
| 12-16 17:49 | U | 对数据来源提出质疑：“多找一些那种比较实验室一点的图片……第一，它根本就不是实验室的；第二，它有些甚至是什么杂志封面之类的东西”。 | M:L45549 |
| 12-16 18:11 | U | 进一步质疑：“你的这个训练集不干净，那会不会导致我们前面其实没有效果，其实并不好”。 | M:L45699 |
| 12-17 00:30 | U | 领域裁决：“把未佩戴护目镜改成警告，就因为有的实验它确实不大需要护目镜，目前看除了最后一张没护目镜都没大问题”。 | M:L46486 |
| 12-17 01:24 | U | 追问图片来源：“你这些图片哪里来的，是不是正规训练集？” | M:L46851 |

**这一段对应的工程事实（供 GPT 叙述时核对，不直接当对话）**

- 12-11 12:58 `37fe5c4` 发布 1211noon（YOLO26m、风险规则、持续学习、GUI 设置与安全加固）；随后 `4b75b03` 接入 streaming/tracking/sensor/event store 与严格数据管线。
- 旧划分独立 test mAP@50 **0.9161** 因 train/val/test 近重复被发现而**作废**；改为 strict-v2 干净划分后，运行时 mAP@50 为 **0.6903**（P 0.8236 / R 0.8109）——这是一次主动“降指标换可信”的事件（`reports/lab_yolo_progress.md` L45-63）。
- 12-14～12-16 大量检测器尝试被否决或只停留 val：RF-DETR/WBF、aug236、960/1280 微调、v5 pseudo-label、v6/v7/v8 复核标签、800 小目标专家、权重汤、TTA 等（同报告 L64-80；git `9292716`、`309c1ef`、`6b26037`、`2fdc829`、`4a0e887`、`0ec1f41`、`5b85b4b`、`a340935` 等）。
- 12-16 多模型评审后暂停自动模型实验、回退 800 专家、冻结检测配置；安全评测进入“标签校验、待确认清单、数据泄漏/重复排除”阶段（git `7481bc5`、`e929e0a`、`c5fb4b0`、`b4d78e2` 等）。

## 2. 12-17：护目镜改警告、140 张干净开发集与“方向对不对”

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-17 00:06 | U | “做得怎么样了，距离目标大概还要多久”。 | M:L46331 |
| 12-17 00:30 | U | 护目镜-only 改 warning（见上）。Lead 随后同时改规则、focused 复核、评估器，并让四模复核 warning 改动。 | M:L46486；M:L48326、L48470、L48488 |
| 12-17 01:24 | U | 追问训练集来源；Lead 记录“事故候选 adjudication”等数据审核动作。 | M:L46851；git `f8b5c22`、`c8b34e4` |
| 12-17 16:51 | U | “嗯，你继续吧，继续做这个加强。对了，现在的理论准确率大概是多少”。 | M:L48295 |
| 12-17 17:56 | U | “所以目前是在向更好的方向走，对不对”。Lead 答复（L）：“对，在往更好的方向走：正常误报 39.8% → 24.6%；Macro F1 0.526 → 0.565；条件漏报 9.1%；全量回归 690 passed。但还没达标：精确率仍偏低，样本也只有 140 张；检测指标仍是 0.7790。” | M:L48649、M:L48670 |
| 12-17 22:45 | U | “这半天如何？” | M:L48683 |

**Lead 在 12-17 22:46 的进展答复（M:L48686，摘要）**

- 数据：Commons 341 张 → 清洗后 145 张通用实验室候选；风险候选 70 张、事故候选 7 张；用户确认 48 张通用正常、70 张风险正常、4 张事故风险；Seedream 合成 22 张风险正例全部经用户确认可用。
- 模型/规则：140 张干净开发集正常误报 **39.8%→24.6%**；Macro F1 **0.526→0.565**；条件漏报 **9.1%**；“仅缺护目镜”改 warning；全量 **690 passed**。
- 尚未达标：精确率仍低，试剂管理只有 7.1%；检测仍是 test 0.7790；样本量小，需要更多正例与独立测试集。
- 备注：22 张合成风险正例来自 12-17 的 Seedream 生成 + 用户逐张确认（git `a725bfd`、`38d414f`、`506daeb`）；“护目镜-only warning 不记风险”是用户直接给出的领域规则（`14f39cb`、`041804b`、`c69a094`）。

## 3. 12-18 00:00–03:00：风险开发集、用户发起 Swarm、团队聊天室上线

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 01:03 | U | “现在如何？” | M:L49463 |
| 12-18 01:06 | L | 风险开发集：条件漏报 9.1%、正常误报 19.5%、Macro F1 0.580；试剂探针 TP 1/FP 0；PPE 探针 4 个正例全中但 5 个误报、精确率 44%；全量 692 passed；检测仍是 test 0.7790。“漏报已压到 10% 以内，但 PPE 精确率还不稳定，仍是当前主要短板。” | M:L49479 |
| 12-18 01:43 | U | “你可以发出大量子代理来一起做事，DS和KIMI都可以，就像xqc那样swarm it！” | M:L49736 |
| 12-18 01:48 | U | “我来解决token你暴力烧就行”“十张明确正例可用”。 | M:L49804、M:L49807 |
| 12-18 01:50 | U | 提出团队形态：“你开一个‘群聊’，包括两个kimi，两个DS，两个你，他们之间可以互相传递消息，自由分工，相互检查，共同进步，play as a team with communication”。 | M:L49824 |
| 12-18 01:56–01:57 | U | 追问“他们之间可以互相发消息吗，这个失败是什么原因？”；要求“要可以@其中的成员，互相帮忙，像一个真正的科研团队”。 | M:L49890、M:L49927 |
| 12-18 02:02 | U | “不要让他们变成一轮就死的机器，明确告诉他们目前工作进度以及下一步要做什么，分配任务，开始做，后续涉及GUI的动作也可以提上日程……群聊要扩充多少人都可以！” | M:L49981 |
| 12-18 02:05 | U | “kimi最多两路并行，你顺便做一个能显示各个子智能体间对话的聊天界面给我监控”；“你也在里面，我也能直接@成员发指令，当然跟你说话还是走DSH”。 | M:L50031、M:L50033 |
| 12-18 02:18 | U | 催进度：“做好了吗侧边栏，能对话吗，agents的聊天信息我能看到吗，让他们自己找事情做，别闲下来，别给我偷懒”。 | M:L50144 |
| 12-18 02:21 | U | 定下透明共享规则：“有任何进展都要在群聊内说出来，不要藏在自己的思考里，做到信息完全透明共享”。 | M:L50167 |
| 12-18 02:26 | U | “做完截图给我看，我要看到侧边栏，当然我也要可以手动添加agents……还有他们真的有交流吗”。 | M:L50204 |
| 12-18 02:58 | Lead/Team | 团队聊天室插件第一条测试消息：“插件测试：团队消息总线已连通”。创始成员名册：lead、kimi-a、kimi-b、ds-a、ds-b、lead-a、lead-b。 | T#1；team-chat.json `members` |

**这一时段的工作事实（供 GPT 写“Swarm 是怎么开始的”）**

- 团队聊天室消息总线先通（02:58），随后 leader 把“下一步做什么、写到哪些文件、不要重复谁的活”写进派活消息；每个成员先发 `[接活]`，完成后发 `[完成]` + “可接活清单”，并强制互相回执（例如 T#43、T#45、T#61、T#73）。
- 这一批真实回执包括：DS-B 训练门禁修复（validator 增加 `--mode train`，要求 `human_confirmed`/`is_ground_truth`/`human_verified`，`train_detector.py` 在加载模型前 fail；T#4）；DS-A 的 flammable/food 结构化硬门控（T#5，#6 校准后 6/6 正例保留、旧 3/3 FP 与新 3/3 负例挡住，241 tests）；DS-A 的 ChemEq25 接入审计（T#7，25 类名称一致但 taxonomy 仅 3/25 走通）；DS-B 的 combined expert 审计（T#8，发现 25/25 类别重叠、不同 label 重叠 9 对、坏权重重复重载等）。
- 团队聊天里 `lead-b` 维护任务板：`reports/team_chat/task_board.md`（T01–T21）与 `acceptance_status.md`；明确 P0 人工依赖是 T10 授权/裁决、T11 冻结构建回归、T19 blind_v2 双标/冻结（T#10、T#13、T#15、T#23）。

## 4. 12-18 09:30–13:00：用户追问“准确率是真的吗”、13:30 交付线、blind_v1 FAIL 与队友融合

### 4.1 用户质疑 0.9859，Lead 把口径拆开

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 09:34–09:46 | U | “做得怎么样”“可以使用”“别让他们偷懒，go work！”；随后要求：聊天室新内容要重新注入每个子智能体会话，“如果我没有@任何人的话，这个必须作为一条最新的插插给每一个子智能体”；让他们自己找聊天室内的活，“接活要说别让大家干重复了”。 | M:L53308、L53358、L53375、L53411、L53478 |
| 12-18 09:46 | U | 对指标的关键质疑：“诶，还有一个问题，这个准确率是认真的吗？这个准确率真的对吗”。 | M:L53490 |
| 12-18 09:47–09:55 | L | 分步自审并回复：0.9859 只是 ChemEq25 的 25 类实验器材检测 mAP@50；发现 445 张 test 中 49 张与 train/val dHash≤5 → 剔除后 396 张仍为 0.9863；不是风险识别准确率，taxonomy 目前只有 3/25 类能进入风险规则；端到端漏报<10% 仅在 19 张 dev 上成立；流式 PPE 事件链已修好（116 帧、9.711 FPS、1 个 PPE 事件、validation PASS）；全量 766 passed / 2 xfailed；聊天室广播已接通。 | M:L53493、L53529、L53590、L53625 |
| 12-18 10:00 | U | “只剩一周了……你可以像我一样给所有子智能体一直发号施令……有什么事了，先去把工分出去”。 | M:L53684 |
| 12-18 10:25 | U | “你加油，活粉出去了吗可以继续开科研专家”。 | M:L54002 |

**同期团队证据**：`blind_v1` 由 lead 独占认领与冻结（T09；T#15、T#23），最终 **19 张、TP11/FP5/FN8、漏报 42.11%、Macro P/R/F1 0.900/0.650/0.7333、FAIL**（`reports/release/ACCEPTANCE_SUMMARY.md` L80-105）；`blind_v2` 候选初筛 177 张唯一图、147 张进入双标 review（T#33；初筛 yes 125/partial 21/no 1，授权 pending、freeze_eligible=false）。

### 4.2 用户要“能用的版本、推 GitHub、总结七天”

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 10:35 | U | “还有我手动输入@要像微信qq那样有一个@列表”；“今天下午一点半之前我要一个能用的版本，打包推到github”。 | M:L54135、M:L54143 |
| 12-18 10:37–10:38 | U | “我要一个最新最牛逼的版本，你慢慢搞”；“推完后你继续优化，顺便给我一个这七天做的事的总结”。 | M:L54163、M:L54181 |
| 12-18 10:43 | U | “swarm it very hard but dont drive my pc to crash”。 | M:L54237 |
| 12-18 10:48–10:51 | Team | `release-auditor` 报出两个 blocker：`verify_release.py` 实跑 FAIL（6 文件哈希不符，zip 25 项且无插件）；GitHub 同步脚本会纳入 `.venv`/`data`/`reports` 共 61,569 文件/2.51GB（含被忽略的凭据承载文件名）。另有回滚无 known-good、依赖 `httpx` 缺失等。 | T#30、T#32、T#31 |

> 说明：Lead 当时按用户 13:30 线先推了可用版；release 审计与后续增量包（`reports/release_next/`）把它修正为“旧包归档、当前候选增量绑定冻结 commit”。见 `evolution_timeline.md` 的问题表与 `reports/release/RELEASE_AUDIT.md`、`reports/release_next/VERIFICATION.md`。

### 4.3 引入 Kimi Code、拉取队友分支、融合与周报 PDF

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 11:17–11:23 | U | “真的有在用kimi吗我看我的额度没有消耗啊”“hello？kimi真的有在用吗，我的kimicode额度没变啊”。 | M:L54551、M:L54560 |
| 12-18 11:50 | U | “拉一下我队友的GitHub的最新版，分析检查和我的合并”。 | M:L54568 |
| 12-18 11:54–11:57 | U | 提示继续项目、执行失败请求；随后更换 Kimi Code 的 API Key（**值已脱敏，不录**）；追问“他这一段时间做的和我这一周做的区别在哪？我做的比他好吗”。 | M:L54589、M:L54602、M:L54753 |
| 12-18 11:59 | U | “我队友的这个提交，好像是今天才提交的，你再仔细看看”。 | M:L54910 |
| 12-18 12:02–12:04 | U | “那我们能不能把它融合起来？然后……让他们 go work，不要给我偷懒”“虽然Kimi很贵，但是我允许你大量使用……”“fucking swarm it”。 | M:L55096、M:L55167、M:L55186 |
| 12-18 12:06 | U | “测试一下二者的性能，然后把它的那个核心先作为一个备选”。 | M:L55315 |
| 12-18 12:10 | U | “合并之后，给我……swarm it！……在一点半之前，给我做出一个最牛逼的版本。目前的要比目前所有都要厉害，准确率要高，误报率要低。” | M:L55392 |
| 12-18 12:19–12:20 | U | “怎么说？”“加油啊，还有一周就要交了，加油干”“子代理别闲着”。 | M:L55447、L55457、L55470 |
| 12-18 12:26 | U | “所以怎么说？是他的那个更好，还是我这个更好”。 | M:L55614 |
| 12-18 12:28–12:29 | U | “打包完这一版之后继续执行目标……GUI优化以及各项使用体验上的优化，也该提上进程了”；“顺便做一份PDF文档，总结一下这一整周的调试流程以及这周的进步”；“不要发到这个分支，发到那个今日天的日期1218 noon”。 | M:L55727、L55770、M:L55794 |
| 12-18 12:34 | L/Team | 周报 PDF（7 页）与提交 `9dc0920` 落盘；Lead 答复“周报 PDF 已发你”。 | `reports/release/`；git `9dc0920`；`reports/defense/README.md` L21 |

**这一段的真实工程结果（供 GPT 核对）**

- 队友 `origin/1211noon@30c1e9e` 是 v0.13 候选（规则证据门控 + 提示词事实协议 + 风险预测/校准/自进化 v2）。团队评估后**没有整文件替换**：`4306328` 合并可安全并入的模块，但保留本分支已验证的 `risk_rules.py`/`agents.py`/`strategy_current.json`；`FUSION_STATUS.md` L4 记录“直接替换曾造成 123 个测试失败”。DS-A 回放 blind_v1 facts 发现 v0.13 会 **17/19 假 spill**（T#35）。
- 融合分析 A/B（`reports/fusion/AB_MEASUREMENTS.md`）：共同 dev 集上 A（当前稳定核心）19/19 有效、0 漏报、Macro F1 0.900；B（v0.13 core）18/19 有效、15 漏报（有效样本 83.3%）、Macro F1 0.173；normal30 A 误报 3/30=10.0%，B 1/27=3.7%（3 例失败，分母不可比）。两者 `image_format` 不同（base64 vs data_uri），单次、非盲、已迭代 dev，**仅方向性工程证据，不显著、不外推**。决定保留 A 为默认、B 作为备份 `candidate-v0.13`。
- 可选预测 `RISK_FORECAST_ENABLED` 默认关闭（`d74605d`、`a08097a`）；评审 `final_review.md` 抓到 mock 模式会把 `simulated` 候选写成 `rule_confirmed` 并抬成 high 的 B3 blocker，随后修复为模拟 LLM 跳过、异常落 `config.risk_forecast_error`，默认路径不变；**该开关从未做真实视觉/端到端验收**。
- 对 v0.13 的补充审计：`focused_review_audit` 发现“v0.13 不能整文件吸收”；跨审 `cross_review_ds.md` 让 DS-A/DS-B 就 `risk_068` 斜杠标签冲突（present 与 missing/detached 并存）达成“先归一化冲突、重放 140 facts 无新增 normal FP 再谈窄豁免”的结论（T#34、T#35、T#36、T#37、T#39）。

## 5. 12-18 13:00–18:30：Kimi Code 视觉仲裁、LabScope GUI 合并、边界与可访问性修复

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 13:19–13:24 | U | “等会两点切换为Kimi K3.1 Pro主导走Kimi code”“然后你记得继续持续跑优化”“你加油”。 | M:L56499、L56515、L56737 |
| 12-18 13:47 | U | “看看现状，如何了？”“那个统筹调度Agent，你有什么想法吗”。 | M:L58017、M:L58070 |
| 12-18 14:15 | U | “怎么样子智能体没偷懒吧”。 | M:L58867 |
| 12-18 14:42–14:48 | U | 解释 swarm：“swarm means call many subagents do the same things together but break it down to multiple tiny tasks and keep working”；“给我做，不许偷懒”；“记得清一下我的内存，cd两盘都要满了”；追问“子智能体之间有没有交流？”；要求“给我暴力烧kimi的额度好吧……ds反而有点贵现在看”。 | M:L58876、L58917、L58970、L59092、L59169 |
| 12-18 15:05 | U | 对派活话术提要求：先说要什么/能干什么/需要它做什么，细化分支后置（有口语与情绪词，非技术事实）。 | M:L59849 |
| 12-18 15:06 | U | “能并行就不要串行”。 | M:L59866 |
| 12-18 15:30 | U | “把项目里我队友的分支GUI下下来合并，他做了新版GUI”。 | M:L59913 |
| 12-18 15:35 | U | “KIMI的模型为什么我没法主动调用”。 | M:L60261 |
| 12-18 15:51 | U | “接下来你接盘”“hello？别死了”。 | M:L60561、M:L60564、M:L60567 |
| 12-18 17:10 | U | “swarm it！！！！ communicate！！！！！fuck it”。 | M:L60737 |

**本时段团队与工程事实**

- Kimi Code 第三轮视觉仲裁：105/105 条 blind_v2 争议逐批处理（git `48d358a` → `800d57f` → `f7d2536` → `0be90a7` → `6dc7062` → `ed8df96`），最终临时状态 **yes 89 / partial 36 / no 22**（42 条首=二标一致 + 105 条 Kimi 第三轮）。`swarm_blindv2_integrity.md` 复核 147 行 ID/SHA256/dHash/类型合法，`freeze_eligible=false`、`is_gold=false`、授权全部 `pending_permission`。**临时标签不是金标。**
- Kimi 额度/429/上下文中断时，Lead 明确“Kimi 429 未完成的 task-11/12 已由 lead 接盘并推送”（T#84）。这不是完美自动协作，而是有接管与回退。
- LabScope GUI：队友新版 GUI 合并 `65c90c2`；`4f4534f` 无效上传保留上一份报告；`4229046` 报告媒体/YOLO 纠错只读 `reports/uploads`、越界统一拒绝；事件复核刷新保留详情；`lab-scope-a11y` 与 `server-compat-review` 互发回执后 `81ad30f` 统一 stage 拖放、tabpanel 焦点、事件详情打开聚焦/关闭回焦；`e423f21` 用真实 DragEvent 验证 preview drop 与 replaceFile drop 各只调用一次 `setFile`，全量 864 passed、2 xfailed，真实浏览器 `detailFocused=true`、`openerFocusRestored=true`、390px 无横向溢出（T#42、T#47、T#52）。
- 15:34 人类在团队聊天室直接发：“go work 别投案”（T#38）。
- 16:xx–18:00 的后续：Kimi 第三轮仲裁后，Lead 生成 25 条 hard dispatch 空白人工表 `62a32b9`、联系表 `2ab038e`、临时 no 前 10 联系表/复核队列等（git `62a32b9`、`2ab038e`、`b28fb32`、`8b6892f`、`9a085c0`），全部明确“人审用，不是金标”。

## 6. 12-18 18:00–24:00：Shelf/Storage、GUI/设置/API 审计与模型角色治理

### 6.1 用户指令与团队协作纪律

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-18 18:09 | U | “子智能体又偷懒，给我go work”。 | M:L61162 |
| 12-18 18:13 | U | 定下回执制度：“子智能体每次做完后要发布一个可接活的清单，别的agent要读到，添加到待处理的接活列表”。 | M:L61255 |
| 12-18 21:35 | U | “继续kimi没做完的”。 | M:L61935 |
| 12-18 23:24–23:25 | U | “轻量子任务交给中转站的deepseek做，那个高速版”；“子智能体的聊天记录里没有‘发活’一类的东西啊好像”。 | M:L63038、M:L63057 |
| 12-18 23:33 | U | “释放了一次内存，多派遣几个子智能体继续干……顺便测试一下新的GUI好不好用，后续判定和符合以及统筹调度这三个agent该怎么处理，用谁？也要支持用户自己的API导入，那么又改怎么让用户导入的AI理解我们在做什么？我们该怎么指导他？如果项目内嵌小的调度统筹模型是否可行，判定和复核我们的方案是什么？我觉得这个单纯部署本地小模型不大现实”。 | M:L63195 |
| 12-18 23:41 | U | “我们内存还够，可以再开agent”。 | M:L63337 |
| 12-18 23:43 | U | “之后你就自己判断，决定开多少子agent，不用问我，要求效率最高，往里造”。 | M:L63362 |

### 6.2 团队在这一晚交出的关键证据（按时间）

| 时间（CST） | 团队事件 / 回执摘要 | 出处 |
|---|---|---|
| 18:16–18:19 | 四路互审：视频真实浏览器 smoke PASS；`server-api-negative` 回执上传路径兼容；发布口径只认当前 864 与归档旧包，NO-GO 不变；发现 frames 根 junction 越界（media/correction 双 200）。 | T#53–T#61 |
| 18:25–18:27 | `server-api-negative` 修 task-6：统一 `_resolve_report_frame_source`，根 junction → 404/400、列表为空、合法帧 200；四类恶意文件名 400；全量 874 passed / 2 skipped / 2 xfailed；skip 仅 Windows 文件 symlink 权限 WinError 1314（task-7 待有权限环境复验）。 | T#63、T#64；git `3d0f32c` |
| 18:31–18:41 | `authorization-contacts`：6/6 机构找到官网公开问路渠道，**0/6 有明确图片授权专用渠道、0/6 已获授权**；未代发。`shelf-decision`：禁止 shelf 会让 `ehs_023` 唯一真实 TP 丢失（TP19→18、漏报 0→5.26%），故保留、冻结边界；`release-next`：新候选包 `reports/release_next/` 绑定 `b0ac939`，26 发布文件/17 证据快照/28 SHA/11 语义检查 PASS，874 passed。 | T#69、T#70、T#71、T#73；git `b0ac939`、`14bcc6d` |
| 18:45–18:52 | `storage-proposal`：label/storage 分轴，专用 storage_precheck、同区直接混放、无可见隔离 + 堆积/袋装才可确认；OCR 空/自由文本/示例 inventory 不能单独 confirmed；必须 additive shadow → atomic cutover。`shelf-audit-shadow`：189 份内存影子 decision_changed=0，仅 ehs_023 audit_changed=1、needs_human_review false→true。`shelf-retirement-review`：**HOLD/NO-GO**，storage 尚无真实实现/验收，shelf 不退役。 | T#74、T#78、T#79、T#80；git `fb94bc5`、`32eb20e`、`af36f39` |
| 22:23 | Kimi 429 未完成的 task-11/12 由 lead 接盘：shelf 审计字段贯通 RiskFinding/agents/仲裁（23 单元 +1 集成），189 份 decision_changed=0、仅 ehs_023 audit_changed=1；全量 **898 passed**。storage sidecar 设计 + 正负例完成（仅设计）。 | T#84；git `4fa50e6`；`shelf_audit_implementation.md` |
| 23:02–23:08 | `shelf-audit-ui`：严格三条件才展示 shelf 人审提示（`fastpath==="shelf_visible_region"`、`label_check_complete===false`、`needs_human_review===true`），普通 finding 不显示；全量 900 passed，真实浏览器 shelfAuditShown=true。`storage-adapter-impl`：纯函数 sidecar adapter，43 sidecar tests、全量 943 passed；drift-free tri-state、ID、整份拒收。 | T#85、T#88、T#89；git `cbc78ac`、`2d8b833` |
| 23:12–23:16 | `storage-negative-probe` 复现旁路：带 `source="vlm"`、任意 `observation_id`、无 zone 的记录，单条与列表调用 `observation_to_fact` 都被接受，而 `load_sidecar` 同记录拒收。独立 `storage-schema-review` 复核 BLOCKER：单/列表均可绕过来源/ID/zone/图像校验。Lead 立即接 task-15 修复：统一校验、image_sha256/source_image/image_size 上下文、重复 ID 拒绝、显式 None 与 unknown zone 拒绝。 | T#90–T#95、T#93、T#94；git `b3c9c2c`（后续 `466a2cf`） |
| 23:23–23:32 | `storage-additive-shadow`：新增 `src/reagent_storage_rules.py`、`scripts/storage_additive_shadow.py`；189/189 扫描，真实 observations=0、candidates=0，报告明确 `not_evaluated_no_real_sidecar`，shelf 189/189 保留；定向 91 passed、全量 991 passed。`storage-provenance-design`：真实 sidecar 只能由受控 runner 从真实图片当次结构化响应机械生成，签名 manifest 绑定图像/raw/payload/sidecar 摘要与版本；禁止从 focused JSON/CSV/storage_issue/evidence/hit 生成确认事实。`adapter-boundary-review`：原 R1 旁路已关闭，但残留 4 个非阻断语义点（unknown area/N/A/看不清 可过、空白 source_image、120 vs 120.0 双计、未知字段透传），后续 `466a2cf` 全部收紧，sidecar 64 passed。 | T#96–T#105；`storage_additive_shadow.md`、`storage_negative_probe.md`、`storage_adapter_semantic_hardening.md` |
| 23:44–00:02 | `focused-review-audit` 用真实 `_analyze_frame` + `arbitrate_findings`/`apply_rules`/`review_image` 内存探针（0 网络、0 blind_v1）确认三项：F1 focused 非 PPE 命中可直接写 confirmed/0.85 且绕过仲裁；F2 `strategy.evidence_rules=[]` 使 R1/R2 实际关闭；F3 证据规则降级不回写 arbitration/rule_status/confidence/needs_human_review；F4 无独立来源和人工标记。`orchestration-design` 独立复现并在其报告标注；`pipeline-role-audit` 确认默认仅 Perception 调模型、判定/复核/统筹为确定性、73 份既有报告 model_calls 3–6/样本、148/148 findings 的 arbitration selected_source=rules、本地 qwen2.5vl:3b 9.46s/图/5.26GB 且 PPE/风险 null，只能离线辅助。 | T#106–T#122；`focused_review_audit.md`、`orchestration_model_design.md`、`pipeline_role_audit.md` |
| 23:47–00:02 | `gui-screenshot-cdp`：Edge 159 headless + CDP 实测 1440×1000 桌面 0 越界、390×844 手机无横向溢出、22 个交互节点 hit-test 全中、对话框/抽屉/Esc/方向键正常；F-01 面板焦点环缺失 + 手机第 4 次 Tab scrollY 0→161；F-02 “换一组”55×19.2、手机帮助 17×25 偏小；F-03 假阳性来源是负 margin。`api-settings-smoke`：23/23 不变量通过，但发现 G1 掩码/空 Key 换 base_url 会把旧 Key 绑到新端点或发出去、G3 env Key 被写入 config、G4 无 Kimi preset、G5 Pool 缓存旧 LLM 300s。`api-onboarding`：用户 API 为单一 OpenAI Chat Completions 视觉接口，仅 data_uri/base64，连接测试只发文本 Reply OK（通过≠视觉可用），Key 回显脱敏但明文落盘；Kimi Code 与 Moonshot 开放平台不同。 | T#119、T#121、T#118、T#113 |
| 23:53 | Lead 接盘设置真 blocker：`override_env` 显式开关（默认 false 保持 env 优先）、实际生效提示、Kimi Code preset；`tests/test_gui.py` 17 passed、全量 1005 passed；提交 `8aaca00`。 | T#114；`settings_override_fix.md` |
| 00:00–00:06 | `pipeline-role-audit` 提交最终审计：明确“判定=规则、复核=阈值+R1/R2、统筹=代码”，并列出后置改判（evidence_recheck/ppe_zoom/goggles veto）不回写 arbitration 的剩余问题；lead 在 round650 接盘。 | T#122、T#123、T#127 |

> 说明：23:33 用户要求“释放内存多派 agent”后，下一轮 00:43 只开了 3 路轻量（T#123），加上 lead 自己修 P0；23:34 早期一度限 3 路（T#106）。内存约束是真实的，不是无限开 agent。

## 7. 12-19 00:00–02:15：P0 裁决链修复、1044 回归、结题材料与 GPT 交接

### 7.1 用户要结题报告与“讲清楚 Teamwork/Swarm”

| 时间（CST） | 角色 | 对话要点 / 原话 | 出处 |
|---|---|---|---|
| 12-19 00:35 / 00:38 | U | “我们下周就要结题了。这个大概到周几能完事儿？……”要求：PDF 结题报告 + PPT 汇报 + 实际演示截图；简述开发遇到的问题以及如何解决；“其中可以稍微着重写一下极度急速拉高我们效率的这个teamwork还有swarm之类的东西”。 | M:L63726、M:L63737 |
| 12-19 00:38–00:39 | L | 回复进展：工程主体跑通但验收未达标；YOLO 独立 test mAP@50 98.59%；GUI 上传/拖放/视频/事件复核/390 手机/模型设置都实测；设置“保存成功但没生效”已修、支持自定义 OpenAI 兼容 API 与 Kimi Code 预设；shelf 审计字段/UI、storage sidecar 适配器加固完成；全量 1005 passed；189 份 dev 影子判定 0 变化；NO-GO：blind_v1 冻结 FAIL（19 漏 8，42.11%），blind_v2 缺人工标签/授权；团队审查又揪出 focused_review 直出 confirmed（默认关闭）、R1/R2 实际关闭、降级不回写仲裁。时间表：12/20 晚冻结 → 12/22 PDF+PPT 初版 → 12/23 下午前定稿，最晚 12/24。 | M:L63750 |
| 12-19 00:41 | U | “build_v2的人工判决图再给我一份，我来评判”。 | M:L63846 |
| 12-19 01:47 | U | “这就结题了吗，所有问题和后续环节的问题都解决了吗？后续没有更好的多agent方案了吗？” | M:L65318 |
| 12-19 01:51 | L | 关键定调（完整要点）：**“先说实话：不是‘所有问题都解决了’。能结的是‘真实、可复现的工程结题’，不是‘验收达标’。”** 已解决：真实浏览器/GUI 验收、env 覆盖设置的假生效、`********` 换端点 Key 风险、Pool 复用旧模型、focused 绕过规则直出 confirmed、R1/R2 实际关闭与降级断链、后置改判不回写、storage adapter 校验旁路、手机焦点/触控；全量 1044 passed / 2 skipped / 2 xfailed；证据贯通到 post_arbitration before/after。没解决/不能宣称：blind_v1 冻结 FAIL（19 漏 8=42.11%）；blind_v2 147 张缺人工标签与授权，临时模型标签不是金标、不能冻结/报准确率；shelf 仍 HOLD；storage 只有设计/adapter/shadow、真实观测 0；当前仍单模型无 per-role；非智谱真实视觉 E2E、连接测试真实视觉探针未做；默认关闭可选路径不是生产验收。更好的多 Agent 方案：独立第二意见只对 uncertain/冲突触发，必须异 provider、异模型族、独立凭据，只产 facts 或只下调；roles 注册表 + 预算/超时/熔断，在 dev 上做 shadow A/B；多模型辩论/投票不天然更好。（注：这是 01:51 当时状态；02:34 起另有 2 张合成图 Gate A 低量 canary，见 §7.3，仍不是真实识别验收。） | M:L65381 |
| 12-19 01:53 | U | “把buildv2发我，我开始人工”。 | M:L65407 |
| 12-19 01:56 | U | “好的，除了需要我做的，你把没解决的给做了，不能宣称的都给我滚去做，更好的下一步给我开始做123并行！swarm it agents team”。 | M:L65452 |
| 12-19 01:58 | U | **“结题报告之后我让你生成一份详细的我们的聊天记录和这个软件的进化过程，这个PDF和PPT交给GPT来做”**。 | M:L65478 |
| 12-19 01:59 | U | “之前最后的列表里是不是还有一些活没接？把这个你说的能做的也加入清单”。 | M:L65498 |
| 12-19 02:03 | U | “GPT目前不可用，你先把那个build发我我慢慢标记，这几轮对话的一堆代办和子智能体剩下的活派下去”。 | M:L65554 |
| 12-19 02:06 | L | “GPT 通路确认未充值，先不硬调 GPT；聊天记录/进化过程这组留给 GPT 恢复后做，我不会拿别的模型冒充 GPT。”同时：build_v2 人工复核包和两张联系图重发；GPT 版聊天记录/进化报告列为 `task-30`；已并行派下 6 路：角色注册表、独立第二意见引擎、触发率影子、真实视觉 Canary、storage 真实预检 pilot、GPT 版脱敏素材准备。 | M:L65555、M:L65608；T#130；T#131–T#136 |
| 12-19 02:11 | U | “复核包我没看懂，你直接跟我对话，告诉我应该怎么去判断”。 | M:L65640 |
| 12-19 02:11–02:12 | L | 改为对话式人工判决引导：只看微信两张图，按 `bv2_xxxx` 编号回“是/部分/否/无法判断”；列出判定标准与回复格式；first/second/Kimi 临时意见仅参考，用户按画面判断；后台 6 路任务继续跑。 | M:L65641 |

### 7.2 00:43–02:06 的实际修复与验证（与对话并列）

- **00:43 round650 三路并行**（T#123）：settings-security-hardening（Key G1/G2/G3）、pool-llm-cache（配置摘要入缓存键）、gui-a11y-focus（F-01/F-02）；lead 自己改 pipeline/focused_review/evidence_rules 统一写回与默认 R1/R2。
- **`50eb060`（00:47，P0 裁决链）**：focused 只产 `uncertain` + `second_opinion` + `needs_human_review=True` + 完整 arbitration（`independent_verified=False`），不再直出 confirmed；`strategy_current.json` 的 `evidence_rules` 从 `[]` 改为 `["R1","R2"]`，模块默认统一为 `("R1","R2")`；证据规则降级写回 arbitration/rule_status/confidence(≤0.49)/needs_human_review 与 `config.rule_findings` 快照；189 份 dev 影子对 R1/R2 命中 0 条；定向 166 passed（`p0_arbitration_fixes.md` L10-35）。
- **`6516fb8`（01:00）**：设置 Key 端点守卫（空/空白/`********` 换 base_url 保存与连接测试均 400、零 urlopen；显式新 Key 才可换端点；占位保存不写 env Key）、Pool 缓存键加入生效 LLM 配置 SHA-256 摘要并退役旧实例（并发探针 8 worker ×80+1 请求、641 请求 0 异常/0 超时/0 容量错误）、GUI 焦点/热区（手机 Tab4 scrollY 161→0；换一组 55×19.2→71×39.2；手机帮助 17×25→44×44；默认截图逐字节同哈希）。全量 1036 passed / 2 skipped / 2 xfailed（`settings_security_hardening.md`、`pipeline_pool_llm_cache.md`、`gui_focus_touch_fix.md`）。
- **`f942752`（01:10）**：后置裁决统一审计写回：`evidence_recheck`、`ppe_zoom` 重入/第二意见、`goggles_detected_veto`、`_temporal_fuse` 瞬时降级/持续加成全部写 `arbitration` 的 source/before/after/reason，保留原有判定条件；新增 8 项测试，全量 **1044 passed / 2 skipped / 2 xfailed**（`post_arbitration_audit_fix.md`）。
- **`0a92a32`（01:50）**：结题报告 PDF（25 页/15,335,279 bytes/SHA `0087A830…5929EE`）+ PPT（15 页/16:9/624,060 bytes）+ 讲稿与 QA 证据；独立复跑 `1044 passed, 2 skipped, 2 xfailed, 3 warnings in 27.94s`；`verify_report.py` FINAL PASS（`reports/defense/README.md`、`reports/defense/report/README.md`）。**这是既有结题材料，不是本任务要写的 GPT 版“聊天记录+进化过程”。**
- **02:05–02:06 新六路**（T#130–T#136）：role registry（task-25）、独立第二意见 shadow 引擎（task-26）、第二意见触发率/ΔFPR 影子（task-27）、真实视觉 canary（task-28）、storage 真实预检 pilot（task-29）、GPT 版脱敏素材（task-31，本文件）。均默认 off、不碰 blind_v1、不打印 Key。

### 7.3 写作期间新到的回执（02:18–02:34，`T#137`–`T#141`）

> 这一段发生在主会话素材快照（02:11 后）之后，来自团队聊天室快照 02:34:40；用于把“实时状态”补到最新。它不是主会话用户原话，不是验收结论，只记录新证据及其边界。

- **02:18 `T#137` / 02:23 `T#138` / 02:28 `T#139`**：`second-opinion-impl` 接 shadow-only 第二意见引擎（只写 `src/second_opinion_review.py`、测试与报告，不接主流程、不调真实 API）；`roles-registry-finish` 接 `model_roles` 测试与 registry 文档；`real-vision-canary-finish` 接实跑收尾。**快照时这三项仍在进行，未见完成回执，不能写成已完成。**
- **02:31 `T#140`，task-29 storage 真实预检 pilot 完成（candidate/shadow-only，非 189 验收，shelf 仍 HOLD，未提交 git）**：
  - 正式 run `sp-20261218T182234Z-2d663adf`，对 3 张真实 EHS 试剂柜图（均不在 189 dev 与 blind_v1）实调 `glm-4v-flash`（host `open.bigmodel.cn`，base64）→ **3/3 有效 `storage-sidecar-v1`、3 条真实 observation**；经现有 `load_sidecar` 校验 + `evaluate_storage_shadow` 复核。
  - 8 个三态字段完整率 **24/24 = 100%**（true 12 / false 12 / unknown 0，confidence 均 1.0；**complete ≠ correct**）。
  - Shadow：**candidates=0**；3 条均 not_confirmed，failed_conditions=`[mixed_storage_observed, accumulation_or_bagged]`（模型 mixed=false、disordered=false、bagged=false）；未调 prompt/规则追候选，**零候选 ≠ 无风险**。
  - 试错：首轮 `sp-20261218T182125Z-d8409488` 3 图全被 HTTP 400（code 1210，runner 初始 `max_tokens=2048` 超出 GLM [1,1024]）拒收、0 sidecar、拒绝留证；修正为 1024 后正式轮成功。累计图片尝试 6、正式轮成功 provider 调用 3、有效 sidecar/obs 3/3、被拒项 3。
  - 产物：`scripts/storage_precheck_pilot.py`；`reports/fusion/storage_pilot/runs/...`（raw/content/payload/sidecar/shadow/manifest `storage-pilot-run-manifest-v1` **未签名**）；`reports/fusion/storage_pilot_report.md`（255 行）；README。完整性复核 44/44 通过；Key/Bearer/Authorization 扫描 0 命中；未改 src/主流程/189 报告/blind_v1；HEAD 仍 0a92a32，未 commit。
  - **保留声明**：189 份 `storage_observations` 仍为 0、仍 `no_real_storage_sidecar/not_evaluated`；未签名 manifest 只是 pilot 审计，**非 provenance_verified/release**；shelf 保留并继续 **HOLD**。可接活：人审 3 份 sidecar；独立新 run；签名 manifest+release registry；runner 埋点；189 additive/cutover 复评仍 HOLD。
- **02:34 `T#141`，task-28 real-vision canary 低量实跑与收尾完成（≤2 张合成样例；未跑 blind_v1、未提交 git、未打印 Key）**：
  - 结论：`overall PASS`、`flow PASS`、**Gate A 2/2 PASS**、退出码 0、端到端 **50.7 s**；直连探针 ok（HTTP 1/1，parse_ok，2427 ms，1685 tokens）；Pipeline 2 张均 `mode=api`、LLM=`OpenAICompatibleVisionLLM/api`、`report.model_calls=3+3=6`、`analysis_errors=[]`、HTTP 6/6、wall 33.4 s / 14.6 s、findings 5 / 1（facts 非空可解析、报告 JSON 可解析、风险输出存在）；合计 HTTP **7/7**、重试 0、失败 0、tokens **22,272**（prompt 20,398 / completion 1,874，usage 缺失 0）；无 429/401/timeout。
  - 识别观察（informational，**非完整 Gate B**）：正例 `synth_flammable_near_heat_02` 命中 flammable_near_heat 且 confirmed（0.99）；正常对照 `synth_confuse_04` 仅 1 条 rejected、无 confirmed/warning → expected_match。**完整 onboarding §6 的 5+2 Gate B 未运行，不能声称识别验收通过或准确率。**
  - 改动：仅 `scripts/real_vision_canary.py` 1 行真 bug 修复（`_resolve_synthetic_images` 对带后缀 bare 文件名补查 `data/synth/`；修复前默认 dry-run 报“合成样例不存在”，修复后 `preflight_ok=True`）；其余未改。
  - 脱敏：独立扫描 9 个产出文件，真实 Key 精确命中 0，`sk-`/Bearer/认证头/智谱形态 0 命中；工作日志由 UTF-16 转 UTF-8。报告：`reports/fusion/real_vision_canary.json`（30,060 B）、`reports/fusion/real_vision_canary.md`（147 行，脚本生成+人工 §9 收尾）、`reports/fusion/real_vision_canary_work/`（7 文件）。
  - 可接活：获批后跑完整 Gate B（5 正例+2 正常对照）；人审 2 张原始 report（5+1 条）；独立复核脚本/报告；把 dry-run 预检纳入例行；决定是否提交脚本。
- 截至本素材最终快照（02:35–02:36）：**task-25/26/27 等仍在进行**；上述 task-28/29 的完成不改变整体 NO-GO、blind_v1 FAIL、blind_v2 非金标、shelf HOLD 与 189 份 storage 0 观测。

## 8. 子 Agent 关键回执摘录（供 GPT 写“团队贡献”时选用）

| 成员 / 任务 | 关键贡献（摘要） | 出处 |
|---|---|---|
| DS-A / DS-B | 联合审查训练门禁、flammable/food 硬门控、ChemEq25 taxonomy/风险消费、v0.13 融合分析 A/B 与跨审；DS-A 发现 v0.13 在 blind facts 上 17/19 假 spill；DS-B 发现 `risk_068` 冲突归一化前置阻塞。 | T#2–#8、#11、#16、#34–#37 |
| blind-v2-label / adjudicator / Kimi Code / 审查链 | 177 张唯一图→147 双标→105 条 Kimi 第三轮→临时 89/36/22 → 25 条硬分歧；integrity 复核 147 行哈希/ID/类型；全部非金标、授权 pending。 | T#25、T#33、#119 前序；`swarm_blindv2_integrity.md` |
| focused-review-audit + orchestration-design + pipeline-role-audit | 三条只读审计独立复现 focused 旁路 / R1-R2 实关 / 降级不回写；给出“VLM 只产 facts、规则判定、确定性复核、代码统筹、第二模型仅异源异 provider 且在 dev 影子 A/B”的架构建议。 | T#113、T#120、T#122；`focused_review_audit.md` |
| storage-negative-probe + storage-schema-review + adapter-boundary-review | 负例探针与独立评审交叉确认 `observation_to_fact` 通用旁路；后续复核确认原 R1 旁路关闭、指出 4 个语义残留；共同促成 `b3c9c2c`、`466a2cf`。 | T#93、T#94、T#105；`storage_negative_probe.md`、`storage_adapter_semantic_hardening.md` |
| shelf-decision + shelf-audit-shadow + shelf-retirement-review | 独立复算 189 份：禁 shelf 仅丢 ehs_023 一个 TP；shelf 审计影子 decision 0 变、audit 1 变；退役 HOLD，等 storage additive→cutover 全门。 | T#70、T#79、T#78；`shelf_fastpath_decision.md` |
| settings-security-hardening + pool-llm-cache + gui-a11y-focus | G1/G2/G3 Key 守卫 20 条新用例；Pool 摘要键+旧实例退役；F-01/F-02 真浏览器验证；三路全量 1036。 | T#124、T#125、T#126；对应三份报告 |
| gui-screenshot-cdp + api-settings-smoke + api-onboarding | 1440/390 真浏览器截图+焦点审查发现 F-01/F-02；23/23 API 设置探针发现 G1/G3/G4/G5；用户 API 接入/角色建议。 | T#118、T#119、T#121；`gui_screenshot_review.md`、`api_settings_smoke.md`、`user_api_onboarding.md` |
| release-auditor / release-readiness / release-next | 发现旧包 verify FAIL、同步清单 61,569 文件风险、回滚/依赖缺陷；后续把旧包归档、构建绑定 `b0ac939` 的增量候选包（verify PASS、874 passed）并保留 NO-GO。 | T#30、T#32、T#58、T#60、T#71；`reports/release/RELEASE_AUDIT.md`、`reports/release_next/VERIFICATION.md` |
| defense-report-pdf / defense-ppt | 25 页 PDF + 15 页 PPT + 逐页讲稿、真实截图与验证；独立复跑 1044；最终 `0a92a32`。 | T#128、T#129；`reports/defense/README.md` |
| 其他 | `authorization-contacts` 6/6 官网公开渠道、0/6 授权；`storage-additive-shadow` 189 扫描、真实 observations=0；`storage-provenance-design` 受控 runner/签名 manifest 设计；`real-normal-scout`、`plugin-autocomplete-test` 等作为早期辅助。 | T#69、T#103、T#104、T#31 |
| storage-precheck-pilot（02:31 完成） | task-29：3 张真实 EHS 试剂柜图 → 3/3 有效 sidecar/3 observations；完整率 24/24；shadow candidates=0；首轮 3 图 HTTP 400 因 max_tokens 超限，改 1024 后成功；未签名 manifest，仅 pilot；189 份仍 0 观测、shelf HOLD。 | T#135、T#140；`reports/fusion/storage_pilot_report.md` |
| real-vision-canary-finish（02:34 完成） | task-28：2 张合成图走真实 API Pipeline → Gate A 2/2 PASS、flow PASS、HTTP 7/7、tokens 22,272；正例命中 confirmed(0.99)、正常对照 expected_match；**非完整 5+2 Gate B，不是识别验收/准确率**。 | T#134、T#139、T#141；`reports/fusion/real_vision_canary.md` |

## 9. 脱敏自检与未收录项

- **未收录**：任何 API Key / AccessKey / cookie / token / 密码原文、手机号、邮箱、RPC id、与项目无关的个人事务（如游戏、壁纸、病历样图等）。原会话中确有含凭据的消息（如 M:L54602、M:L37553），本素材只保留“更换 Kimi Code API Key”这一事实，不引用其值。
- **系统内容**：不复制系统 prompt、技能清单、工具参数/结果、推理链、压缩摘要原文；只使用人类用户与 lead 的对话文本及团队公开回执。
- **金额/配额**：提到“Kimi 额度/中转站 DeepSeek/内存 4.1GB”等只保留与调度决策有关的事实；不披露账号、余额或计费明细。
- **数字边界**：`0.9859`、`9.711 FPS`、`1044 passed` 为子目标/工程回归；`blind_v1 42.11%` 是冻结 FAIL；`blind_v2` 临时标签不是金标。源码测试文件、未公开的模型权重/原始数据/个人标注均不在本文件内。
- **自检**：见 `sources.json` 的 `sanitization_self_check` 与最终回复；本文件不含真实凭据值。

> GPT 写作时：可直接引用“原话”并标注对应 `M:L…` / `T#…`；不要把本文件的摘要升格为逐字引语；不要补写没有出处的数字、日期或人物；如需新增评价，请明确写成“分析/推断”。

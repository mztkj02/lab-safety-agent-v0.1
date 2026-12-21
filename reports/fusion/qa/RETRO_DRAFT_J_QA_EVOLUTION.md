# RETRO_DRAFT_J — 质量保障与交付演进账

> 并行复盘草稿 J（质量保障与交付演进）。只新增本文件，未改代码、未 commit、未删数据；脱敏，不含 key/token/cookie/学号/姓名/内网地址。
> 截点：2026-12-22 00:40（Asia/Shanghai），r896 第二轮 commit `2edce92` 之后。文中数字均为**当时的报告口径**，不是独立验收。简写：`MASTER`=`CODE_AUDIT_r896_MASTER.md`，`PROCESS`=`RETRO_PROCESS_r896.md`，`LEAD`=`LEAD_SESSION_r902_LOG.md`，`DIGEST`=`RETRO_CHAT_DIGEST_r896.md`。

## 0. 先给六句结论

1. 测试数是**台阶式**的：12-19 的 1356 → 12-21 23:23 的 3585 → 12-22 00:38 的 3736；每一次大台阶都对应一次"审计→修→回归"，不是自然增长。
2. 第一轮的 3585 和第二轮的 3736 都是 `pytest tests` 全量、exit 0、`2 skipped / 2 xfailed` 不变；**passed 增长不等于缺陷清零**。
3. 方法论的主线是：**先写会红的测试 → 相关回归 → 里程碑全量 → 父 agent 在主线复验**。子 agent 的报告和"副本里验过"都不算合入。
4. 430 条审计（P0 5 / P1 91 / P2 334，P1 去重 87）里，**P0 5/5、P1 91/91 原始 ID、UX 6/6 个 P1 修完**；P2 只顺手修了少量。
5. 绿色测试只证明**回归保护**，不证明能力达标：没有独立验收集，整体仍约 62%、NO-GO。
6. 数据纪律是"只增不删"：旧报告、旧截图、旧会话、旧数字都保留；唯一的删除是 12-20 用户授权的旧弱数据清理。

**读表须知。** 每个绿色数字都绑三件事：命令、分支/commit、截点。3585 是 `1218noon` 上第一轮的全量，3736 是 `1221night` 上第二轮的全量；把两者混写、把 683 这类指定回归数当全量、把 1356 当成"审计后"的数，都是复盘里常见的错。下表"当时口径"均指该时点报告自报值，本报告未重跑测试。

## 1. 测试与验证里程碑表

| 时点（CST） | 验证节点 | 结果（当时口径） | 证据 |
|---|---|---|---|
| 12-18 | 合并队友核心前的"护栏" | 直接替换核心规则 → **123 项测试失败**，回退到 `1211noon-opt` 只留新模块走闸门；全量 **813 passed / 2 xfailed**；GUI 修复后 **850 passed** | `DIGEST` §3 12-18 |
| 12-19 凌晨 | round651 收口 | **1356 passed / 2 skipped / 2 xfailed / 3 warnings**，31.5s；含 `test_model_roles` 295、`test_second_opinion_review` 17；新增模块全部默认 off、未接 pipeline | `swarm_round651_summary.md` |
| 12-21 19:25 | r892 UI 第二波 | 新测 **14 passed**；指定回归 **683 passed / 2 skipped**（28 文件，87s）；Edge headless 真浏览器 **45/45** | `UI_WAVE2_r892.md` §0 |
| 12-21 21:25–21:48 | r895 告警防抖 + 离线 cacheguard | 各新增 6 条；**40 passed** / **62 passed**；r834 90 帧重放 alerts **7→0**、去重 **6→0**；lead 各复跑 **6 passed** | `LEAD` 21:27 / 21:48；`DEBOUNCE_FIX_r895.md` |
| 12-21 22:20–23:16 | r896 第一轮逐批修复 | **只跑相关回归**：43 / 821 / 447 / 587 / 231 / 274 / 154 / 435 / 123 / 115 / 230 / 84 等，各批新回归 6–56 条 | `MASTER` §3 |
| 12-21 23:23 | r896 第一轮**全量** | **3585 passed, 2 skipped, 2 xfailed in 135.23s**（exit 0） | `full_pytest_r896.txt` |
| 12-22 00:38 | r896 第二轮**全量** | **3736 passed, 2 skipped, 2 xfailed in 125.78s**（exit 0） | `full_pytest_r896_round2.txt` |
| 第二轮中段 | 一次中间全量观察 | **3704 passed / 4 failed**（3 条 CT-01 预算未修 + 1 条已知 GBK flake），归因、修完后再跑 | `PROCESS` 第 75 条 |

按 passed 栏净增：1356 → 3585 约 **+2229**，3585 → 3736 约 **+151**。这两个差值里有新增回归，也有因语义变化而改写的旧用例，不能读成"多写了 2229 个测试"。

## 2. 测试策略与方法演进

### 2.1 从"功能先走"到"先红后绿"

12-19 的 1356 很绿，但 round651 自评写明：roles、second opinion、trigger shadow、canary、storage pilot **全部默认 off、未接 pipeline**。12-21 白天同样有"先做引擎、后接线"的痕迹——r892 之前主链未真接。这个阶段的测试以模块单测为主，"绿"只说明模块自身成立，离用户可达还差一层。

12-21 21:57 用户改向（不追准确率，逐行查 bug/反人性/缺功能）后，修复流程变成：**先写新回归 → 未改代码前跑出红 → 最小修 → 同文件转绿 → 再跑相关回归**。多份 FIX 报告给了成对数字（红→绿原文留在 `fix_*_r896_pytest.txt`）：

| 修复批次 | 先红（未改代码） | 后绿 | 相关回归 |
|---|---|---|---|
| `FIX_A_AGENTS`（A-01~04） | 13 failed in 0.26s（第 14 条修中补） | 14 passed | 821 passed |
| `FIX_RULES` | 43 failed, 10 passed | 56 passed | 447 passed |
| `FIX_LLM` | 12 failed, 4 passed | 16 passed | 231 passed |
| `FIX_W3_EVAL` | 15 failed | 16 passed | 473 passed |
| `FIX_W3_LAB_P0` | 11 failed, 8 passed | 20/20 passed | 334 passed |
| `FIX_W3_SHADOW` | 10 failed, 1 passed（11 例） | 13 例回归全过 | 154 passed |
| `FIX_CT01` | 9 failed | 9 passed | 297 passed |
| `FIX_FB09_BACKEND` / `UI_ROUND2` / `UI_FINAL` / `UX_P1` | 7 / 7 / 8 / 8 failed | 7 / 7 / 8 / 8 passed | 315 / 426 / 440 / — |

三个补充规则，都是当晚踩出来的：

- **红要来自产品 bug，不是坏 fixture。** `FIX_W3_MISC` 第一次先红是 15 failed / 8 passed，其中一条是 fixture 没给"乙醇"登记别名"酒精"；先改 fixture 后得到干净红 **14 failed / 9 passed**，修后 23 条新回归、290 相关全过。报告必须写清红是谁造成的。
- **旧断言可以改，但要说明语义变化，不能放松生产校验。** `FIX_MODEL` 改完 fail-closed 后，旧 `test_dispatcher_r880.py` 出现 1 failed / 47 passed，原因是旧 helper `ok_backend(kind="local")` 没给 `base_url`；给 helper 补 loopback 默认值后通过。`FIX_EV09` 把旧用例的 `ppe_missing` 改为受支持的 `reagent_management`；`FIX_W3_SHADOW` 把原来"只许 1 条 fusion finding"的断言拆成 gas 与独立 visual 两条。这些都是**按新语义重写断言**，不是砍断言。
- **断言要触达行为，不能只做字面检查。** `swarm_gui_review` 记录过"删掉 reset 调用测试仍绿"的假保护；`DEBOUNCE` 还用"把共享锁临时换回每实例新锁"的反证法确认测试有敏感度：8 线程场景退化为 4/4 轮 streak=1、alerts=0，恢复共享锁后 8/8 轮通过。

### 2.2 相关回归 → 里程碑全量

每批修复只跑自己相关文件（上表 84–821 不等），这是为了并行与速度；但 **23:23 和 00:38 两次里程碑全量不能省**。中间那次 3704/4 的教训是：3 条 CT-01 未落、1 条已知 GBK flake，**"大部分绿"不能当可交付**，要先按归因分组、修完再跑。过程还明确：`tests` 未逐行审，只做相关回归；测试通过是回归结论，不是代码正确的证明。

### 2.3 环境坑（命令要固定）

- **整仓 `pytest` 会误收第三方测试。** 不带 `tests` 时会收 `reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests`，因 ultralytics 版本缺 `IS_PYTHON_3_13` 在 collection 阶段 `AttributeError` 中断，与产品无关。固定命令：`.venv\Scripts\python.exe -m pytest tests -q --tb=short`。
- **不要设 `PYTHONIOENCODING=utf-8`。** 设了会让 `tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end` 失败（子进程 `text=True` 用 gbk 解码）；不设全绿。两次全量都是在不设该变量下跑的。
- 截至截点仓库没有 `.github`/CI 配置，这条命令只活在报告和 README 里——这是流程债（见 §5）。

**验证不是免费的。** `RETRO_TOKENS` 的 00:14 快照覆盖与本项目相关的 881 个 DSH 会话（12 个主会话 + 869 个子智能体会话）、59,748 条 assistant 消息，合计 15.04B token，其中 cacheRead 占 97.54%，12-21 单日 3.56B token；869 个子 agent 会话贡献 69.8% 的消息。这些是**全部开发会话**的消耗，不是给 pytest 单独结的账，但足以说明"28 路并行审计 + 逐批修复 + 两轮全量"的成本主要花在把审计结论读进去、写成报告、再被父 agent 复核上，而不是跑测试本身（一次全量约 125–135 秒，只占很小一块）。

### 2.4 子 agent 报告 ≠ 合入

最硬的例子是 r893 的锁：报告说"副本来验 0/12 丢 streak"，但主线 `AlertDebouncer.__init__` 实际仍是 `self._lock = threading.Lock()`；直到 r895 重查才发现"子 agent 报告 ≠ 合入"（`DEBOUNCE_FIX_r895.md` §1、`PROCESS` 第 67 条）。同一次还有子 agent 报"全量观察 3704 passed / 4 failed"，那是未修完时的观察，不是最终数。父 agent 的验收动作被写成固定步骤：**在主线上 grep 证据 → 复跑新回归 → 自己跑全量 → 才写进 commit**。lead 复跑 debounce/cacheguard 各 6 passed 就是范例。

**一句话概括。** 这晚的测试方法论没有高深理论，就是四条可检查的纪律：新测试先证明能抓住旧 bug；修完用相关回归尽快知道有没有踩到旁边；里程碑用固定命令跑全量；父 agent 在主线复跑、把结果写进 commit。四条的每一环都有当晚的失败例子——假红（坏 fixture）、假绿（子串断言）、局部绿（3704/4）、报告绿而主线红（r893 的锁）——所以它比"多写测试"重要得多。

## 3. 每轮 audit→fix→verify ledger 概览

前史：12-21 较早的 r883 做过代码/安全/一致性三份审计，r889 做过 `AUDITFIX`；r894 做了 metrics weak 与 61 张截图的 UX 复审；r895 把 D01–D09 的 9 项旧数字在 7 份文档里改完。真正的 r896 主轮从 21:57 开始。

| 轮次 | 审计输入 / 范围 | 产出 | 修复与验证 | 收口 |
|---|---|---|---|---|
| r896 第一轮（21:57–23:25） | 28 路独立审查，**22 + 6** 两波；覆盖 `app/server.py` 5,946 行、`ui/index.html` 6,098 行、`src` 共 45,137 + 16,602 行，**合计约 73,800 行快照**；tests 未逐行审 | 原始 **430 条：P0 5 / P1 91 / P2 334**；P1 4 组重复（PT-01=S2-01、A-05=POLICY-01、A-06=POLICY-02、PIPE-03=LLM-01）→ **87 个独立 P1**；UX 复审另 14 条（P1 6 / P2 8） | **P0 5/5 全修**；第一轮修 52 个 P1 ID，余 39 个未开工；UX 6 个 P1 已修；逐批相关回归后全量 **3585 passed** | `d8d31e7` + `3a7df0d`，23:25，在 `1218noon` |
| r896 第二轮（23:30–00:39） | 剩余 39 个 P1：W3-EV-01..10、W3-LAB-03..10、W3-MISC-01..04、W3-SH-01..06、W3-BR-01、CT-01、EV-09、MR-01、PREFS-01、UX-05/UI4-18、FB-09、PF-03、UI1-01/02、PIPE-01 | 14 个批次陆续落盘（见下） | **P0 5/5、P1 91/91 原始 ID、去重 87/87、UX P1 6/6**；全量 **3736 passed** | `2edce92`，00:39:18，在 `1221night` |

第二轮代表批次（`MASTER` §3b）：W3-EV 新 16 / 相关 473；W3-LAB 新 22 / 427；W3-MISC 新 23 / 290；W3-SH 新 13 / 154；EV-09 新 9 / 297；CT-01 新 9 / 297；MR-01 新 11 / 640；PREFS-01 新 4 / 169；FB-09 后端 7 failed→7 passed / 315；PF-03 新 6 / 140；UI round2 7/7、UI final 8/8（440）；UX-05 根因新 13 / 809。第一轮的代表批次已在 §2.1 表里。

5 个 P0 是：S4-01 任意本机 JSON 读取；A-01 crop 复检把已确认的 `ppe_missing` 清空；W3-EXP-01 人工纠错把 test 样本写进 experience；W3-LAB-01 中文别名子串误命中；W3-LAB-02 把"VLM 自报 + 含瓶字 + 库存命中"当确认试剂。它们的修复都带回归测试，但 `MASTER` 末尾自己注明：**静态审查 + 最小复现，不是独立验收、不是安全认证**。

**审计的边界也要说清。** 28 路各自无上下文、并行读文件，因此 430 条里既有真 bug，也有重复（4 组）和合并后认为不成立的项；第一轮"已修 52 / 未开工 39"是 ID 计数，不是严重度加权，也不是"52 个都同等严重"。审计只覆盖 src/server/ui 的静态快照，**没有逐行审 tests、没有做运行时渗透、没有覆盖部署环境**。所以这张 ledger 的正确读法是"一轮发现了什么、修了什么、用什么测试证明"，而不是"审计过了就没有 bug"。

## 4. git / commit 与"数据不删、备份"原则

| commit | 时间（CST） | 内容 | 体量 |
|---|---|---|---|
| `9ad232a` | 12-21 14:20:12 | r865–r869：VLM bench、prompt presets、gateway/fusion、review-loop、clean-room PASS；本轮起点 | 245 files，+45669 / −195 |
| `d8d31e7` | 12-21 23:25:28 | r896 第一轮：逐行审计 + P0/P1 修复；"tests 3585 passed" 写进提交信息 | **828 files，+376917 / −208505** |
| `3a7df0d` | 12-21 23:25:53 | 补总表 + 会话日志（2 files，+11 / −1） | 小提交 |
| `2edce92` | 12-22 00:39:18 | r896 round2：修完剩余 P1；"91/91 IDs, 87/87 unique; tests 3736 passed" | **105 files，+11538 / −543** |

**分支要读得准。** reflog 显示 `1221night` 是 **12-21 23:56:27** 才从 `3a7df0d` 创建并从 `1218noon` 切过去的（用户 23:55:53 说完之后）；所以 `d8d31e7`、`3a7df0d` 都在 `1218noon` 上，`1221night` 只比它多 `2edce92` 一个提交。截至截点 **未 push**。把"23:25 的 3585 绿"说成"已经在 1221night 上"是常见误写。

**提交前的纪律。** 每次提交前先跑全量，提交信息里直接写 passed 数（`d8d31e7` 写 3585、`2edce92` 写 3736），`3a7df0d` 单独补总表与会话日志——后来者只看 `git log` 就能把"代码、测试、审计报告"三样对上。提交没有把 3GB 模型/数据和凭据带进去；`2edce92` 的 105 个文件全是代码、测试、文档与 qa 记录。

**数据不删、只增备份：**

- 用户 21:13 的原话是"这个会话的数据先留着、不要删，之后做总结的时候要用"（`LEAD` 顶部）。当晚所有历史报告/截图/旧会话都保留；OOM 的旧会话（294MB / 98,318 行 / 1,709 轮）是归档不是删除，用户也把"工科导论"会话归档保留。
- 重放与重跑一律**写新副本**：r895 重放另存 `paced_gated_r834_r895.py`，旧 gate 不动；qwen 续跑 42→56 时旧 42 条另存 `.bak_r895.json`，旧数字保留；`record_hash` 因新增审计字段与旧存盘不同（0/90），写明是预期而不是回归失败。
- 但不是绝对：**12-20 有用户授权的旧弱数据清理**——旧弱集 722.9MB、lab-yolo 178GB→16.8GB（逻辑删 161.35GB、实际释放约 119.1GB，commit `743650d`/`96385f8`）。这条要如实写，它不削弱"r901 之后只增不删"的纪律。
- 提交范围是代码 + 测试 + 文档 + qa 报告；3GB 模型/数据没有入库，仍在工作区。凭据类文件不入库；PF-03 的终态是"主文件明文按用户接受保留，只收紧 Windows ACL、`.bak` 不落明文"。

## 5. 还欠的质量债

| 债 | 现状 | 为什么不能忽略 |
|---|---|---|
| **P2 334 条未清** | 只有少量随批顺手修（PIPE-04/05/06、VID-02/04/06、S4-03、S3-03、PREFS-03/06/07）；UX P2 8 条无独立 FIX，其中 UX-07/12 仅部分缓解（K 草稿口径） | 模板库不进流水线、告警升级/ack 未接、分析/视频无取消超时入口、无清除 API Key 入口、事件无分页、`RiskLedger/IncidentService` 零生产调用、`model_policy` 偏好无消费者——都是"用户以为有"的缺口 |
| **2 skipped + 2 xfailed 两次都在** | 3585 与 3736 两次全量同样 2+2 | r900 evidence-audit 原自跑 **19 passed / 3 xfailed**（EA-08/09/10）；EA-10 修复后已修，**EA-08/09 未收口**，修复后同口径复跑未见落盘、待补；全量另 2 个旧 xfailed 与之分开计。不是"零欠账" |
| **测试本身没被审计** | tests 未逐行审；只做相关回归 | 有旧断言按新语义改写、有只做子串断言的假保护；缺 test lint/覆盖门槛，也没有 CI |
| **没有独立验收测试集** | 56 / 52 / pilot15 全是 in-sample；GT v2 是 AI 共识非人工金标；fresh60/60b 无 gold 且已用；r785 是回溯集；线上真实反馈 n=0 | 绿色只证明不回归，**四条硬线仍未按独立口径达标，整体约 62%、NO-GO** |
| **真实 E2E 未测的点** | 未连真 RTSP 摄像头；webhook 只在 mock 本地服务验过；FB-09 的 UI 用 Node 桩验、未起 Flask 真往返；PIPE-01 只补了可选 `camera_id`（默认空、per-upload scope），真实摄像头会话未验；视频结果不进分析记录；MR-01 只接 `review.secondary` shadow、`perception.primary` 未接且独立性 false；accuracy_estimator 真实 n=0；未重启线上服务复验；Edge 45/45 是 headless 自动化的真浏览器检查，不是带真模型的全流程用户 E2E | "接通了"仍可能是测试内接通；接线类修复必须补 E2E 才算闭环 |
| **P1 修复的边界** | CT-01 并发 overshoot ≤ workers−1、未知价首请求后才 fail-closed；PF-03 明文保留；UI1-02 只给文案+手动命令、无自动删除 API；UX-05 只修根因，旧报告/PDF 未回填；MR-01 独立性 false | 这些残余要写进最终交付，不能说"全部修完=全部解决" |

**建议（只提，不改）：** ① 把 `.venv\Scripts\python.exe -m pytest tests -q --tb=short` 写进 CI/文档，禁止用整仓 `pytest`、禁止设 `PYTHONIOENCODING`；② 建 `tests_acceptance/` 独立目录 + 新未用池 + 预注册 + 人工金标，与回归测试分开报数；③ 按严重度清 P2、逐条解 xfail，并对测试本身做一轮"先红是否真红"的抽查；④ 为 RTSP、webhook、重启后服务、真模型全流程各补一条可重复的真实 E2E；⑤ 最终报告固定写"passed 数 / skipped / xfailed / 命令 / 时间 / commit"，让每个绿色数字可回查。

**优先级排序。** 第一优先是独立验收集（无它，任何准确率都不能对外）；第二是真实 E2E（RTSP、webhook、重启、真模型全流程）；第三是 CI 与测试质量审计（让"绿"可复现、可追责）；最后才按用户感知清 P2 与 8 条 UX P2。P2 不影响 GO/NO-GO 结论，但它是"该有却没有"的功能缺口，会在答辩里被问；xfail 的严格证据链则直接关系"可追溯可回滚"这条硬线，不能留到下一版。

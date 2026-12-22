# lab-safety-agent 工科导论开发全流程复盘（RETRO_PROCESS_r896）

> 性质：**只读历史复盘**，只新增本报告；本文作者未改产品代码、未 commit、未删数据。
> 状态：**终态，2026-12-22 00:40 左右（00:46 按 lead 更新核对）**——分支 `1221night`，HEAD `2edce92`，全量 **3736 passed, 2 skipped, 2 xfailed**。文中 00:07 的中间快照（首轮 52 P1 等）只作过程，不再当结论。
> 所有数字均为**报告口径 / 当时状态**，不是最终验收；引用处尽量写报告名与 §。文件名均在 `reports/fusion/` 或 `reports/fusion/qa/` 下（另注者除外）。
> 隐私：不写 API key、token、cookie、学号、真实姓名、本机用户名、内网地址；只说「本机」「微信」。
> 模型与 token 的量化统计见同目录 `RETRO_TOKENS_r896.md`（由 retro-tokens 线从本机会话日志统计）；本报告只写模型选型与和流程有关的 token 事实。

## 目录

1. [一页结论](#1-一页结论)
2. [全流程时间线](#2-全流程时间线)
3. [整套系统流程与硬门](#3-整套系统流程与硬门)
4. [踩坑全集](#4-踩坑全集)
5. [Swarm / teamwork 的发现](#5-swarm--teamwork-的发现)
6. [当前状态与未完成](#6-当前状态与未完成)（含 [6.3 不建议继续做的](#63-不建议继续做的)）
7. [证据索引与读法](#7-证据索引与读法)

---

## 1. 一页结论

- **整体 ≈62%，NO-GO**：四条硬线（bbox ≥90%、风险漏报 <10%、监控流 ≥1FPS、证据链可追溯可回滚）都**没有**按「独立、干净」口径 claim 达标（`GOALS_r879.md` §0；`METRICS_WEAK_r894.md` §0）。
- **没有独立测试集**：56 / 52 / pilot15 全是 in-sample；fresh60 / fresh60b 无 gold 且已被用过；r785 是回溯设计集；线上真实反馈 n=0。所有准确率只能叫诊断/探索，不能叫验收（`METRICS_WEAK_r894.md` §3；`EVALUATION_PROTOCOL.md`）。
- **bbox 主口径是 GT v2 .3984**（56 张 / 852 框，TP 446/852，preds 1424，in-sample、AI 共识 GT、非 gold、非验收）。旧 GT 439 的 .4674 只是旧尺；+3px 外扩旧 .4852 → GT v2 .3032，**不应启用**。oracle 66.08% 是「6 源并集覆盖上限」，**不是 AP、不是模型能力**（`gt_v2_r871.md` §0/§3；`METRICS_WEAK_r894.md` B1–B4）。
- **风险 r785 回溯漏 2/31=6.45%**，Wilson 95% 上限 20.7%，FP 13/40，无独立 gold，**非验收**（`METRICS_WEAK_r894.md` R1；`risk71_real_r895.md`）。
- 21:57 用户改向：**不追准确率，逐行查代码**。22:00 起 28 路独立审计，覆盖 src/server/ui 约 **73,800 行**快照；原始 **430 条（P0 5 / P1 91 含 4 组重复 / P2 334）**，去重约 **87 个独立 P1**；另有 UX 复审 **14 条（P1 6 / P2 8）**（`CODE_AUDIT_r896_MASTER.md` §0；`UX_REAUDIT_r894.md` §0）。
- **终态修复**：**P0 5/5、P1 91/91 个 ID（去重 87/87）、UX P1 6/6 已修**；**P2 334 仅少量顺带修**（绝大多数未动）。总表已更新为「已修 91 / 在修 0 / 未开工 0」（`CODE_AUDIT_r896_MASTER.md` §0）。首轮 52 P1、第二轮 33+1 等只是过程数，见 §6。
- **里程碑全量**：第一轮 3585 passed / 2 skipped / 2 xfailed in 135.23s（23:23，过程里程碑）；**终态全量 3736 passed, 2 skipped, 2 xfailed in 125.78s**（`full_pytest_r896_round2.txt`，00:40 左右）。**终态提交链**：`d8d31e7`（828 files）→ `3a7df0d` 是 23:25 在 `1218noon` 上的两步；`1221night` 于 **23:56:27** 从 HEAD 创建（用户 23:55:53 后）并包含它们；**`2edce92`（00:39:18）在 `1221night` 上**（`r896 round2: fix all remaining P1s ...; tests 3736 passed`）。此前「第二轮未全量/未 commit」只是中间态（`CODE_AUDIT_r896_MASTER.md` §0；`RETRO_CHAT_DIGEST_r896.md` §5.2）。
- **三份最该先读的报告**：`CODE_AUDIT_r896_MASTER.md`（审计总表）、`METRICS_WEAK_r894.md`（口径/差距体检）、`LEAD_SESSION_r902_LOG.md`（当晚会话流水）。

---

## 2. 全流程时间线

> 早期日期来自 `git log`（本机仓库）与 `docs/初版方案.md`、`docs/失败案例记录.md`、`docs/EXPERIENCE_LADDER_REPORT.md`；12-18 以后来自 `reports/fusion/` 各报告。表中数字均为当时口径。
> **时间线校正**（以 `RETRO_CHAT_DIGEST_r896.md` 为准；只读 DSH 用户消息，截点 00:20）：项目第一条人类指令是 **10-25 20:09:39**（10-24 只是会话创建，无项目指令）；补回被漏掉的 **12-20** 整天；「多 Key / 多模型 / 按任务用途」的真实发言是 **12-21 17:58:01**（原误记为 12-18 17:55）；`1221night` 是 **23:56:27** 才创建，不是 23:20–23:30 的里程碑。

| 时间 | 目标 / 硬约束 | 做了什么 | 发现的问题 / 转折 | 验收或状态 | 证据 |
|---|---|---|---|---|---|
| 10-16 代码 / **10-25 20:09 项目指令起点** | 高校化学/材料实验室危险场景识别 + 自进化 Agent；多 Agent、工具调用、保守仲裁、模拟不冒充真实 | 10-25 20:09:39 首条项目人类指令：下载仓库、读课程 PDF，写开题报告/答辩 PPT；初版方案 → 三 Agent + 工具申请 + 冲突表 + 版本化策略 + 成本 | 早期「模拟结果被标 confirmed」「基础对照组永远 0 分」等可信度/对照组病 | 修 `simulated` 状态；对比实验恢复 | `RETRO_CHAT_DIGEST_r896.md` §0/§1.2；`docs/初版方案.md`；`docs/失败案例记录.md` E1/E2 |
| 10-23–10-25 | 真模型、真数据 | 公开数据集导入；GLM-4V 接入；84 样本三组对比；修标注与评测口径、指标全部重算 | 指标曾算错；clone 后路径失效 | 修后重算，补仓库自检 | `git log` 10-23/10-25；`docs/失败案例记录.md` |
| 11-29 | 补硬伤、开发集闸门 | 修 10 处硬伤；试剂长期记忆/相容性/准实时；晋升强制确认人；`/api/latest` | 17/41 报告读不到（`web_` 前缀）；Web 评测非递归 glob 全漏报；审批缺 `approved_by` | 修 + 回归；后来这些类别仍是重点 | `docs/失败案例记录.md` 开头；11-29 commits |
| 12-04 | 经验包做成模型无关数据集 | `dataset/` 6 文件；experience 16 条教训/23 条硬负样本；防泄漏 `check_no_leakage`；四模型「经验阶梯」 | 早期 7 模型×43 张「经验包涨 4~7pp」被审计否掉：59% 收益来自 3 张图、功效仅 1.5%；阶梯实验后增益约 0.5 张（1.2pp），**在噪声内** | 诚实结论：增益来自任务说明，不是「继承人工经验」 | `docs/EXPERIENCE_LADDER_REPORT.md` §0；`docs/DATASET_CARD.md` §5 |
| 12-16 | 用户先质疑训练集与准确率 | 18:11「训练集不干净，会不会前面其实没有效果」 | 这是 12-18/12-20 追问的起点；此前报告没有落点 | 用户质疑，非正式验收 | `RETRO_CHAT_DIGEST_r896.md` §3（12-16） |
| 12-18 | 用户 01:43「swarm it」、09:46 直问「这个准确率是认真的吗」；多 Agent 制度化 | ChemEq25 YOLO 独立 test mAP@50 .9859；blind_v1 19 张漏 42.1%（未达标）；流式 9.711 FPS / p95 29.67ms（**用 benchmark GT，不代表真 PPE 精度**）；swarm 接活/完成/可接活清单规则成形 | 旧数字/旧说法很多；注意：多 Key/按任务用途需求其实是 **12-21 17:58:01**，不是 12-18 17:55 | 当日 1218noon 打包推送；12-18 起有 `swarm_*` 报告 | `RETRO_CHAT_DIGEST_r896.md` §3；`README.md` 旧版块；`swarm_gui_review.md`；`team_claim_audit.md`（round652） |
| 12-19 | 多 Agent 协同、盲测 v2 准备 | round651 汇总：roles、second opinion、trigger shadow、canary、storage pilot；全量 **1356 passed / 2 skipped / 2 xfailed** | focused 直出 confirmed 是旧 blind_v1 召回来源 → 已改 uncertain，旧召回不能继承；crop 在 blind_v1 是死代码（调用 0） | **全部新增模块默认 off / 未接 pipeline**；blind_v2 未冻结 | `swarm_round651_summary.md`；`team_claim_audit.md` |
| 12-20 | 用户追问「真的比之前好吗」、要求拿测试集；四条硬线锁死 | 20:36「真的比之前好吗」、23:10「要不要拿一个测试集试试看」。20:37–20:44 清旧弱数据 722.9MB + lab-yolo 178GB 旧池（逻辑删 161.35GB、实际释放约 119.1GB、D 盘 53.5→172.6GB），commit 96385f8；主路改大模型（VLM），5 路 Kimi 盲评 r785 71 张 | 首个 Kimi 盲评保守漏报 21/31=67.7%；当日 **94 条人类消息、去重主线 82 条**（原表漏整天）；硬线不许改 | 20:45:24「硬性要求不许改变」；四条硬线锁死 | `RETRO_CHAT_DIGEST_r896.md` §0/§3（12-20）；`GOALS_r879.md` §0 |
| 12-21 17:24–19:25 | 用户新增：模型横评、应用内评测、视频 ≥1FPS、常见监控流、一页纸 PDF、我的记录、3 步引导、mock 横幅、诚实边界；17:58:01 多 Key/按任务用途 | r865 VLM 横评；r875 PDF/记录；r876 视频/监控流；r878 benchmark；r884 主链接线；r888 多模型档案；r892 UI 第二波（多模型/评测/偏好/思考过程/记录/PDF/数字刷新） | 视频/监控流/PDF 等**先做引擎、后接线**；r892 前主链未真接 | r892 新测 14 passed、683 passed、Edge 45/45；**真 GLM n=8 AP50 0.0** | `MODEL_BENCHMARK_r878.md`；`UI_WAVE2_r892.md` §0；`VIDEO_ANALYSIS_r876.md`；`STREAM_INGEST_r876.md`；`RETRO_CHAT_DIGEST_r896.md` §3 |
| 12-21 19:25–21:12 | 收口前把指标、UX、文档都校准 | r871 GT v2 修尺；r883 代码/安全/一致性审计；r890 accuracy estimator；r891 feedback tuning；r893 profiles 接线；r894 metrics weak + UX 复审；r895 文档 D01–D09 | **20:33–20:42 61 张实拍**后 UX 报告缺失（崩溃）；r894 指出所有硬线不达标；D01–D09 文档 7 份全过期；`max_cost` 等仍只存不读 | 9/9 文档旧口径改完（未复跑全量）；UX 61 张逐张读完 → 14 条 | `AUDIT_CONSISTENCY_r883.md`；`METRICS_WEAK_r894.md`；`UX_REAUDIT_r894.md` §0；`DOCS_CONSISTENCY_r895.md` §0 |
| 12-21 21:12–21:57 | 第 3 次 DSH 崩溃后继续；先修最伤的 | `HANDOFF_r901`：旧会话 294MB/98,318 行/1,709 轮 → 21:08 renderer OOM；新会话 21:13 接手；21:20 派 4 线；21:25 debounce 修；21:28 risk71 真跑；21:40 offline cacheguard；21:48 qwen3-vl 续完 56/56 | risk71 真模型 5/31=16.13% 漏、25/40=62.5% auto FP；API 复跑 7/31、27/40（同模型同样本波动）；API 丢 usage `tokens=0`；qwen AP50 .0782；**84.51% 只是 pilot15 in-sample** | 4 线都带报告 + pytest；r895 改 7 份文档；**无独立验收** | `HANDOFF_r901.md` §0–§3；`risk71_real_r895.md` §0/§2.2；`DEBOUNCE_FIX_r895.md`；`OFFLINE_CACHEGUARD_R895.md` |
| 12-21 21:57–23:25 | **用户改向：逐行查 bug / 反人性 / 缺失功能** | 22:00 首波 15 路 → 28 路（22+6 补漏）；22:23 派 S4-01；P0/P1 分批修；22:48 又崩一次，归档会话、补完第三波；23:16 UX P1 修复落盘 | 任意本机 JSON 读取；crop 复检把已确认 PPE 清空；test 涌入 experience；别名子串；VLM 自报就确认试剂；预算/接线/状态机/并发坑成批出现 | 430 条；5 P0 全修；52 P1 ID 已修；39 未开工；**tests 未逐行审** | `CODE_AUDIT_r896_MASTER.md` §0–§3；`LEAD_SESSION_r902_LOG.md` 22:00–23:17 |
| 23:20–23:30 | 里程碑收口 | 全量 `pytest tests` | 整仓 pytest 会误收第三方测试；设 `PYTHONIOENCODING=utf-8` 会让 video CLI 子进程 gbk 解码 fail | **3585 passed, 2 skipped, 2 xfailed in 135.23s**；在 **`1218noon`** 上 commit **d8d31e7** → **3a7df0d**（23:25）。**23:56:27** 才从 3a7df0d 建 `1221night`（用户 23:55:53 之后） | `CODE_AUDIT_r896_MASTER.md` §0；`LEAD_SESSION_r902_LOG.md` 23:20–23:30；`RETRO_CHAT_DIGEST_r896.md` §5.2 |
| 23:30–00:07（中间态） | **第二轮：清剩余 P1** | 逐个补 W3-BR / EV-09 / W3-MISC / W3-SH / UX-05(agents) / PREFS-01 / MR-01 / W3-EV 等；随后 W3-LAB、CT-01；00:10 后又派 FB-09、PF-03、UI1-01/02、UX-05(UI) | 当时尚未 commit、尚未全量；中间观察 **3704 passed / 4 failed**（3 个 CT-01 预算 + 1 个已知 GBK flake，后归因） | 中间数（已被下一行终态取代）：00:10 只有 34 个 P1 ID 的报告（33 个完整 + UX-05 部分），待收尾 6 项 | `LEAD_SESSION_r902_LOG.md` 末尾；`FIX_W3_BRIDGE_r896.md`…`FIX_CT01_r896.md`；`FIX_W3_LAB_r896.md`；team_chat 00:07–00:15 广播 |
| 00:07–00:40 | **收尾、全量、提交** | 继续落盘 FB-09/FB09 后端、PF-03（仅 DACL/.bak）、UI1-01/02、PIPE-01、UX-05(UI)，以及 `FIX_UI_FINAL_r896.md`；00:39:18 提交 | 中间态「未 commit/未全量」到此结束；全量 3736 passed / 2 skipped / 2 xfailed in 125.78s | **P0 5/5、P1 91/91 IDs（87/87 独立）、UX P1 6/6 已修**；**commit 2edce92 在 1221night**；P2 334 仅少量顺带修 | `full_pytest_r896_round2.txt`；`git log`/`git show 2edce92`；`CODE_AUDIT_r896_MASTER.md` §0；`FIX_PF03_r896.md`、`FIX_UI_FINAL_r896.md` |

---

## 3. 整套系统流程与硬门

> 依据：`docs/AGENT_ARCHITECTURE.md`、`WIRING_MAINPATH_r884.md`、`PROFILES_WIRING_r893.md`、`UI_WAVE2_r892.md`，以及 `app/server.py` / `src/pipeline.py` 的函数与路由。默认配置下**只有一个 VLM 调用阶段**；风险分析、证据复核、调度仲裁是确定性代码，**不是三个独立 LLM**（`AGENT_ARCHITECTURE.md` §1）。

```text
[上传图片/视频/监控流 URL] → app/server.py: /api/analyze
   → 输入校验（白名单/大小/本地路径与 URL 限制）→ 抽帧/时间戳
   → 预处理：YOLO（人员/PPE/实验室物品）、OCR、装置/物品、HeinSight 化学相（可选）
   → 事实层 facts：VLM combined_precheck + 工具回填（crop 复检、OCR）
        ↓ facts_v2_guard → extended_hazard_policy → fact_candidate_gateway
        ↓ (可选) abstention_confidence_gate / 候选 gate
   → 规则/证据：facts_v2_rule_adapter → risk_rules（候选、等级、置信）
        → evidence_rules（只可降/驳回）→ risk_judge_mainpath（三态判定）
        → (开启时) 分析模型只能补 recommendation；复核模型只能下调/驳回
   → 多源融合：sensor_fusion / twin / tracking / autonomous_risk_shadow（默认/在线并非全开）
   → 终局 mainpath_wiring：analysis_failed 伪 finding → 人审；AlertDebouncer 去抖
   → AsyncNotifier → 仅 alert_triggered 且偏好开启才发 webhook
   → 写盘：report JSON+MD / PDF、events.sqlite3、review_ledger 哈希链、alerts_r884/、cost_ledger
   → 前端：首屏引导/上传、结果+报告、思考过程、分析记录、模型评测、监控流、事件复核、模型设置
   → 人审 → self_evolution / feedback_tuning / experience_dataset → 版本与回滚
```

### 3.1 每一步的输入、文件、门

| 环节 | 数据怎么流 | 关键文件 | 硬门 / 人类介入 |
|---|---|---|---|
| 输入与预处理 | 上传 → 类型/大小校验 → 图片或按 1 秒抽帧 → `SafetyAnalysisPipeline._resolve_inputs`；YOLO/OCR/物品事实 | `app/server.py` `/api/analyze`；`src/pipeline.py` `analyze/_recognize_frame_items`；`src/stream_ingest_r876.py`、`video_analyzer_r876.py` | 上传白名单/64MB；监控流不许内网探测/任意本地文件（VID-01 已修）；**无独立测试集** |
| 事实与候选 | VLM 输出 `items/relations/spills/obstructions/ppe_checks/reagent_checks` 等；工具（crop/OCR）可回填；`facts_v2_guard` 判 read/evidence 是否够；`extended_hazard_policy` 管危害字段三态；缺证据 → 人审 | `src/agents.py`；`facts_v2_guard.py`；`extended_hazard_policy.py`；`fact_candidate_gateway.py`；`abstention_confidence_gate.py` | 无 evidence 的裸对象不得算强候选；crop 复检不能清除已确认；VLM 自报≠OCR 标签 |
| 规则与严重度 | `risk_rules` 生成候选并定 severity/confidence/evidence_chain；`evidence_rules` 复核；`risk_policy_gate` 按用户策略；`risk_judge_mainpath` 给 `frame_decision` | `src/risk_rules.py`；`src/evidence_rules.py`；`src/risk_policy_gate.py`；`risk_policy_profile.py` | `confirmed/uncertain/rejected/simulated`；严重度只能白名单；rejected 不得被复核「复活」；`risk` 策略不得被当成 suppressed |
| 融合与证据链 | 传感器/视觉/时间线融合；`twin` 仿真、`tracking` 区域、`autonomous_risk_shadow` 影子账本；`review_ledger` 哈希链 verify | `sensor_fusion.py`；`twin.py`；`tracking.py`；`shadow_evidence_store.py`；`review_ledger`；`autonomous_risk_orchestrator.py` | 影子账本 `verify_ledger` 不得默认 recover 后再验；rollback 先读全再原子替换；`candidate/warning` 不得当强证据 |
| 终局判定 / guard | findings → 规则判官三态 → `wire_analysis` 追加 `analysis_failed` 伪 finding（高、uncertain、needs_human_review）→ 事件队列；`auto_candidate` **不改 status、不 confirmed** | `src/risk_judge_mainpath.py`；`mainpath_wiring_r884.py`；`app/server.py` 导出 | 分析失败不能显示「无风险」；`record_only` 不进 pending；无 key 的 mock 明确标模拟，不生成失败事件 |
| 告警 | `frame_decision`→alert streak→`AlertDebouncer`→alerts 落盘；`AlertDebouncer` 需 `camera_id` scope、跨实例共享锁、独立新鲜帧才计数 | `mainpath_wiring_r884.py`；`app/server.py`（camera scope）；`reports/alerts_r884/` | 缓存/合并帧不算 streak；同帧不重复；默认上传≠同一 camera；PIPE-01 是已登记设计取舍（上传独立 scope 后阈值难达） |
| 通知 | `notify_enabled`/`notify_webhook` 偏好 → `AsyncNotifier` daemon 队列 → webhook | `src/notifier_r885.py`；`src/mainpath_wiring_r884.py` | 仅 `alert_triggered` 且 opt-in 才发；队列满不阻塞 `/api/analyze`；PREFS-01 第二轮才接通 |
| 记录 / 报告 | report JSON + Markdown；一页纸 PDF；`events.sqlite3` 事件库；`list_analysis_records` 读回；哈希链 verify | `src/report_pdf_r875.py`；`app/server.py`；`reports/sessions/`；`reports/events.sqlite3` | `record_id` 只许 session roots 内、默认 `allow_path=False`（S4-01）；`load_analysis_record` 不再吃任意绝对路径 |
| 多模型 / 预算 | 当前 settings 模型 + 已启用 profiles（按用途 recognition/risk/orchestrator）→ `DispatcherLLM` → 失败 fallback human_review；`model_roles`（默认 off）→ `review.secondary` shadow only；`cost_tracker` 记账/预算 | `model_profiles_r888.py`；`model_dispatcher_r880.py`；`dispatcher_llm_r884.py`；`model_roles.py`；`cost_tracker_r885.py`；`pipeline.py` | local_only 必须校验 host 且不接受远程 http；角色默认 off；预算未知价 fail-closed；并发 overshoot ≤ workers−1（CT-01 残余） |
| 视频 / 流 | 视频每秒 1 帧 → 并发逐帧 → 时间线合并；流 probe→grab；`JobRuntime` 超时/取消；`streaming.py` 慢路径 | `video_analyzer_r876.py`；`stream_ingest_r876.py`；`job_runtime_r882.py`；`streaming.py` | 视频不进「分析记录」（已知缺口）；未连真 RTSP 摄像头；VLM 挂死不得占死槽位；流 URL 打码 |
| 前端 | 场景分析（引导→上传→结果/思考过程）；模型评测；分析记录；监控流；事件复核；模型设置（旧单模型+新 profiles）；花费/模式药丸 | `ui/index.html`；`app/server.py` | 首屏只能留 1 个主 CTA；两套入口需明确主路径；两 guard 要写最终判定；无 key/mock 大横幅 |
| 反馈 / 自进化 | 人工复核 → 事件状态 → `feedback_tuning`（默认不应用）/ `self_evolution`（规则/提示词版本）→ 晋升需闸门 + 确认人；回滚校验后原子执行；经验包/消融 | `src/self_evolution.py`；`feedback_tuning_r891.py`；`experience_dataset.py`；`evolution_v2.py`；`experience_ablation.py` | 晋升须确认人；回滚失败不得改规则；反馈不得把 test 写进 experience；FB-09 第二轮才做后端入口 |
| 影子学习 | 影子账本 + 影子候选 + `second_opinion` 只 shadow，不写回 findings；`model_roles` shadow-only | `shadow_evidence_store.py`；`autonomous_risk_shadow.py`；`second_opinion_review.py` | 影子结果不得标「独立验证」；未确认/ warning 不是强证据；没有独立 gold 不能说已验收 |

**两条硬门要分开读**：`docs/AGENT_ARCHITECTURE.md` 的「当前默认链路」是运行时门/判官；`GOALS_r879.md` §0 的「四条硬线」是项目 NO-GO 验收门。前者只保证不出错误结论，后者仍未达标（`README.md` 12-21 块；`GOALS_r879.md` §0）。

**文件与模型口径**：默认 `.env` 当前是智谱 **glm-4v-flash**（bbox 不可用、必须人审）；r865 统一 prompt 旧 GT 单模型最好 Kimi **.4044**（88.75s/req）；DS latest .1628（显式 0–1000 归一化 .2360）；Qwen3.8-Omni .3049；本地 qwen3-vl:8b 56 张 GT v2 **.0782**（`README.md` 12-21 块；`METRICS_WEAK_r894.md` M1–M4；`vlm_bench_r865/local_big/REPORT.md` §10）。开发子 agent 用 `provider=commandcode / model=deepseek/deepseek-v4.1-flash`（`LEAD_SESSION_r902_LOG.md` 21:20 表）；这只是开发助手，不是被评测对象。

**开发 token 速查（来自 `RETRO_TOKENS_r896.md`，只读本机 DSH 会话日志，快照 2026-12-22 00:14:22–25）**：与 lab-safety-agent 相关的 **881 个会话**（12 主 + 869 子智能体）中，去重后 **59,748 条 assistant 消息**、59,736 条带 usage；**totalTokens 15,037,564,742 = input 322,424,091 + cacheRead 14,666,997,382 + output 48,143,269**，cacheRead 占 **97.54%**；8 provider / 22 个 provider/model，Top3 占 91.49%。口径：只含本机 DSH 会话 assistant usage，**不含 API 评测、CLI 直调、生图配音**；实时日志单次快照，不同时点不可相加。详见 `RETRO_TOKENS_r896.md` §0–§2；模型清单见 `RETRO_MODELS_r896.md`。

---

## 4. 踩坑全集

> 每条格式：**现象 → 根因 → 教训 → 现在怎么防（含证据）**。带 ID 的为 r896 审计原始 ID（`CODE_AUDIT_r896_MASTER.md` 可查状态）；未带 ID 的来自历史报告/指标报告。

### 4.1 数据与评测口径（最贵的一类坑）

1. **in-sample 被当能力。** → pilot15 容器 AP50 **84.51%**（TP 63/71，252 preds）是 15 张同集选权（报告口径约 74,637 次搜索的上界），直搬 56 张只有 .3980；同集还有 56 张多轮调参。→ 根因：在同一批图上搜组合/权重/阈值，再在同一批图上报分。→ 教训：搜参集 ≠ 测试集；报分必须带「搜过没搜过、几张、谁选的权」。→ 现在：对外只当 in-sample 上界，不写验收；`GOALS_r879.md` §0、`METRICS_WEAK_r894.md` B4、`DEMO_SCRIPT_r856.md` §0。
2. **GT 改版不可跨尺比。** → 旧 439 框 .4674；修 4 张 dense 坏图后 GT v2 852 框，最佳 .3984（−.0690），+3px 旧 .4852 → .3032；但 dense4 反而 .0596→.2712。→ 根因：旧 GT 漏标 413 个容器且框偏松，旧 .4674 被高估；+3px 红利来自坏 GT 的松框。→ 教训：GT 一变，所有分数重算并换尺；方向不一定是涨。→ 现在：只写 GT v2 .3984；旧尺退役、+3px 关闭；`gt_v2_r871.md` §0/§1.1/§4、`DOCS_CONSISTENCY_r895.md` §0。
3. **数据泄漏：写回路径绕过闸门（W3-EXP-01，P0）。** → 人工纠错一条 test 图即可把 test 的 sample_id/标签关系写进 experience.json。→ 根因：`check_no_leakage` 只在 `build()` 调，`record_correction` 新写入路径没调。→ 教训：防泄漏要拦**所有入口**，不能只拦构建器；还要有 canary 测试证明检查器会抛。→ 现在：已修（6 新回归，相关 54 passed）；`DATASET_CARD.md` §5 的反向验证可作范式。
4. **训练/测试混用的「经验增益」是伪增益。** → 7 模型×43 张原来「+4~7pp」；独立审计：59% 收益来自 3 张图、统计功效 1.5%、方向偏多数类；阶梯实验后只剩 1.2pp、噪声内。→ 根因：零样本 prompt 47 字符、经验包 4515 字符，混了「任务说明」与「人工经验」。→ 教训：对照要只变一个变量；小 n 的显著不叫显著。→ 现在：经验阶梯 8 变体作为诚实基线；`EXPERIENCE_LADDER_REPORT.md` §0。
5. **qwen3-vl 56 张：换了 GT 才是真相。** → 12 张 .3032、28 张 .2448、34/56 .2289 都曾是「活的数字」；跑满 56/56 后 GT v2 **AP50 .0782**（TP 115/852，preds 368，旧 GT .1486，dense4 .0042，32/56 有 TP），parse 98.21%（含 json54、regex1、empty1）；wall 32m04s。→ 根因：小样本子集被 2 张 dense 图主导、旧 GT 版本不同。→ 教训：只报同 GT 尺的完整 n；过程数字不要写进对外。→ 现在：只记 56/56 GT v2 .0782；12 张 .3032 仅历史；`vlm_bench_r865/local_big/REPORT.md` §10、`METRICS_WEAK_r894.md` B9。
6. **risk r785 的 6.45% 不是独立验收。** → union+zoom 漏 2/31=6.45%，但 Wilson 95% [1.79, 20.72]%，上限 20.7；FP 13/40；union 3/31、v3.1 4/31、v2 12/31；gated replicate 仍 2/31；n=31 时 1 张=3.2pp。→ 根因：r785 参与过 prompt/zoom 设计（回溯），样本小，无独立 gold。→ 教训：点估计过线不等于过线；CI 必须一起报。→ 现在：写「回溯、非验收」；要新未用池 + 预注册 + 独立人审 GT，约百例级；`METRICS_WEAK_r894.md` R1/§3。
7. **oracle 是全源并集覆盖，不是能力上界。** → 旧 GT 8 源并集 326/439=74.26%；6 源旧尺 68.79%；GT v2 6 方法 563/852=**66.08%**；全部 10 源 73.9% 也不到 90。→ 根因：它只问「任意源有没有 IoU≥.5 的框」，不排序、不扣 FP；有框到但排序差/重复框的空间。→ 教训：不能拿 oracle 当模型能力，也不能由它推出「以后加源也到不了 90%」。→ 现在：只写「覆盖上限、不是 AP」；并收窄推论为「只在**当前已有来源之间**加票/融合/重排不足以到 90%；需要更准的新来源、人工框或小目标方法」（`RETRO_FINAL_REVIEW_KIMI_r896.md` 第 4 项；`METRICS_WEAK_r894.md` B3/表后要点 2）。
8. **小样本与分层口径。** → auto 层 10/10、auto FP 0/40，但整体阴性「自动 FP」13/40=32.5%，是模型报了类型、多数进人审；heat 支持仅 3；12 张 gemini .2001 不可当 56 张。→ 教训：先报层（auto/人审/any-tile），再报 n；小支持数只探索。→ 现在：分层写；`METRICS_WEAK_r894.md` 表后要点 3–4。
9. **GT 本身不是 gold、许可未清。** → GT v2 是 AI 重标/多模型共识，与部分被评模型同族、非人工确认；risk 包 42 AI 共识 + 29 用户裁决；benchmark56 的 licenses 漏 3 张、15 条待回源、`external_release_ready=false`。→ 教训：GT 也要 provenance；数据集卡要写清「谁标、什么依据、可否发布」。→ 现在：所有数字带「AI 共识、非 gold、非验收」；`METRICS_WEAK_r894.md` §3.4、`gt_v2_r871.md` 顶部边界。
10. **线上真实反馈是空的。** → accuracy_estimator 真实库 **n=0**（event_reviews 0 / human_review_actions 0；events 7 全 simulated）→ 线上准确率 null；且即使用户复核，复核人=使用者、只统计被复核子集，有选择偏差。→ 教训：别用「本地估算」冒充验收。→ 现在：输出必带 `本地估算、非独立验收`，漏报不可估计；`ACCURACY_ESTIMATOR_r890.md` §17/§245。
11. **样本级 ≠ 事件级。** → `EVALUATION_PROTOCOL.md` §1 固定写 `evaluation_level: sample`、`event_level_available: false`；没有 track_id/事件 ID 就不能叫「事件漏报率」，多帧重复不能当多个独立事件。→ 教训：指标名要和评测单元绑定。→ 现在：输出固定字段与白名单；`EVALUATION_PROTOCOL.md` §1–2。
12. **「多源一致」不是准确率。** → fresh60 DS↔Kimi .4434/.4339；+4px DS→Kimi .4917 但反向 .3666；fresh60b 无 gold，union 阳性 40/60 不等于召回。→ 教训：一致性只能说明都看到了相似东西，不能换算成 90%。→ 现在：不把 fresh60 当验收，不把一致性当准确率；`METRICS_WEAK_r894.md` B8/R4/R5。
13. **把旧 bench 当新尺。** → `data/benchmark56` 内嵌旧 GT v1（439 框），应用内 AP 先读它（heat 只 4 框且不全）；r892 UI 已标旧值过时并补 GT v2 .3984。→ 教训：数据和显示要同一个版本；否则应用内评测永远旧尺。→ 现在：UI 明标并写 GT v2；切 GT v2 sidecar 仍建议；`METRICS_WEAK_r894.md` B10/§3.4。
14. **「子集 AP50」被混进横评。** → pilot15 .8451 与 56 张 .3984 经常一起出现；Kimi .4044（r865 旧 GT/统一 prompt）与 r837 .3157（旧 prompt）不是同一条。→ 教训：每行都带 n、GT 版本、prompt/采样；不同尺不能并列排序。→ 现在：`DOCS_CONSISTENCY_r895.md` §0 统一口径；对外模板写「GT 版本 + 来源 + 是否 in-sample」。

### 4.2 评测脚本与统计 bug（「跑出数」不等于「数对」）

15. **usage 丢失还记了账（S4-02）。** → `make_benchmark_llm_call` 包装固定返回 `usage=None`；tokens 恒 0，60/71 张全 0，但台账按估算 token 记 `cost_recorded=true`。→ 根因：适配器丢真 usage、下游把估算当已测。→ 教训：测的是「成功且有 usage」的样本还是全部样本？估算不得写成实测。→ 现在：已修；risk71 报告并列 A（91,214 tokens，真 usage）/B（0，包装丢）；`risk71_real_r895.md` §2.2、`CODE_AUDIT_r896_MASTER.md` §2。
16. **预算门不存在（CT-01）。** → `max_cost_usd_per_execution` 没有消费者，设了照跑；benchmark plan 的预算预估也不拦。→ 根因：字段/UI 先做，运行时没接。→ 教训：只存不读的配置=假开关。→ 现在：第二轮已修（`check_budget.can_proceed`，未知价 fail-closed，preflight 402，逐请求 gate + usage_log 入账；9 新回归）；残余：并发 overshoot ≤ workers−1、未知价首个请求后 fail-closed、旧直连 LLM 无逐次计量、不含 video/stream/pilot；`FIX_CT01_r896.md`。
17. **calibration 把失败/空报告当 100% 置信（W3-EV-03）。** → `_sample_confidence` 对空 findings 返回 1.0，失败样本可拿 ECE=0、Brier=0。→ 教训：缺数据不是满分；校准要先把失败样本单列。→ 现在：`analysis_errors` 非空返回 None + `failed_samples` 单列；16 passed；`FIX_W3_EVAL_r896.md` W3-EV-03。
18. **层级目录漏读（W3-EV-01 / W3-EXP-05 / W3-SH-06）。** → `_load_run` 只读顶层 → 当前 session 分层报告读 0 份；evolution_v2、risk_forecast 同病，静默当 0 样本/静默 hold。→ 教训：读报告要递归 + 按报告内 `sample_id`，重复 ID 显式失败，不能 `except: continue`。→ 现在：统一 `_iter_report_data`/`_load_report_index` 的递归；16 新回归（含 473 相关）；`FIX_W3_EVAL_r896.md` W3-EV-01；`FIX_W3_SHADOW_r896.md` W3-SH-06。
19. **calibration 用「有报告」当总体（W3-EV-02）。** → 漏报标签被静默丢，标签外报告反当正常负样本。→ 教训：分母必须是 label 总体，缺报告/失败报告要显式列 ID。→ 现在：以 labels 为权威，输出 missing/failed/excluded；`FIX_W3_EVAL_r896.md`。
20. **置信门会把候选丢光（W3-EV-05/06/07）。** → gateway `decision=no_candidate` 但 candidates 非空时无分支命中→可能返 clean；guard 的 needs_human/violations 活跃时 frame 仍可 human_required=False；gateway 与 guard 的 risk_candidates 不一致也不报。→ 根因：多道 gate 各看各的字段，无 cross-check。→ 教训：候选集合不一致要 fail-closed，不能落进 clean。→ 现在：三处已修，强制 human + `REASON_GATEWAY_MISMATCH`；16 新回归；`FIX_W3_EVAL_r896.md`。
21. **YOLO 推理失败=「未发现」且 ok=True（W3-EV-04）。** → 加载/推理异常被当 0 个物体。→ 教训：工具错误要冒泡成 ok=False，不要伪装成阴性。→ 现在：读 `detector.error`，带权重/错误信息；已修；`FIX_W3_EVAL_r896.md`。
22. **κ 统计的自娱自乐（W3-EV-08/09）。** → 外部一致性主解读只按点差 >0.05 就说「确实可传承」，无视自己的 CI 重叠；Fleiss κ 行校验是 `or True`，缺票/未知类型仍计入分母返回有限但无意义 κ；run_mode 也不校验标签。→ 教训：统计先验证输入合法性；说「更一致」要配对差 CI 下限 >0。→ 现在：配对 Δκ CI + 空过时明说不充分；κ 不规则/未知标签抛 ValueError；已修；`FIX_W3_EVAL_r896.md`。
23. **被驳回的错别字还污染 FPR（W3-EV-10）。** → `load_predictions` 先判白名单再判 status，rejected 的 finding 计 invalid，还进正常样本 FP。→ 教训：状态优先于标签格式；人工驳回不算系统结论。→ 现在：先 rejected，单独 `rejected_findings`；已修；`FIX_W3_EVAL_r896.md`。
24. **benchmark 延迟只算成功样本。** → 失败越慢越多、平均成功延迟越小，推荐并发偏乐观。→ 教训：计时/吞吐要说明分母；先跑后接的 sizing 用错误分布。→ 现在：审计 P1 在清单中（`code_audit_r896_bench.md`）；引用 r878 的推荐并发要带此边界。
25. **报告正文数字写死（W3-EXP-02）。** → `experiment_fewshot` 写死 N_TOTAL=43/N_NORMAL=25 与结论，换 `--limit`/模型后正文和表矛盾。→ 教训：报告数字从结果计算，不手抄。→ 现在：已修（动态）；`FIX_W3_EXP_r896.md` §W3-EXP-02。
26. **消融的「full」其实是截断包（W3-EXP-04）。** → compact 只留 8/16 条教训却标「全部纠错教训」。→ 教训：实验分组必须有独立校验（hash/条数）。→ 现在：已修；`FIX_W3_EXP_r896.md`。
27. **miss_rate 不把失败样本算漏报（W3-EXP-03）。** → 与自己的「失败算答错」相反，漏报被低估。→ 教训：失败样本在 recall 里是 miss；分母/规则统一。→ 现在：已修；`FIX_W3_EXP_r896.md`。
28. **同一模型同 prompt 也会 ±2 条。** → risk71 主运行 5/31=16.13%、FP 25/40；API 复跑 7/31=22.58%、27/40（temperature 0 仍不可逐条复现）；parse 71/71；A/B 都完整，不择优。→ 教训：单次跑动不要当能力真值；报告要列两次不挑。→ 现在：A/B 并列；`risk71_real_r895.md` §0/§2。
29. **hash/口径字段变更让旧记录对不上。** → OFFLINE_CACHEGUARD 新增审计字段后 record_hash 0/90 与旧存盘不同（预期）；对比重放要说明。→ 教训：加字段会改 hash，不要拿 hash 差异当回归失败；保留旧报告，新副本另存。→ 现在：新副本 `paced_gated_r834_r895.py`，旧不动；`OFFLINE_CACHEGUARD_R895.md` §0。
30. **只看 parse 成功率高≠评测对。** → parallel qwen 56 parse 98.21% 仍 AP .0782；glm bbox parse 44.64%。→ 教训：解析率与定位能力是两件事，报告别混。→ 现在：分别写 parse 与 AP；`vlm_bench_r865/local_big/REPORT.md` §10、`METRICS_WEAK_r894.md` M2。

### 4.3 代码 / 事实 / 并发 / 安全

31. **任意本机 JSON 读取（S4-01，P0）。** → `/api/analysis_records/<path:record_id>` 把 record_id 当路径，`load_analysis_record` 的绝对路径分支可读任意本机 .json；实测项目外 marker 200，`llm_profiles.json`/`llm_config.json` 有 api_key 字段。→ 根因：ID 与文件路径没分离；接口默认信任路径。→ 教训：读文件 API 必须 allowlist/根目录 containment，不能把用户串当路径。→ 现在：`allow_path=False` 默认拒 + session roots containment + HTTP 键校验；7 新回归、43 passed；`SECURITY_FIX_S4-01_r896.md`。
32. **crop 复检清空已确认风险（A-01，P0）。** → 首轮 confirmed ppe_missing 0.8；crop 返回不含 ppe 的最小 JSON 后，最终无 ppe finding。根因：`combined_precheck` 的 crop 工具复检直接重建 facts，把工具/Agent 输出当唯一真相覆盖旧事实。→ 教训：补证据是 merge，不是 replace；按身份合并并保留旧字段。→ 现在：已修（`_merge_facts_after_tool`），含 A-02..04 共 14 回归，821 passed；`FIX_A_AGENTS_r896.md`；`code_audit_r896_agents.md` L43。
33. **工具说「我检查了」就确认（A-03）。** → 任意 truthy 补漏结果把 `reagent_rechecked` 置真；标签区不可见也能 confirmed。→ 教训：完成标志要有可用行/证据门槛，不能看返回非空。→ 现在：已修。
34. **严重度 max() 选反（RULES-01）。** → `max(SEVERITY_RANK)` 把 high 盖成 medium；多个 confirmed 候选选主结论选错。→ 教训：排序方向要显式、有单测；不要假设数值越大越严重。→ 现在：已修。
35. **否定句被当火源（RULES-02）。** → 「无明火/没有火焰」判成正在工作的明火热源 → confirmed high。→ 教训：规则文本匹配要看否定窗口；中文否定词是常见误报源。→ 现在：已修。
36. **政策「全部可调」名不副实（A-05/POLICY-01；A-06/POLICY-02）。** → 41 个 params 中 26 个 gate 根本没读；`DECISION_POLICIES` 允许 `risk`，唯一消费者把除 human_review 外全映 suppressed。→ 教训：配置字段要 grep 消费者；枚举语义要在唯一入口兑现。→ 现在：已修（+56 新回归，447 passed）；`FIX_RULES_r896.md`。
37. **local_only 的三种绕过（LLM-03/MD-01/PF-01/PF-02）。** → 多图直连绕过 local_only；只看 `kind==local` 不校验 host；`127.` 前缀被当本机域名；远程 http 无警告，Key 与图片明文出网。→ 教训：container 的「本机」必须 URL 解析后的 host 精确判定 + scheme 限制，不能字符串前缀。→ 现在：已修（PF-01/02、MD-01、LLM-03）；`FIX_PROFILES_r896.md`、`FIX_MODEL_r896.md`、`FIX_PIPELINE_R896.md`。
38. **上传 SSRF/任意本地视频读（VID-01）。** → 监控流 API 接受任意 URL/本地路径 → 内网探测 + 任意本地视频抓帧；URL 里的密码还会进 repr/日志。→ 教训：监控流要 host allowlist/内网拒绝，本地 path 要 session 根；日志打码。→ 现在：已修（+VID-02/04/06 顺手），123 passed；`FIX_VIDEO_r896.md`；`stream_ingest_r876.py` redact。
39. **PPE 被默认豁免（UI1-01）。** → 「高危实验」默认不勾 → 静默豁免 PPE 缺失，结果页从不回显被豁免项。→ 教训：安全开关默认值必须保守；豁免要显示在结果里。→ 现在：终态已修（UI：高危默认 checked、豁免明细回显）——`FIX_UI_ROUND2_r896.md`；`CODE_AUDIT_r896_MASTER.md` UI1-01。
40. **文本别名子串/反向包含（W3-LAB-01 P0；W3-LAB-06；W3-MISC-04；W3-LAB-03）。** → 无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇；反向包含「水」命中「双氧水」；登记表「硫酸」命中硫酸铜/硫酸钠；跨帧合并旧名保留却把 source 升 OCR。→ 根因：没词界/整名匹配；合并只看几何不看名称冲突。→ 教训：中文实体匹配用整名 + 限定词/白名单，不能 in；别名要有负例测试。→ 现在：W3-LAB-01 已修；06/03/04/07/08/09/10 第二轮已修；`FIX_W3_LAB_P0_r896.md`、`FIX_W3_LAB_r896.md`。
41. **VLM 自报+「瓶」+库存名=确认试剂（W3-LAB-02，P0）。** → 模型说名称 + 任意含「瓶」证据 + 库存名命中，就 confirmed 并伪造 label_text。→ 教训：VLM 自报不是 OCR 标签；来源和确认级别要分开。→ 现在：VLM 分支一律 `vlm_unconfirmed`；`FIX_W3_LAB_P0_r896.md`。
42. **OCR 置信没有下限（W3-LAB-10）；护目镜任意一个框就豁免（W3-LAB-09）。** → 0.11 分文本仍以 ocr_label 确认；桌上闲置护目镜也能否决高危 PPE 缺失。→ 教训：低置信 OCR 不得走「看清标签」的确认路径；PPE 要看同一个人头部区域。→ 现在：第二轮已修（OCR 最低 0.7；同图 person 头部相交）；`FIX_W3_LAB_r896.md`。
43. **用户库存的新试剂永远确认不了（W3-LAB-07）；传感器类型被当 unmapped（W3-LAB-08）。** → OCR/VLM 只认内置 15 个试剂词表；5 个已注册 sensor_fusion 类型被判 coverage_gap 强制人审。→ 教训：配置里加了数据，消费端词表也要扩；融合类型要 known。→ 现在：已修（库存扩词表；sensor_fusion known/status）。`FIX_W3_LAB_r896.md`。
44. **影子账本「先 recover 再验链」（W3-SH-03）。** → `verify_ledger` 默认 `recover_tail=True` 先删坏尾行再验，篡改/损坏可得到 ok:true；rollback 也先 recover。→ 教训：验链是只读；修复要显式 opt-in。→ 现在：verify 默认 false、rollback 禁 recover；已修；`FIX_W3_SHADOW_r896.md` W3-SH-03。
45. **rollback 半路截断（W3-SH-02；ORCH-01）。** → `rollback_to` 先截 ledger 再读 queue，queue 损坏时返回失败但 ledger 已回卷；ORCH-01 只回滚 ledger，不回滚 heat/debounce/人审队列。→ 教训：回滚要「读全→备份→原子 replace→失败恢复」；状态机多份状态要一起回。→ 现在：SH-02 已修（先读全、三临时文件 replace）；ORCH-01 已修；`FIX_W3_SHADOW_r896.md`、`FIX_REVIEW_R896.md`。
46. **深度 6 直接 str(dict) 漏 secret（W3-SH-01）。** → `_sanitize_meta` 深度到 6 先把容器字符串化，forbidden key 不再过滤。→ 教训：脱敏要覆盖任何深度；超深度用固定占位，不 repr。→ 现在：返回 `<max-depth>`；已修。
47. **未确认视觉被当强证据（W3-SH-04）；一个正常传感器事件吞掉全部视觉风险（W3-SH-05）。** → candidate/warning 把高传感器报警升 confirmed；有正常 sensor 事件时未关联视觉风险 `inferred_risks` 消失。→ 教训：证据强度要白名单只认 confirmed；无关联风险不能因别处正常就不报。→ 现在：已修（强状态只留 confirmed；独立 `visual_inferred_risk`）；`FIX_W3_SHADOW_r896.md`。
48. **回滚后状态不一致（A-02/SO-01/W3-MISC-03）。** → rejected 被复核当「新的驳回冲突」，默认写人审；第二意见把 rejected 用 downgrade/uncertain 改回 uncertain（升级）；`apply_rules` 把 rejected 复活成 uncertain。→ 教训：rejected 是单向终态，复核不能升级；状态机要单调。→ 现在：三处已修（`FIX_A_AGENTS_r896.md`、`FIX_REVIEW_R896.md`、`FIX_W3_MISC_r896.md`）。
49. **扩展危害「任一 false 即无危害」（EV-01）；裸对象 guard 判 ok（EV-04）。** → 其它 hazard 字段没观察也被判无危害；没有 flags/label/evidence 的对象也算强候选。→ 教训：三态逻辑要「全看到 false 才 suppressed」，缺证据要人审。→ 现在：已修（EV-01/04，587 passed）；`FIX_EVIDENCE_r896.md`。
50. **adapter 只映射 2 类，其余被静默当 no_rule_candidate（EV-09）。** → `facts_v2_rule_adapter` 缺 ppe/flammable/packaging/container 字段映射。→ 教训：不支持的 risk_type 应显式 `adapter_unsupported_risk_type:<原因>`，而不是说「无候选」。→ 现在：第二轮已修（9 新回归、297 passed）；`FIX_EV09_r896.md`。
51. **登记表并发丢更新（S3-02）。** → 40 并发只留 30 条；无锁读改写、写入非原子，损坏被当空表。→ 教训：共享 JSON 要么锁 + 原子写，要么换库；损坏不能静默当空。→ 现在：已修，435 passed；`FIX_SERVER_r896.md` S3-02。
52. **同 Process 复用累积 usage/routing（LLM-01/PIPE-03）。** → 第二次分析串入第一次的 calls/attempts/usage/routing_log 并重复记账。→ 教训：按 run 归零/拷贝，不要从实例累计值取报告。→ 现在：已修（231 passed）；`FIX_LLM_r896.md`、`FIX_PIPELINE_R896.md`。
53. **慢任务/在飞任务没有超时（ST-01/RT-03/RT-01/RT-02）。** → VLM 挂死永久占 `_slow_pending` 槽，慢路径停摆、close 无限等；JobRuntime stop 阻塞、drain 无限等；缺失的下一帧不触发 stale；adapter 不校验 schema（字符串 risk_types→单字符）。→ 教训：所有并发路径要超时+取消+槽位回收；外部结构 schema 校验。→ 现在：RT-01..03/ST-01 均修（84 passed）；`FIX_RUNTIME_R896.md`。
54. **告警防抖三坑（DEBOUNCE_FIX_r895）。** → 默认 camera 跨上传共用（A→streak1，B→streak2 误触，r891 实测 alerts=1）；r893 共享锁补丁没落到主文件（8 线程×12 轮 12/12 丢 streak）；缓存/合并帧重复计 streak（r834 7 次 trigger 全在 `neardup_coalesce`）。→ 教训：防抖的「独立帧」定义要显式；锁要跨实例；多实例必须共享 state。→ 现在：r895 3 处修（6 新回归、40 passed）；上传用 `upload:<report_id>` scope；r834 重放 alert 7→0、去重 6→0（`OFFLINE_CACHEGUARD_R895.md`）。
55. **CLI 绕过主链失败兜底（PIPE-02）；判官 `record_only` 仍进 pending（PIPE 类 P2）。** → `main.py analyze` 绕过 r884 的失败兜底/判官/防抖，模型失败还显示「未识别到明确风险、待复核 0」；关人审时 `record_only` finding 仍被 `_reasons` 列为待复核。→ 教训：两个入口必须同一后处理；`record_only` 要显式跳过。→ 现在：PIPE-02 已修（274 passed）；record_only 类在 P2 清单。
56. **「接通了」其实没接（CT-01、PREFS-01、FB-09、MR-01、UI1-02）。** → 预算、webhook、feedback_tuning、model_roles、保留天数都只存/只读不消费；用户配置以为生效。→ 教训：新字段要 grep 消费者、看 UI→API→运行时的全链路；接线要有 E2E 测试。→ 现在：PREFS-01、MR-01、CT-01、FB-09（后端 + UI）、UI1-02 均已修；`FIX_PREFS01_r896.md`、`FIX_MR01_r896.md`、`FIX_CT01_r896.md`、`FIX_FB09_BACKEND_r896.md`、`FIX_UI_FINAL_r896.md`。
57. **回滚先改规则后校验（FB-03）；回滚到旧版被当草案撤回（S3-01）。** → 校验失败的回滚也把规则库改成旧版；界面报成功但当前版本没变。→ 教训：两阶段提交：校验→替换；界面状态读回真实版本。→ 现在：已修（115 passed）；`FIX_FEEDBACK_R896.md`、`FIX_SERVER_r896.md`。
58. **反馈的「同意」串用（FB-02）；示例块假称来自用户反馈（FB-01）。** → `accuracy_optin`「仅本机、不上传」被当 feedback_tuning/外部模型同意；auto_case 自动回路写成「来自你的复核反馈」并去 origin。→ 教训：同意按用途分开存；数据来源标签不能美化。→ 现在：已修；`FIX_FEEDBACK_R896.md`。
59. **同名模板静默覆盖（PT-01/S2-01）。** → 新建同名「我的模板」直接覆盖旧正文，UI 只说已保存。→ 教训：create 不能当 upsert；覆盖要有版本/确认/恢复。→ 现在：已修（231 passed）；`FIX_LLM_r896.md`。
60. **告警已 resolved 但 incident 永远 active（PREFS-02）。** → EventStore review=resolved 无法关闭 incident：适配器固定写 lifecycle=active。→ 教训：状态机适配器要把外部状态翻译到所有下游。→ 现在：已修（230 passed）；`FIX_PREFS_r896.md`。
61. **simulated 被当 confirmed；坏对照组被当「提升」。** → 早期 mock 置信 0.42 过 0.35 复核阈值标 confirmed；基础对照组因工具逻辑恒 0 分。→ 教训：模拟永不能进 confirmed；对照组为 0 先检查对照组。→ 现在：`simulated` 强制状态、复核阈值 0.45；`docs/失败案例记录.md` E1/E2。
62. **「看到 R1」却把直接加热乙醇当规范（W3-MISC-02）；「不确定在通风橱」被当 0.85 位置（W3-MISC-01）。** → R1 NEAR 词表缺乙醇/丙酮/易燃液体；中文否定/不确定词没词界，被当 fume_hood_1 可佐证。→ 教训：安全词表要有易燃物与否定词专项；不确定必须 unknown。→ 现在：第二轮已修（290 passed）；`FIX_W3_MISC_r896.md`。
63. **证据链 EA 未全收口。** → r900 evidence-audit 自跑 19 passed / 3 xfailed（EA-08 告警未进 hash 链、EA-09 回滚不撤告警、EA-10 verify 自动「治好」坏尾；r893 共享锁补丁未 apply）；后续 EA-10 已修，EA-08/09 未收口，**修复后同口径复跑未见落盘、待补**（全量另有 2 个旧 xfailed，不能混为一谈）。→ 教训：不要用「有 ledger」或全量 2 xfailed 替代证据链验收。→ 现在：W3-SH-02/03 相关修复已落盘，但 EA 独立复跑仍要补；`METRICS_WEAK_r894.md` §3.5；`RETRO_FINAL_REVIEW_KIMI_r896.md` 第 1 项。
64. **schema 不符的探针/旧测试「被绿」。** → 多处在未改代码前测试就过，或测试只做子串断言（`swarm_gui_review.md` #4：删掉 reset 调用测试仍绿）。→ 教训：新测试必须先红；断言要触发行为而非搜代码文本；修完保留红→绿原文。→ 现在：第二轮多份报告给出「先红（15 failed/7 passed）→绿（22 passed）」；`FIX_W3_LAB_r896.md`、`FIX_W3_MISC_r896.md`。
65. **fixture 自己错会伪造「红」。** → W3-MISC 先红 15 failed/8 passed，其中一条因 fixture 没给「乙醇」登记别名，改 fixture 后干净红 14 failed/9 passed。→ 教训：先分辨红来自产品 bug 还是夹具；报告要写清。→ 现在：`FIX_W3_MISC_r896.md` §2。
66. **并发/重叠写文件。** → r884/r892/r893 都改 `app/server.py`/`ui/index.html`；r892 明确「独占改动面」并同步 6 个旧断言；后来第二轮多处只能「未改 app/ui，因别人在改」。→ 教训：一个文件同一时间只能一个 owner；不然以最后写入为准会吞改。→ 现在：第二轮按 owner 独占文件派活；`UI_WAVE2_r892.md` 顶部；`LEAD_SESSION_r902_LOG.md` 21:20 表。
67. **r893 修过的锁其实没落主线。** → r893 报告说「副本验证 0/12 丢」，但主线 `AlertDebouncer` 仍是实例锁；直到 r895 重查才发现（`DEBOUNCE_FIX_r895.md` §1）。→ 教训：子 agent 报告 ≠ 合入；父 agent 必须在主线重跑并 grep 证据。→ 现在：lead 复跑 6 passed；`LEAD_SESSION_r902_LOG.md` 21:27。

### 4.4 工程流程

68. **长会话 OOM/崩溃。** → 旧会话解压 294MB / 98,318 行 / 1,709 轮，21:08 `Desktop renderer exited: oom`（之前 React #185）；22:48 又崩一次。→ 教训：超长会话要会话级分片，先落 HANDOFF，再开新会话；历史记录保留不删。→ 现在：`HANDOFF_r901.md`、`LEAD_SESSION_r902_LOG.md` 明确「只增不删」；新会话只读 HANDOFF + 关键报告。`HANDOFF_r901.md` 21:12。
69. **文档数字长期不同步（D01–D09）。** → r883 一致性审计指出 7 份文档 9 项旧数字/旧声明（如 2618 passed/1 failed、旧 GT .4674、oracle 74.3%、「无 LICENSE」）；到 r895 才 9/9 改完。→ 教训：数字改完要同步出处（§/文件/哈希）；文档需要「口径负责人」。→ 现在：`DOCS_CONSISTENCY_r895.md` §0；README 顶部标「历史记录（已过时）」，当前状态以 12-21 块为准。
70. **硬编码报告数字（W3-EXP-02）。** → 见 25；换 `--limit` 后正文与表矛盾。→ 教训：一切统计从运行结果算，报告模板只写结构。
71. **旧断言被改写以配合新 UI。** → r892 称「为数字刷新/新增 tab 同步了 6 个既有测试的断言」；W3-SH 修复也改了两条旧 `test_sensor_fusion_integration` 预期。→ 有的是合理行为变更，但必须显式列 diff、说明原因、不能悄悄弱化。→ 现在：报告要写「改前/改后语义」；`FIX_W3_SHADOW_r896.md` 顶部、`UI_WAVE2_r892.md` §7。
72. **只跑相关测试，不跑全量。** → 每批修只跑 43/115/231/821 passed 等；第一轮只在 23:23 跑一次全量 3585 passed，第二轮在 00:07 前也没有新全量；**终态 00:40 已补 3736 passed 全量**。→ 教训：小改可相关回归，**里程碑必须全量**；跨文件共享状态/接线/全局默认值改动尤其要全量。→ 现在：`CODE_AUDIT_r896_MASTER.md` §0 写明「tests 未逐行审，只做相关回归」；终态已用 `full_pytest_r896_round2.txt` 复验。
73. **`pytest` 整仓误收集第三方测试。** → 不带 `tests` 会收 `reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests`；ultralytics 版本缺 `IS_PYTHON_3_13`，collection 阶段 AttributeError 中断，与产品无关。→ 教训：固定 `.venv\Scripts\python.exe -m pytest tests`，并写进 README/CI。→ 现在：`CODE_AUDIT_r896_MASTER.md` §0。
74. **`PYTHONIOENCODING=utf-8` 反而让子进程 gbk 解码失败。** → `tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end` 的 `text=True` 子进程输出用 gbk 解码；设了 utf-8 全量失败，不设全绿。→ 教训：测试环境变量也是依赖；修测试要兼容，不要只设环境绕。→ 现在：总表写明「不要设该变量跑全量」；第二轮 W3-LAB 观察里 1 条 GBK flake 与此同源。
75. **「全量观察 3704 passed / 4 failed」不能只看 passed 数。** → 3 条是当时 CT-01 budget 未修、1 条 GBK flake。→ 教训：失败清单先按归因分组，修掉后重跑；不要把「大部分绿」当可交付。→ 现在：`FIX_W3_LAB_r896.md` 顶部观察；CT-01 已于 00:10 落报告；需再跑。
76. **未提交 / 旧 commit 混合。** → 21:13 HEAD 9ad232a + 大量未提交；23:30 才 d8d31e7（828 files）、3a7df0d；第二轮又在 dirty 上改。→ 教训：里程碑要 commit + 全量；dirty 上多个 agent 并行时用 SHA256 快照与独占范围保护。→ 现在：`LEAD_SESSION_r902_LOG.md` 21:13/23:30；第二轮 00:07 前未 commit，**终态 00:39 已以 2edce92 提交**（本次教训没有成为终局）。
77. **历史数据不能覆盖。** → r895 续跑 qwen 时先备份 `.bak_r895.json`；cacheguard 用新副本 `paced_gated_r834_r895.py`，旧 42 条未动。→ 教训：新跑写新文件，旧证据保留。→ 现在：`LEAD_SESSION_r902_LOG.md` 21:52；`OFFLINE_CACHEGUARD_R895.md` §0。
78. **文档里挂「正在跑」的活数字。** → qwen 42/56→47→53→56 的过程值曾同步到文档；r895 之后改为 56/56 终值。→ 教训：不要对外写进行中的数，或明确标「过程值」。→ 现在：`DOCS_CONSISTENCY_r895.md` §0 标「qwen 待跑完回填」。

### 4.5 UX / 反人性（来自 61 张实拍复审与 UI 审计）

79. **首屏被 5 层提醒占满（UX-02）。** → 1440×900 看不到上传区：本地权重缺失→三步开始→NO-GO→演示模式→推荐大模型；专家模式也一样。→ 根因：所有提醒都常驻、无折叠。→ 教训：未配置时只能留 1 个主 CTA；已配置默认折叠。→ 现在：已修（`FIX_UX_P1_r896.md`）。
80. **手机顶栏塌陷（UX-01）。** → 390/360 下面包屑一字一行、花费/模式药丸被裁、每页横向滚动。→ 根因：640 媒体查询只藏 `.crumb` 没藏 `.page-name`，药丸 `nowrap` 撑宽。→ 教训：窄屏用「删信息」而非硬挤；测 `scrollWidth <= innerWidth`。→ 现在：已修；六个 tab 实测通过。
81. **两套模型/Key 入口打架（UX-03）。** → 旧「模型设置→API Key」和新「多模型/API Key 管理」并存，推荐按钮只落到旧单模型。→ 教训：只留一条主路径 + 显示当前生效模型与来源。→ 现在：已修（UX-03 修）；新 profiles 与旧设置关系仍需 UI 继续收敛（`UI_WAVE2_r892` 已做）。
82. **点记录回页首（UX-04 = UI4-17）。** → 桌面端 `record_opened_1440.png` 与首页同哈希；`focusResult` 只在手机滚动。→ 教训：跳转后的可见结果才是「打开成功」。→ 现在：已修（桌面也 scrollIntoView 结果）。
83. **mock 文案自相矛盾（UX-05 = UI4-18）。** → 同一屏：思考块「未降级·尝试 0 次」、时间线「模型调用失败，已回退」、报告「模型调用 3 次」。→ 根因：mock 未启用、真实异常、空输出都返回 None，用同一句「失败」；`_ask_llm` 分类缺失。→ 教训：mock / 未启用 / 真失败 / 空输出要分开说；mock 的调用数标「模拟」。→ 现在：agents 侧 00:01 修（`_AnalysisLLMOutcome` 状态多类；6 passed），UI 侧 00:23 修完（`FIX_UI_ROUND2_r896.md`）；`FIX_UX05_AGENTS_r896.md`。
84. **最终判定 vs guard 自相矛盾（UX-06 = UI4-19）。** → 「最终判定：需人工复核」旁边直接打印 guard `auto_decision_allowed 是 · needs_human_review 否`，不解释哪个生效。→ 教训：UI 读 effective decision，原始字段要标「闸门前且被覆盖」。→ 现在：已修。
85. **失败还标「分析已完成」（UI4-01）。** → analysis_failed 时「分析已完成」与红色「分析未完成」并存。→ 教训：一个状态只给一个真相；错误优先。→ 现在：已修。
86. **视频把「有风险帧数」写成「需要复核」（UI4-02）。** → 口径错位。→ 教训：指标 label 与算法字段一一对应，单测断言文案。→ 现在：已修。
87. **轮询失败一次丢任务句柄（UI4-03）。** → 无法恢复/停止，可重复发起付费任务。→ 教训：失败重试要保留 id，付费动作要幂等。→ 现在：已修。
88. **选了被拒文件，旧文件还在（UI3-01）；260ms 抢跑（UI3-03）；坏 bbox 仍提交旧框（UI3-04）。** → 状态没 reset；用固定 setTimeout 等 loadSettings；校验失败只写提示不改 state。→ 教训：失效即清 state；异步用 await 不用猜时间；校验失败阻止提交。→ 现在：均修。
89. **花费药丸 6 位小数（UX-07）；评测完了还写运行中（UX-08）；名称为空红条离框很远（UX-09）；旧接入指引（UX-11）；权重黄条每个 tab 都弹（UX-12）；试剂相容性提醒与图像风险同级（UX-13）；无风险同一句说三遍（UX-14）。** → 这些都是 P2 打磨，仍存在（没有对应 FIX 报告）。→ 教训：信息密度/层级也是安全的一部分，噪声会淹掉真警告。→ 现在：未修，列在 `UX_REAUDIT_r894.md` §1、`CODE_AUDIT_r896_MASTER.md` §5。
90. **「高危实验」默认不勾的静默豁免（UI1-01）与保留天数无消费者（UI1-02）。** → 见 39；保留天数只存在 UI、记录页无删除/清空入口。→ 教训：安全相关默认值保守；设置项必须有运行时消费者。→ 现在：终态已修（UI1-01 默认保守；UI1-02 如实说明保留天数只作脚本参数并给手动命令；无自动删除 API）——`FIX_UI_ROUND2_r896.md`。

---

## 5. Swarm / teamwork 的发现

> 来源：`team_claim_audit.md`、`team_claim_audit.json`、`swarm_round651_summary.md`、`swarm_gui_review.md`、`LEAD_SESSION_r902_LOG.md`、`CODE_AUDIT_r896_MASTER.md`，以及本机 profile 的 `team-chat.json`（**只读统计，不抄正文**）。该 json 是**本机 profile 级**，不等于本项目全部历史。

### 5.1 何时开始、如何派活

- **不晚于 12-18** 已在用 swarm：`swarm_gui_review.md`、`swarm_forecast_tests.md`、`swarm_hard25_triage*.md` 等在 12-18 14:46 左右落盘。`RETRO_CHAT_DIGEST_r896.md` §3 显示 12-08/12-11 只是用 teamwork 优化，**12-18** 用户才把 `team_chat`、`[接活]/[完成]`、聊天室广播、可接活清单定为硬制度（当天 01:43「swarm it」等）。12-19 的 round651 汇总已包含 10 多条并行任务与统一回归（1356 passed）。12-19 13:52 的 `team_claim_audit` 从 **round652** 起审计接活协议。
- **协议**：read 聊天 → 自己发 `team_chat post [接活] 任务名` 才算接活（只回 lead 私聊不算）→ 独占写范围干活 → 做完发 `[完成]` + **可接活清单** → lead 验收、复验、汇总。`team_claim_audit.md` 的硬门禁明确：缺接活/缺完成/缺可接活清单任一按未交付；同一可写文件禁止多 Agent 并发写；回执 member 必须真实子 agent 名，不许署名 user/lead。
- **派活粒度**：每条都带目标、写范围、只读或可写、输出文件名、证据要求、禁止事项（不 commit、不打印 key、不改别人文件/旧数据）。例如 r896 第一波把 server 1–1500/1501–3000/3001–4500/4501–5946、ui 1–1525/1526–3050/3051–4575/4576–6098 分四段，src 按模块分 14 路；每路只写自己的 `code_audit_r896_<key>.md/.json`；第二轮再把修复按 owner 独占重派（`LEAD_SESSION_r902_LOG.md` 22:00/23:57 以后）。
- **并发/上下文**：子 agent 并发上限 16；r896 的 28 路实际按 **22 + 6** 两波（总表 §0）。22:48 崩溃后补完第三波；lead 新会话只带 `HANDOFF_r901` 继续，不再全文引旧会话（`HANDOFF_r901.md` 顶部）。
- **本次样本量**：`team-chat.json` 当前 500 条消息（12-19 至 12-21 UTC，按日 173/138/189）：**240 条接活、221 条完成、39 条其他**（约 92% 是协议播报，噪音不小）。`team_claim_audit.md` 审计窗口选中 89 条：**合规 26 / 不合规 12 / 缺接活 0 / 缺完成 12 / 缺可接活清单 12**；另有 2 条署名 `user` 的未归属消息（子 Agent 回执署名不规范）。

### 5.2 做成的

- **独立审计并行**：28 路覆盖 **≈73,800 行**快照（src 47+44 模块、server 4 段、ui 4 段），当晚出 430 条、10 条左右 P0/P1 跨文件真 bug（S4-01 任意 JSON 读、A-01 crop、test 泄漏、别名子串、VLM 自证试剂）。
- **多线并行**：同一晚并行有 UX 61 张截图复扫、qwen 续跑、risk71 真模型、debounce、cacheguard、docs D01–09；互不覆盖，产出各自报告与 pytest 原文。
- **证据归属清楚**：每条有 `code_audit_r896_*.md/.json`、每批有 `FIX_*_r896.md` + `fix_*_pytest.txt`；总表逐项列 ID、位置、状态、负责批次，出问题能回溯到文件/行。
- **父 agent 验收有做**：lead 复跑 debounce 6 passed、cacheguard 6 passed（`LEAD_SESSION_r902_LOG.md` 21:27、21:48）；最终总表列「每路清点」与「已修清单 + 测试证据」。
- **接活协议审计本身**：把「不合规」量化，指出 early 12 个漏完成/漏清单的 agent，给下一次派活提供检查点（`team_claim_audit.md` 汇总）。

### 5.3 踩的坑

- **只接活不完成 / 不回可接活清单**：早期 89 条中 12 个缺 done；之后存在 `[接活]` 但无对应 `[完成]` 的成员（审计表 `claimed_not_completed`）。→ 派活时必须把「完成=报告+测试+清单」写成验收条件；lead 要读报告文件，不只听一句成功。
- **回执署名假成 `user`**：2 条；审计专门列「未归属」。→ 子 agent 不共享人类身份；member 名要校验。
- **重复发现（4 组 P1 重复）**：`PT-01=S2-01`、`A-05=POLICY-01`、`A-06=POLICY-02`、`PIPE-03=LLM-01`；28 路互相没上下文，重复不可避免。→ lead 去重（87 个独立 P1）再派修，不要按原始 91 条机械派活，否则重复修。
- **广播噪音吃上下文**：92% 消息是接活/完成播报；这次 500 条只是 profile 当前窗口。→ 尽量用批量 read，只在需要时看；重要结论落文件；不要让每条进度都变成上下文。
- **子 agent 报告 ≠ 已合入**：r893 共享锁补丁只在副本验证，主线没 apply，导致 r895 又从零修（`DEBOUNCE_FIX_r895.md` §1）。→ 父 agent 必须在主线 grep + 重跑；只读审计和修复的写范围要分开，修复必须有 owner 确认。
- **上下文压缩/崩溃后丢上下文**：294MB 旧会话 OOM 后，UX 报告未写完（61 张截图已拍）、qwen 只到 42/56；靠 HANDOFF/子会话记录才知道。→ 重要中间产物随时落盘；新会话先读 HANDOFF + 关键报告；不要依赖旧会话全文。
- **inactive 不等于失败**：子 agent 可能只是当前没在跑；可再 `send_message` 续派，本轮同一名字（audit-ui-1 先修 UX P1，后接第二轮 UI P1）就是续用的。→ 别急着重派造成重复。
- **子 agent 无父上下文**：不写「同上」「see file」；每轮 prompt 要带目标、文件、范围、边界、验收、已有结论链接；本轮 28 路全部能独立开工就是因为 prompt 自包含（看 `LEAD_SESSION_r902_LOG.md` 的派工表）。→ 给子 agent 的 prompt 就是交接文档。
- **文件冲突**：同一时间多 agent 改 `app/server.py`/`ui/index.html` 的风险，r892 靠「独占改动面」避开；第二轮更严格地「本轮不动 ui / 别人在改 server」。→ 写范围表 + owner 独占是必要，不是官僚。
- **「相关测试全绿」被当「全量绿」**：各子线只有相关 pytest；第一轮只有 lead 在 23:23 跑全量；第二轮在 00:07 前也没有新全量（终态 00:40 才补 3736 passed）。→ 把关门权收在 lead；子 agent 交的只是局部证据。
- **子 agent 的完整回归数字会变**：audit-w3-lab 报「全量观察 3704 passed/4 failed」时，CT-01 还在修、一条是 GBK flake。→ 子 agent 的观察不是最终；父 agent 要重跑、归因、再报。
- **只读审计被误当修复**：审计线不该改源码；总表明确「每路只写自己的报告，未改源码」。→ 只读与修复必须分两波/两种 agent，报告里写清。

**最少够用的 swarm 纪律**：完整 prompt（目标/文件/写范围/禁止项）→ 独占 owner → 先接活 → 新测试先红 → 写报告 + pytest 原文 → [完成] + 可接活 → lead 去重 + 主线验证 + 全量。做不到最后一步，前面做得再多也不算完成。

---

## 6. 当前状态与未完成

> **终态**（用户 00:46 更新，已核对 git 与 pytest 原文）：分支 **1221night**，HEAD **commit 2edce92**（00:39:18，`r896 round2: fix all remaining P1s (91/91 IDs, 87/87 unique); tests 3736 passed`）；全量 **3736 passed, 2 skipped, 2 xfailed in 125.78s**（`full_pytest_r896_round2.txt`，00:38 落盘）。**00:07 的中间快照（首轮 52 P1、第二轮 33+1）只作过程，不再当结论。**

### 6.1 数量表（原始计数，P1 含重复）

| 类别 | 总数 | 终态 | 备注 |
|---|---:|---|---|
| r896 P0 | 5 | **5/5 已修**（S4-01、A-01、W3-EXP-01、W3-LAB-01、W3-LAB-02） | `CODE_AUDIT_r896_MASTER.md` §1 |
| r896 P1 | 91 个 ID（4 组重复 → 87 个独立） | **91/91 IDs、去重 87/87 已修** | 总表已更新为「已修 91 / 在修 0 / 未开工 0」 |
| r896 P2 | 334 | **仅少量随 P1 批次顺手修**（如 PIPE-04/05/06、VID-02/04/06、S4-03、S3-03、PREFS-03/06/07 等） | **绝大多数 P2 未逐条修**；`CODE_AUDIT_r896_MASTER.md` §2 |
| UX 复审 | 14（P1 6 / P2 8） | **P1 6/6 已修**（含 UX-05/UI4-18：agents 根因 00:01 + UI 侧 00:23） | **8 个 P2 仍未修**（UX-07..14）；`FIX_*` 无对应条目 |
| 全量回归 | — | **3736 passed, 2 skipped, 2 xfailed in 125.78s**（00:40 左右；`full_pytest_r896_round2.txt`） | 第一轮 3585 passed 只是过程里程碑 |

**P2 的后续**：00:40 之后另起 P2 分诊多路（`P2_TRIAGE_r896.md`，01:38 落盘；随后陆续出现 `P2_FIX_audit-*`）；**本表 P2「仅少量顺带修」是 00:40 快照**，之后的 P2 状态以 `P2_TRIAGE_r896.md` / `P2_FIX_audit-*_r896.md` 为准（例如 W3-EXP-06..12、A-08/A-10/A-11 已有 01:xx 的修复报告）。P0/P1 终态不受影响。

**03:07 补记（PF-03 升级）**：`FIX_PF03_FINAL_r896.md` 显示用户改口后已落地 **Windows DPAPI（CurrentUser）静态加密**：profile 主文件、旧 profile 明文、旧 llm_config 明文首读自动迁移，`.bak` 不存明文，损坏/跨用户密文当空 Key；新增 `src/secret_store_r896.py`，最小改 `src/model_profiles_r888.py`、`src/llm.py`；15 新回归、14 文件 277 passed。**它取代 00:40 的「主文件明文保留」结论**（旧 `FIX_PF03_r896.md` 已追加指针）；仍未改 server/ui，未 commit。

**07:31 补记（UI1-02 后续）**：`FIX_UI102_RETENTION_FINAL_r896.md` 显示 00:40 时只做「如实说明 + 手动命令」的 UI1-02 已升级为真实保留期清理：新增 `scripts/retention_cleanup_r896.py`；`preferences.retention_auto` 默认 false；server 启动+周期 daemon（`SAFETY_RETENTION_INTERVAL_S` 默认 3600s，测试可调）+ `/api/retention/status|preview|run(confirm:true)`；analyze active/teardown 保护；保护 events/ledger/active/git/未知/共享 upload，DB 坏 fail-closed，删除先原子改名到 trash；state+audit 写 reports/logs。新测 8 passed、相关 25 文件 415 passed。**只 tmp 测试、未真实 apply；未 commit**；边界：只清有 report 的旧 sessions+对应 uploads，孤儿 uploads/其它实验目录不清；进程内 daemon，无跨进程锁。P0/P1 与 3736 passed 终态不变（该轮之后改动不在 00:40 终态内）。

**08:00 补记（监控流）**：`REAL_RTSP_E2E_r896.md` 用本机 MediaMTX + ffmpeg 造 RTSP 流，`probe` 得 160x120/H264/5fps，`grab_frames(n=3)` 得 3 帧（t=1.0/2.0/3.0），`/api/stream/start`（mock:true）3 帧全 `simulated` 无 error、JPEG 200。**这是本机 RTSP server 协议实测，不是真摄像头**；`progress.fps=0.506`、`meets_1fps=false`（elapsed 5.93s 含建连/启动开销；帧时间戳间隔 1s，墙钟口径未改）；stop 在 0.26s 内变 `stopped/phase=done/error=已取消采集`、frames=[]。新测 1 passed（25.49s）；未改 src/server/ui、未 commit。

**提交链（终态）**：`d8d31e7`（828 files）→ `3a7df0d` 是 **23:25 在 `1218noon` 上**的两笔；`1221night` 于 **23:56:27** 从 HEAD 创建（用户 23:55:53 后），所以包含这两笔；**`2edce92`（00:39:18）在 `1221night` 上**，收尾第二轮（commit 信息写明 91/91 IDs、87/87 unique、tests 3736 passed）。`git status` 仍有未跟踪/未提交的复盘与材料文件（**工作区不是 clean**），但第二轮修复本身已经 commit。此前「第二轮未 commit / 未全量」均为中间态，已被本条取代。

### 6.2 还没完成 / 不可验收的事（与「P1 清零」不矛盾）

- **没有独立测试集**：bbox 与 risk 同一卡点；无人工确认 gold、无未用池；GT v2 仍是 AI 共识；fresh60/60b 无 gold 且已用；r785 回溯。任何「达标」都不可 claim（`METRICS_WEAK_r894.md` §3；`GOALS_r879.md` §0）。
- **硬线未达**：bbox .3984（距 90% 差 50.2pp）；风险 6.45% 但 CI 上限 20.7%；吞吐 w24 in-stream 1.000、含尾 .817、p95 14.86s/max 27.10s（平均贴线、尾部无余量）。证据链硬线**未全收口**：r900 evidence-audit 自跑 19 passed / 3 xfailed，EA-10 后已修、EA-08/09 未收口，修复后同口径复跑未见落盘（全量另有 2 个旧 xfailed，不能与之混为一谈）；**P1 清零不等于四条硬线达标**（`METRICS_WEAK_r894.md` R1/T1/T2/§3.5；`GOALS_r879.md` §0）。
- **功能边界仍在**：视频结果不进「分析记录」；监控流未连真摄像头（08:00 只有本机 MediaMTX/ffmpeg 的 RTSP 协议 e2e；见 §6.1 补记）；webhook 已接但只在测试内验（无真实外部通道）；feedback_tuning 默认 off、只读 preview / 待确认 draft、不自动应用（UI 已接）；model_roles 只接 `review.secondary` shadow；accuracy_estimator 真实 n=0；事件级评测不可用；cancel/timeout 的 UI 入口仍是 P2；`RiskLedger/IncidentService` 零生产调用（`CODE_AUDIT_r896_MASTER.md` §4、`LEAD_SESSION_r902_LOG.md` 待办）。
- **安全边界**：r896 是静态审查 + 子 agent 最小复现，**不是独立安全认证**；S4-01 等修复有回归仍不等于全站安全。PF-03：00:40 时是「主文件明文按用户接受保留 + DACL/.bak 收紧」（`FIX_PF03_r896.md`）；**03:07 用户改口后升级为 Windows DPAPI（CurrentUser）磁盘静态加密 + 旧明文自动迁移**，`.bak` 不落明文、损坏密文当空 Key（`FIX_PF03_FINAL_r896.md`；15 新回归、277 passed）；**以 FINAL 为准**。报告注明 server 写路径有「先明文、随后自动加密」的极端崩溃窗口（未改 server/ui）。
- **数据发布**：benchmark56 许可 15 条待回源、`external_release_ready=false`；仓库转 private 是用户侧待办，报告里未见完成确认（`LEAD_SESSION_r902_LOG.md` 待办；`METRICS_WEAK_r894.md` §3.4）。
- **P2 未清**：r896 P2 334 条绝大多数仍未逐条修；UX 8 条 P2 仍未修。说「P1 全修」时不要顺带说成「全部 430 条都修完」。
### 6.3 不建议继续做的

- **在 in-sample 上继续刷 bbox/risk 准确率**：用户已说「准确率先不追求」；且没有独立 GT 时，继续调只会过拟合。先弄新未用 test + 人工 gold（`METRICS_WEAK_r894.md` §4）。
- **继续投本地 qwen3-vl:8b / 更多小模型**：56 张 .0782、dense4 .0042；报告明确「不建议投入」（`GOALS_r879.md` A3；`local_big/REPORT.md` §10）。
- **围绕旧尺数字做展示/汇报**：.4674/.4852/.8451 只到 in-sample；旧 GT 已作废，不应再当卖点。
- **退回「明文 Key 用户接受」的旧方案**：用户后来改口（`FIX_PF03_FINAL_r896.md` 顶部），03:07 已落地 Windows DPAPI 静态加密 + 旧明文自动迁移、`.bak` 不再落明文；不要再退回明文，也不要把这件事说成「已独立安全认证」（未改 server，写路径极端崩溃窗口仍在报告里注明）。
- **只在当前已有来源之间加票/融合/重排来解 bbox**：oracle 66.08% 是覆盖上限；当前 6/10 源的并集仍不足 90。但这只能说明**现有来源上**加票/重排不够，**不能推出永远到不了 90**——要提高需更准的新来源、人工框或小目标方法（`METRICS_WEAK_r894.md` B3；`RETRO_FINAL_REVIEW_KIMI_r896.md` 第 4 项）。
- **追求「每帧 1 秒内」的 VLM 实时**：平均 1FPS 已是贴线；p95 14.86s 是结构性长尾；超时→人审/短输出更现实（`METRICS_WEAK_r894.md` T2）。

---

## 7. 证据索引与读法

- **先读**：`CODE_AUDIT_r896_MASTER.md`（审计总表，终态已更新 91/91）、`LEAD_SESSION_r902_LOG.md`（当晚流水）、`HANDOFF_r901.md`（崩溃交接与对外权威数字）、`GOALS_r879.md`（四条硬线/现状）、`METRICS_WEAK_r894.md`（口径体检）。
- **审计明细**：`code_audit_r896_*.md/.json` 28 份；P0 三份修复 `SECURITY_FIX_S4-01_r896.md`、`FIX_A_AGENTS_r896.md`、`FIX_W3_EXP_r896.md`、`FIX_W3_LAB_P0_r896.md`。
- **第一轮修复**：`FIX_MODEL/PROFILES/FEEDBACK/RULES/REVIEW/PIPELINE/RUNTIME/LLM/VIDEO/SERVER/UI_LOGIC/PREFS/FUSION/UX_P1_*_r896.md` 等 + 对应 `fix_*_r896_pytest.txt`。
- **第二轮修复（23:30–00:40）**：`FIX_W3_BRIDGE_r896.md`、`FIX_EV09_r896.md`、`FIX_W3_MISC_r896.md`、`FIX_W3_SHADOW_r896.md`、`FIX_UX05_AGENTS_r896.md`、`FIX_PREFS01_r896.md`、`FIX_MR01_r896.md`、`FIX_W3_EVAL_r896.md`、`FIX_W3_LAB_r896.md`、`FIX_CT01_r896.md`；收尾：`FIX_FB09_BACKEND_r896.md`、`FIX_PF03_r896.md`、`FIX_UI_ROUND2_r896.md`、`FIX_UI_FINAL_r896.md`。
- **指标口径**：`METRICS_WEAK_r894.md` §0–§3；`bbox_methods_r871/gt_repair/gt_v2_r871.md` §0/§3；`vlm_bench_r865/local_big/REPORT.md` §10；`risk71_real_r895.md` §0；`risk71_real_r895_api_rerun.json`；`DOCS_CONSISTENCY_r895.md` §0。
- **视频/流/UX**：`VIDEO_ANALYSIS_r876.md`、`STREAM_INGEST_r876.md`、`STREAM_INGEST` 的 SSRF 见 `FIX_VIDEO_r896.md`；`UX_REAUDIT_r894.md` §1（14 条表）、§2（方法论局限）、`ux_reaudit_r894_findings.json`；`UI_WAVE2_r892.md` §7、`PROFILES_WIRING_r893.md` §0。
- **Swarm**：`team_claim_audit.md`（89 条审计）、`swarm_round651_summary.md`（任务/边界/可接活清单）、`swarm_gui_review.md`（只读审查）、`team-chat.json`（只读统计 500 条：240/221/39）。
- **原始测试**：**`full_pytest_r896_round2.txt`（3736 passed, 2 skipped, 2 xfailed in 125.78s，终态）**、`full_pytest_r896.txt`（3585 passed，第一轮）、每批 `fix_*_pytest.txt`；命令固定 `.venv\Scripts\python.exe -m pytest tests -q --tb=short`。
- **提交/分支**：`1221night` HEAD **`2edce92`**（00:39:18）；`d8d31e7`→`3a7df0d` 是 23:25 在 `1218noon` 上的前两步，`1221night` 23:56:27 创建后包含它们（`git log`/`git show -s`；`RETRO_CHAT_DIGEST_r896.md` §5.2）。
- **读法提醒**：① 每个数字带 n、GT 版本、是否 in-sample；② 「已修」= 有对应 FIX 报告 + 相关 pytest，**终态已由全量 3736 passed 复验**；③ 「报告口径/当时状态」≠ 最终验收，P1 清零 ≠ 硬线达标；④ **终态以 2edce92 + `full_pytest_r896_round2.txt` 为准**，00:07 中间快照只作过程。

> 本报告为只读复盘；本文作者未改产品代码、未 commit、未删除任何历史材料。隐私敏感项（API key、token、cookie、学号、真实姓名、本机用户名、内网地址）均未写入。

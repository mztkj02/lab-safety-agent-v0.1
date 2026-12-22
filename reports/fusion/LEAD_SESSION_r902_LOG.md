# LEAD 会话 r902 日志（2026-12-21 21:13 起）

> 用户指令：继续加油；继承上个会话的关键信息；**这个会话的数据先留着、不要删，之后做总结的时候要用**。
> 上一个会话 e30f7eec 因上下文过大 renderer OOM 已归档保留（未删）。本会话从 HANDOFF_r901.md 接手，不再引旧会话全文。
> 纪律：所有历史报告 / 截图 / 数据 / 旧会话全保留；只增不删。

## 21:13 接手状态
- 读取 `reports/fusion/HANDOFF_r901.md`、`TASKLIST_r891.md`、`GOALS_r879.md`、`qa/METRICS_WEAK_r894.md`。
- 无 running 子智能体；7 个常驻定时会话仍在（21:55 bbox-detect、22:05 flow、22:15 risk、22:25 fp、22:35 data、22:45 throughput、22:55 evidence）。
- Git HEAD = 9ad232a，工作区有大量未提交改动（第二次 commit 还没做）。
- 建 goal：goal-6101f6bd-f2f2-4023-83df-7d453d3380b3（max rounds 60）。

## 21:20 第一批派工（全部 provider=commandcode, model=deepseek/deepseek-v4.1-flash）
| 名字 | 任务 | 写范围 |
| --- | --- | --- |
| ux-reaudit-r894 | 读完 61 张 `ux_reaudit_r894_shots` 截图 → 补写缺失的 `UX_REAUDIT_r894.md` + `ux_reaudit_r894_findings.json` | 只写 qa/ 两个新文件 |
| qwen3vl-56-resume | 本地 qwen3-vl:8b 42/56 续跑剩 14 张 → AP50/TP/preds → ollama stop → 更新 REPORT | vlm_bench_r865/local_big、bbox_detect/STATUS |
| debounce-fix-r895 | 修 T4 告警防抖三 bug（跨上传共用 camera、并发丢 streak、缓存/合并帧计 streak）+ 回归测试 | src/mainpath_wiring_r884.py、app/server.py、tests/ |
| docs-consistency-r895 | r883 D 类旧数字/旧声明清理（只改文档） | README/docs/SOFTWARE_README/GOALS 等 md |

## 21:27 第一批结果
- ✅ **debounce-fix-r895 完成**：3 处已修（未传 camera_id 上传 → `upload:<report_id>` 独立 scope；模块级按 state.json 共享锁；observe 加 content_hash/independent，同帧/缓存/合并帧不涨 streak；server SHA-256 透传）。新增 `tests/test_debounce_r895.py` 6 条；40 passed / 相邻 109 passed。报告 `qa/DEBOUNCE_FIX_r895.md`。lead 复跑 6 passed in 0.71s。
  未解决：离线 MainpathOrchestrator / ShadowRiskOrchestrator 的 neardup_coalesce 计数；锁仅进程内；在线无缓存层（independent=False 仅单测）。
- 🔄 ux-reaudit-r894 / qwen3vl-56-resume（已 47/56）/ docs-consistency-r895 仍在跑（21:26）。
- 21:28 新派 **risk71-real-r895**：真模型全量跑 71 张风险基准（只写报告/qc，不改代码）。
- ✅ **docs-consistency-r895 完成（21:29）**：r883 D01–D09 9/9 已改，7 份 md（README、SOFTWARE_README_r855、MODEL_ACCESS_r873、UX_CONTENT_r875、OPS_r875、GOALS_r879、RESIDENT_OPTIMIZER_r802_HANDOFF）；报告 `qa/DOCS_CONSISTENCY_r895.md`。注意：文档中 qwen「42/56 续跑中」待跑完回填；未复跑全量 pytest（文档不写死当前总数）。
- 21:29 仍跑：ux-reaudit-r894、qwen3vl-56-resume（48/56）、risk71-real-r895。
- ✅ **risk71-real-r895 完成（21:40）**：真模型 glm-4v-flash（.env 当前生效；CommandCode 无 key、未用 Kimi、无 mock）全 71 张，w=12，默认 RISK_PROMPT：
  - 主运行 A（直接引擎，逐条明细 `risk71_real_r895.json`）：漏报 5/31=**16.13%**、阴性 auto FP 25/40=**62.50%**、parse 71/71、p50 4.348s / p95 16.491s / max 54.396s、wall 54.41s、tokens 91,214。
  - API 复跑 B（隔离副本）：7/31=22.58%、FP 27/40=67.5% → 同模型同 prompt 采样波动；`make_benchmark_llm_call` **丢 usage（tokens=0）** 待修。
  - 报告 `qa/risk71_real_r895.md`。口径：r785 回溯非验收。旧文档 38.7%/80% 是 r865 长 prompt 口径，不可混比。
- 21:40 新派 **offline-cacheguard-r895**：把 r871 的 evidence_reused neutral 防抖补丁落进 src/mainpath_orchestrator_r788.py（r834 重放 7 次触发→0、alerts 6→0 的原型）+ 测试；补 r834 复用帧标注（新副本，不覆盖旧）。
- 仍跑：ux-reaudit-r894（21:40 尚无报告）、qwen3vl-56-resume（53/56）、offline-cacheguard-r895。
- ✅ **offline-cacheguard-r895 完成（21:48）**：`evidence_reused` neutral 语义落进 `src/mainpath_orchestrator_r788.py` + 同款修 `src/autonomous_risk_orchestrator.py`；新增 `tests/test_orchestrator_cacheguard_r895.py` 6 条；相关 62 passed in 1.56s（lead 复跑 6 passed in 0.19s）。r834 90 帧真重放：alert_triggered **7→0**、去重 alerts **6→0**；非复用 63 帧 route/streak 全同。报告 `qa/OFFLINE_CACHEGUARD_R895.md`；gate 新副本 `throughput/paced_gated_r834_r895.py`。未 commit。
  注意：record_hash 因新增审计字段 0/90 与旧存盘相同（预期）；r835 未重放。
- ✅ **qwen3vl-56-resume 完成（21:52）**：42→**56/56**（续跑剩 14 张，14/14 JSON；wall 32m04s；旧 42 条未动，备份 .bak_r895.json）。总 368 框。GT v2 主口径 **AP50 0.0782**（TP 115 / GT 852，recall 13.50%，precision 31.25%，32/56 有 TP；dense4 .0042；clean52 .2316）。旧 GT v1 对照 AP50 .1486（TP 112 / 439）。parse 98.21%（json54、regex1、empty1 commons_245）。已 `ollama stop qwen3-vl:8b`（模型仍在）。REPORT.md §10 追加，旧数字保留；STATUS.md 已更。
- UX 进度（21:48 广播）：61 张已全部读完并对照当前 ui/index.html，正收尾写报告（lead 查子会话记录确认它在写）。
- ✅ UX 报告落盘 21:57–21:58：`qa/UX_REAUDIT_r894.md` + `ux_reaudit_r894_findings.json`。**P0=0，P1=6，P2=8**。P1：UX-01 手机顶栏塌；UX-02 首屏被5层提醒占满看不到上传；UX-03 两套模型配置入口打架；UX-04 打开分析记录滚回页首看不到结果；UX-05 mock 思考块与时间线/报告矛盾；UX-06 最终判定 vs guard 自相矛盾。待修。

## 21:57 用户改向（重要）
- 用户：「那些准确率就先不追求了吧，现在加上Kimi有百分之八十几也还行……你就逐行逐行代码地查看看吧，看看有没有什么bug，有没有什么不人道的设计，有没有什么应该有但是没有的功能」
- 已 update_goal revision 2：停止追准确率指标（84.51% 只是 pilot15 in-sample 探索，不当对外验收），主线改为**逐行代码审查 → 找 bug/反人性设计/缺失功能 → 修高优先级**。
- 22:00 起派 **15 路代码审查审计**（provider commandcode / deepseek/deepseek-v4.1-flash，全部只读、只写各自 qa/code_audit_r896_<key>.md+.json）：
  - server.py 4 段：1–1500 / 1501–3000 / 3001–4500 / 4501–5946（audit-server-1..4）
  - ui/index.html 4 段：1–1525 / 1526–3050 / 3051–4575 / 4576–6098（audit-ui-1..4）
  - src：llm+dispatcher_llm+prompt_templates（audit-llm）；pipeline+mainpath_wiring+mainpath_orchestrator+risk_judge（audit-pipeline）；agents+risk_policy_gate（audit-agents）；risk_rules+risk_policy_profile（audit-rules）；model_dispatcher+model_roles（audit-model）；job_runtime+streaming（audit-runtime）；feedback_tuning+self_evolution（audit-feedback）。
  - 报告命名 `reports/fusion/qa/code_audit_r896_{server1..4,ui1..4,llm,pipeline,agents,rules,model,runtime,feedback}.md` + 同名 .json。
  - 第一波没覆盖的 src（model_profiles_r888、model_gateway、video*/stream_ingest、report_pdf、accuracy_estimator、model_benchmark、risk_benchmark、cost/prefs/notifier、autonomous_risk_orchestrator、second_opinion_review、human_review_loop 及小模块）留第二波。
- 当天更早已完成：debounce 在线修复、离线 cacheguard 修复、risk71 全量、qwen3-vl 56 全量、D 类文档清理（详见上文）。

## 22:10–22:20 审计结果陆续回来
- 已收到：server1（P0=0,P1=0,P2=7）、server2（0/1/12）、server4（**P0=1**,P1=1,P2=9）、model（0/2/15）、ui2（0/1/10）、ui3、ui4、等。
- **🔴 P0 S4-01（server4）**：`GET /api/analysis_records/<path:record_id>` 把 record_id 当路径 → `load_analysis_record` 的 `.json` 绝对路径分支可读任意本机 JSON（实测项目外 marker 200；`configs/llm_profiles.json`/`llm_config.json` 有 api_key 字段）。**22:23 已派 fix-s4-01-path-traversal 修+回归测试**（改 src/report_pdf_r875.py + app/server.py + 新 tests）。
- P1 已知：S2-01 新建同名提示词模板静默覆盖旧正文；S4-02 benchmark usage 丢失（tokens=0，ledger 把估算当真实 token，cost_recorded=True）；MD-01 local_only 只信 kind 不校验 host（远端地址被当本机端点收图）；MR-01 model_roles 整套角色/预算治理未接运行时；UI2-01 值班总览「需关注告警」用筛选后事件数组计数可误显示 0；UX 6 个 P1（见上）。
- 还跑着：server3、ui1、ui3、llm、pipeline、agents、rules、runtime、feedback、profiles、video、bench、review、fusion（14?）+ fix。
- 待办：第二波 src 补漏（twin/fusion 已派、bench、review 已派；剩 preferences/notifier/stream? 已派 video、其余小模块 ~37k 行里还多）、汇总审计报告、按 P0→P1 派修、全量 pytest、commit。

## 待办（下一步）
- UX 报告出来后：按 P0/P1 派实现 → 真浏览器复验。
- 其余缺口：视频不进分析记录；risk71 真模型大 n 未跑；监控流未连真 RTSP；告警 webhook/升级/ack 未接；feedback_tuning UI 未接；预算门未接进评测运行器；多模型档案未进 benchmark UI。
- 收尾：全量 pytest → 第二次 commit → 更新 TASKLIST/README 最终状态；GitHub 转 private（用户侧）。
- 用户要的总结素材：本文件 + HANDOFF_r901 + reports/fusion/qa 全部 + 旧会话归档；**不要删**。

## 22:10–23:17 审计收尾（r896）
- 第一波 22 路（server 4、ui 4、src 14）+ 第三波补漏 6 路（w3_exp / w3_shadow / w3_lab / w3_eval / w3_bridge / w3_misc）全部回报；**覆盖 src/server/ui 全量约 73,800 行快照**（tests 未逐行）。
- **总表：reports/fusion/qa/CODE_AUDIT_r896_MASTER.md**。原始 430 条：P0=5、P1=91、P2=334；P1 有 4 组重复，去重约 87 个独立 P1；另有 UX 复审 14 条（6 P1 / 8 P2）。
- **5 个 P0 已全部修**：S4-01 任意 JSON 读取；A-01 crop 复检清空已确认 ppe_missing；W3-EXP-01 test 样本泄漏进 experience；W3-LAB-01 中文别名子串误命中；W3-LAB-02 VLM 自报+瓶字+库存=确认试剂。
- 已修 P1：A-02..06、RULES-01/02、POLICY-01/02、MD-01、PF-01/02、FB-01..03、S3-01/02、S4-02、ORCH-01、SO-01、PIPE-02、TW-01/02、TR-01、LLM-01..04、PT-01、RT-01..03、ST-01、VID-01、PREFS-02、EV-01/04、UI2-01、UI3-01/03/04、UI4-01/02/03/17/19、W3-EXP-02..05、W3-LAB-? (仅 01/02)……外加 UX-01/02/03（5/6 UX P1 已修，剩 UX-05=UI4-18）。
- 未开工 P1（39 个 ID 原始计数）：W3-SH-01..06、W3-LAB-03..10、W3-MISC-01..04、W3-EV-01..10、W3-BR-01、CT-01、FB-09、MR-01、PF-03、PIPE-01、PREFS-01、UI1-01/02、UI4-18、EV-09 等（总表可查）。
- 22:48 DSH 崩了一次，用户把「工科导论」会话归档；恢复后把中断的 server/video/UI/第三波补完（数据未删）。updated goal revision 3 rearmed。
- 进行中：全量 pytest（后台 job pwsh-b20dcbad799e4212 → `full_pytest_r896.txt`）；通过后更新 TASKLIST/README/commit。

## 最终交付索引（给之后的总结）
- `CODE_AUDIT_r896_MASTER.md`：总表（P0/P1 + 状态 + 每路清点 + 测试证据）。
- `code_audit_r896_*.md/.json` 28 份：逐行审计明细。
- `FIX_*_r896.md` + `fix_*_r896_pytest.txt`：每批修复及原始回归。
- `UX_REAUDIT_r894.md`、`ux_reaudit_r894_findings.json`：61 张截图复扫。
- 之前（同晚）：debounce、offline cacheguard、risk71 全量、qwen3-vl 56 全量、docs D01–09。
- 旧会话归档保留（用户已归档「工科导论」）；**不要删**。

## 23:20–23:30 收尾
- ✅ **全量回归通过**：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **3585 passed, 2 skipped, 2 xfailed in 135.23s (exit 0)**；原始输出 `reports/fusion/qa/full_pytest_r896.txt`。
  - 坑1：整仓 `pytest` 会误收 `reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests` 的第三方测试，因 ultralytics 版本缺 `IS_PYTHON_3_13` 在 collection 阶段中断——与产品代码无关，必须跑 `pytest tests`。
  - 坑2：设 `PYTHONIOENCODING=utf-8` 跑全量会让 `tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end`（子进程 text=True 用 gbk 解码）失败；不设该变量全绿。
- ✅ **commit `d8d31e7`**：`r896: line-by-line audit (28 routes) + P0/P1 fixes; tests 3585 passed`（828 files；代码+测试+文档+qa 报告；未 push；3GB 模型/数据未入库仍在工作区）。
- 最终交付：`CODE_AUDIT_r896_MASTER.md`（总表）+ 28 份 code_audit + 24 份 FIX/报告/原始 pytest + `UX_REAUDIT_r894.md`。所有旧数据/旧会话保留未删。
- 尚未修（未开工 P1 等）：W3-SH-01..06、W3-LAB-03..10、W3-MISC-01..04、W3-EV-01..10、W3-BR-01、CT-01 预算门、FB-09 feedback_tuning 未接线、MR-01 model_roles 未接线、PF-03 明文 Key（用户接受的设计）、PIPE-01 上传独立 scope 后 UI 多帧告警不可达（设计权衡）、PREFS-01 webhook 未接线、UI1-01/02、UI4-18/UX-05 mock 文案矛盾、EV-09。详见总表。

## 23:50–00:40 第二轮：把剩余 39 个 P1 修完；分支 1221night
- 用户 23:50「继续修把」→ 逐条派发；用户 23:56 指示「都修完先汇报，然后提交到新分支 1221night」→ `git switch -c 1221night`。
- 已修（39 个 P1 ID）：W3-EV-01..10、W3-LAB-03..10、W3-MISC-01..04、W3-SH-01..06、W3-BR-01、CT-01、EV-09、MR-01、PREFS-01、UX-05/UI4-18、FB-09、PF-03、UI1-01/02、PIPE-01。
- 结果：**P0 5/5、P1 91/91 个原始 ID（去重 87/87）、UX P1 6/6 已修**；P2 334 条只有少量顺手修复。
- ✅ **第二轮后全量 pytest**：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **3736 passed, 2 skipped, 2 xfailed in 125.78s (exit 0)**；原始输出 `reports/fusion/qa/full_pytest_r896_round2.txt`。不要设 `PYTHONIOENCODING=utf-8`。
- ✅ **commit `2edce92`** on **1221night**：`r896 round2: fix all remaining P1s (91/91 IDs, 87/87 unique); tests 3736 passed`（105 files，+11538/-543）。
- 残余/边界（要如实说）：CT-01 并发 overshoot ≤ workers−1、未知价首请求后才 fail-closed、不含 video/stream/pilot；MR-01 只接 review.secondary 的 shadow，perception.primary 未接、独立性 false；PF-03 主文件明文与旧 llm_config 保留（用户接受）、只修 ACL 和 .bak；UI1-02 仅改文案+可复制手动清理命令（未做自动删除 API）；PIPE-01 只在 UI 加可选 camera_id（默认空不变，真实摄像头会话未验）；FB-09 UI 用 Node 桩验证，未起 Flask 真往返；UI4-18 后端 outcome 已修、旧报告/PDF 未回填。
- 复盘材料（只读，未作为验收）：`RETRO_PROCESS_r896.md`（全流程/系统流程/90 坑/swarm 发现）、`RETRO_TOKENS_r896.md`（00:14 快照：881 会话、15.04B tokens、8 provider/22 组合、97.5% cacheRead）、`RETRO_MODELS_r896.md`（模型与独立测试集问题）、`RETRO_CHAT_DIGEST_r896.md`（已完成）。
- 全量后还有：生成「开发全流程 + 踩坑 + 模型/token + 独立测试集 + 系统流程 + swarm」汇总 md + 进步图；**不要删旧数据/旧会话**。

## 00:42–01:10 多路并行复盘 → 比较 → 最终文档
- 用户要求：全流程事无巨细、包括弯路；开几路并行写、再比较补充；可以叫 Kimi 也写一份；token 既要总账也要按模型分账；图出进步。
- 生产了 4 份底稿（PROCESS/CHAT_DIGEST/MODELS/TOKENS）+ 13 份并行草稿（A 编年史/B 系统/C 坑与指标/D swarm账/E Kimi 外部/G 死路/H 430条/I 数据账/J QA/K UX/L 安全/M 路线图/N 摘要）+ 独立比较稿 + 进步图。文案全部脱敏（不含 key/cookie/学号/姓名/用户名/内网地址）。
- **最终主文档**：`reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md` — **198,455 字符 / 2,277 行 / 汉字 47,904**（sha256 `815fa3c0…9a67e`），封面+口径+目录+一页摘要+1–14 章+附录 A（430条全文）/B（术语/复现）。合稿统一终态：**1221night / 2edce92；3736 passed,2 skipped,2 xfailed；P0 5/5、P1 91/91 IDs(独立87/87)、UX P1 6/6；P2 334 只少量顺带修；约 62% NO-GO，无独立测试集**。
- 比较关键裁决：项目起点 10-25 20:09:39（10-16 只是 v0.2 文档）；12-18 17:55 大需求聊天不存在→多 Key原文 12-21 17:58:01；补回 12-20；1221night 23:56:27 才创建（d8d31e7/3a7df0d 在 1218noon），2edce92 是 1221night 上的第二轮修复 commit；CORE7=7 类；oracle 66.08% 是并集覆盖不是 AP；1.000 是流内 FPS、含尾 .817；视频/监控流走独立旁路，不进 wire_analysis/records/events；17,679 条 assistant 消息含 17,678 有 usage。
- Token：总 **15,037,564,742** = input 322,424,091 + cacheRead 14,666,997,382 + output 48,143,269；881 会话/59,736 有 usage；8 provider/22 组合全表在终稿 §8.2（每模型 input/cacheRead/output/total 都有）；cacheRead 97.54%；整会话主口径含起点前 81 条=29,066,038，扣除口径 15,008,498,704；不是账单、不含 API 评测/CLI 直调。
- 进步图：`RETRO_PROGRESS_r896.png`（2000×1400，四面板：每日 token/模型占比/审计收口/测试里程碑 1356→3585→3736 passed；图注明确非验收）；数据 `RETRO_PROGRESS_data_r896.json`，说明 `RETRO_PROGRESS_r896.md`。
- 比较稿：`RETRO_COMPARE_r896.md`（矩阵/22条裁决K01–K22/独家/待核）；所有草稿保留（`RETRO_DRAFT_*.md`）。
- 注：总 token 里最大单个旧主会话贡献 7.17B=47.67%（跨阶段老会话，含非项目聊天），不能当纯项目成本；全量日志 00:14 快照，不可与后续时点相加。**不声称验收、不删旧数据**。


## 01:37–04:00 P2 清零与残余修复（v2.0 增补）

- 用户 01:37 要求「先把这些还没修的都修完……我要一个能用的不是能运行的 bug」。生成 `P2_TRIAGE_r896` 分派 334 条；各线 `p2_status`/`P2_FIX`/`p2_tests`；跨线 handoff 逐轮接。
- 终账：原 334 条 **305 fixed / 21 already_fixed / 8 wontfix / 0 handoff / 0 missing**（`P2_CLOSURE_LEDGER_r896.md/.json`）。8 wontfix 是经复核的既定契约/非缺陷，有既有测试锁定（详见 ledger）。
- 最后 5 handoff 收口：PREFS-04 告警升级/值班确认与 JSON 持久化、PREFS-10 Incident/RiskLedger 生产 producer+API+UI、PT-04 模板 pipeline/server/UI 全链、PF-06 orchestrator 档案反馈 draft、POLICY-03 8/41 真实参数接线 + 33 shadow-only 明确。
- 其他收尾：LLM-10 安全回退漏洞；SO-03 shadow e2e；PREFS-14 model_policy；LLM-07 usage；PF-03 DPAPI+写盘前加密；CT-01 reserve→settle 接 server 主路径（video/stream 不入成本门）；证据链 EA-05/06/08×2/09 修绿 + r870 旧 xfail 清掉（133 passed, 0 xfailed），`/api/alerts` 接告警绑定校验；FB-09 真 Flask 往返；PIPE-01 camera_id Flask 主链集成；MR-01 primary 不可伪装 shadow；UI1-02 retention 自动清理与 UI4-18 旧报告/PDF 回填仍未做（边界）。
- 最终全量：`.venv\Scripts\python.exe -m pytest tests -q --tb=short` → **4273 passed, 2 skipped, 6 warnings in 165.12s, exit 0**（`reports/fusion/qa/full_pytest_final_r896.txt`）。证据链 12 文件复跑 **133 passed in 15.31s, 0 xfailed**（`pytest_evidence_after_p2_final12.txt`）。
- ✅ **commit `8101ee2`** on 1221night（154 files, +19457/−2121，未 push）：`r896 P2 cleanup: 334/334 dispositioned + residual P1/E2E; full pytest 4273 passed`。
- 复盘主文档升级 **v2.0**：`reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`，并入 `RETRO_P2_ADDENDUM_r896.md`（§15），全文 208,983 字符 / 2,349 行 / 汉字 50,492；文档 v2.0 更新单独 docs commit。准确率/独立测试集未变：约 62% NO-GO；不宣称验收。


## 07:13–07:50 follow-up（用户：1234，5做不了，模拟检查代码）
- UI4-18：`llm_trace_display_r896.py` + PDF 同口径；实测回填 8 个旧报告：6 mock 写 llm_status_attempted/source，2 api 无证据 unknown 不改；.bak+manifest/幂等/原 findings 不动。10 new tests，相关 67+17。
- UI1-02：`scripts/retention_cleanup_r896.py` + server daemon + GET status / POST preview / POST run confirm + UI；retention_auto 默认 false；只清有 report_id 的超期 sessions 及无引用 uploads，events/ledger/active/git tracked/未知/symlink fail-closed；原子移到 logs trash；仅 tmp 测试未真实 apply。新 8 tests，相关 25 文件 415。
- 真浏览器 E2E：真 Flask 临时 root（mock）+ Edge headless CDP 159.0.4402.55，14/14 checks，0 console/page/log error，7.03s；上传 flammable_01.png→/api/analyze 200→结果 821ms；retention preview 200→611ms；4 截图。脚本 `scripts/real_browser_e2e_r896.mjs`。
- 真 VLM E2E：`.env` 现 provider glm-4v-flash @ open.bigmodel.cn，DispatcherLLM/mode=api/is_simulated=false，1 次真调用，usage 1306 tokens，latency 2.6986s；图 epa_chemicals_above_utensils.jpg→food_or_drink high confirmed 0.5；真实 SafetyAnalysisPipeline baseline 单发（未走 Flask multi_agent）。
- 模拟流：ffmpeg 12s 160x120 5fps H264 MP4 本地 HTTP→真 create_app test_client /api/stream/start→真 cv2 grab_frames→MockLLM；3 帧 done；stop 阻塞 open 3s 内 stopped 无帧；2 new tests + 相关21 passed；仅模拟非真 RTSP。
- 另修 r930 EA-11：verify_alert_bindings 双向，未引用伪造行 alert_unreferenced invalid，/api/alerts/verify 都不 trusted；2 xfail→2 pass，r930回归141，证据135 passed。
- 最终：full pytest **4293 passed, 2 skipped, 6 warnings in 174.90s**（`full_pytest_final_after_ea11_r896.txt`）；代码 commit **dab1725**（16 files +2168/−58）；主复盘 v2.1（§15.5 追加），文档另 docs commit；未 push。
- 未做/边界：无独立金标、准确率仍约62% NO-GO；真 RTSP/长时流未验；真 VLM baseline 非 multi_agent Flask 全链；真浏览器 mock+桌面；retention 默认关、仅 tmp、进程内 daemon 无跨进程 leader lock；UI4-18 api旧报告 unknown；旧 report.md 未重写；EA-05 anchor 非外部 witness。


## 07:55–08:10 v2.2：真 RTSP 协议实测 + VLM 默认全链（用户追加）
- RTSP：本地 MediaMTX v1.11.3 + ffmpeg testsrc2 160x120@5fps H264/TCP → rtsp://127.0.0.1:<port>/live；真 cv2 probe/grab_frames 3帧（1/2/3s）；真 Flask /api/stream/start status=done 3帧 simulated（MockLLM）；capturing 时 stop 0.26s 后 stopped/error=已取消采集/frames=[]/线程退；1 new test 25.49s passed。**非真摄像头**；probe fps=5.0 但含建连 wall fps=0.506，meets_1fps=false；不改口径，如实记。
- VLM：真 create_app(ROOT).test_client 真 multipart POST /api/analyze 默认 multi_agent+combined_precheck，same .env glm-4v-flash；HTTP200，mode=api，is_simulated=false，5次真 analyze_images 全 success（自然跑完；护限12未触发），model_calls=5，usage 11524+1547=13071 tokens，dispatch 35.806s/HTTP 36.3926s，fallback=false，failed=0，analysis_errors=[]，5 findings uncertain。早期 4-call 硬帽 FULLCHAIN 是 partial_budget_capped 保留。21 checks true。
- r940 evidence 独立复核 EA-11 PASS：OWN evidence_audit 5文件 33 passed 0 xfailed，相关 141 passed；EA-01..11 全 PASS。
- 最终全量（含新 RTSP test）**4294 passed, 2 skipped, 6 warnings in 193.58s**（full_pytest_final_v22_r896.txt）。RTSP test commit `38c02d9`；主复盘 v2.2（§15.6），doc commit 后一起 push origin/1221night。先前 f6064d8 已 push v2.1。
- push：origin/1221night = latest after commit。后续最新看 git。

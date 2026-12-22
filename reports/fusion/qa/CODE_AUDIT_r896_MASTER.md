# CODE_AUDIT_r896 — lab-safety-agent 逐行代码审计总表

- 日期：2026-12-21 22:00–23:05（Asia/Shanghai）｜lead 汇总。
- 用户 21:57 指示：准确率指标先不追，改为**逐行查代码**——找 bug、反人性的设计、该有却没有的功能。
- **28 路独立审查（第一波 22 + 第三波补漏 6）**，provider=commandcode / model=deepseek/deepseek-v4.1-flash；每路只写自己的 `code_audit_r896_*.md/.json`，未改源码。
- **覆盖**：第一波 `app/server.py` 5,946 行（4 段）+ `ui/index.html` 6,098 行（4 段）+ 47 个 `src` 模块 45,137 行 = 57,181 行；第三波 6 路补完 `src` 其余 44 个模块（约 16,602 行）。**两波合计 ≈73,800 行（快照），src/server/ui 无未审文件**；tests 未逐行审，只做相关回归。
- 注：22:48 左右 DSH 崩过一次（用户已归档「工科导论」会话）；恢复后补完第三波并继续修复，数据未删。

## 0. 结论

- 28/28 路已回报；原始发现 **430 条**：**P0=5、P1=91、P2=334**。
- 原始 P1 含重复：`PT-01`=`S2-01`、`A-05`=`POLICY-01`、`A-06`=`POLICY-02`、`PIPE-03`=`LLM-01`（第一波 4 组）→ 去重后约 **87 个独立 P1**（第一波 54 + 第三波 33）；另有 5 个 P0。
- **5 个 P0 全部已修**：S4-01 任意 JSON 读取（43 passed）；A-01 crop 复检清空已确认风险（821 passed）；W3-EXP-01 测试集泄漏进 experience（6 passed，相关 54）；W3-LAB-01 中文别名子串误命中 + W3-LAB-02 VLM 自报名+瓶字+库存=确认试剂（20 个新回归，相关 334 passed）。
- 到本表写就时：**P1 已修 91 个 ID / 在修 0 个 / 未开工 0 个 ID**（原始计数，含重复 ID）。修复均带回归测试，未 commit。
- UX 复审另有 14 条（P0=0 / P1=6 / P2=8；`UX_REAUDIT_r894.md`），P1 与 UI 审计的 UI4-17/18/19 有重叠；**6 个 UX P1 全部已修**（UX-01/02/03、UX-04/06、UX-05=UI4-18）。

## 1. P0（5 条，均已修）

| ID | 问题 | 位置 | 修复状态 |
|---|---|---|---|
| R896-S4-01 | `/api/analysis_records/<path:record_id>` 把 record_id 当路径，可读任意本机 `.json`（`llm_profiles.json`/`llm_config.json` 有 api_key 字段） | app/server.py:5723-5736；src/report_pdf_r875.py:1406-1442 | ✅ 已修：`allow_path=False` 默认拒 + session roots containment + HTTP 键校验；新增 7 回归，`43 passed in 6.90s`；`SECURITY_FIX_S4-01_r896.md` |
| A-01 | combined_precheck 的 crop 工具复检直接重建 facts，已 confirmed 的 `ppe_missing` 0.8 被清空（已确认风险被静默抹掉） | src/agents.py:1066-1080（核心 1075-1078） | ✅ 已修：按身份合并 facts 保留旧字段；含 A-02/03/04 共 14 回归，`821 passed in 15.77s`；`FIX_A_AGENTS_r896.md` |
| W3-EXP-01 | record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json | src/experience_dataset.py 等（见 code_audit_r896_w3_exp.md） | ✅ 已修（FIX_W3_EXP_r896.md）：新回归 6 passed，相关 54 passed |
| W3-LAB-01 | 中文别名子串误命中：无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇 | src/lab_items.py（见 w3_lab 报告） | ✅ 已修（FIX_W3_LAB_P0_r896.md）：CJK 整名+白名单限定词；相关 334 passed |
| W3-LAB-02 | VLM 自报名 + 任意含「瓶」证据 + 库存名命中就确认试剂并伪造 label_text | src/lab_items.py | ✅ 已修（同上）：VLM 试剂分支一律 vlm_unconfirmed，不再库存反查确认/回填 label_text |

## 2. P1 全部（去重提示见括号；状态：✅已修 / 🔧在修或已派 / ⬜未开工）

| ID | 严重度/状态 | 问题 | 位置 |
|---|---|---|---|
| A-02  | P1 ✅ 已修 | 规则已 rejected 的项被复核 Agent 当成“新的驳回冲突”，默认路径也会写 needs_human_review | src/agents.py:1879-1887（v == 'rejected' 分支）, 1948-1950（_fallback_verdict） |
| A-03  | P1 ✅ 已修 | 任意 truthy 补漏结果都会把 reagent_rechecked 置真，标签区域不可见也能 confirmed | src/agents.py:1044-1048, 1092-1096, 478；下游 src/risk_rules.py:1758, 1799-1801 |
| A-04  | P1 ✅ 已修 | 复核/分析的 LLM severity 无白名单：任意字符串落地，非字符串可抛 TypeError 崩溃 | src/agents.py:1899-1901, 1762-1763, 1532-1555 |
| A-05 同 POLICY-01 | P1 ✅ 已修 | 政策“全部可调”名不副实：41 个 params 中 26 个判定参数 gate 根本没读 | src/risk_policy_gate.py:85-268；src/risk_policy_profile.py:257-313；config/risk_policy_r746.json:14,20 |
| A-06 同 POLICY-02 | P1 ✅ 已修 | 政策把 risk 当合法值，gate 却把除 human_review 外的所有值映射成 suppressed | src/risk_policy_gate.py:128-130, 203-205, 219-222；src/risk_policy_profile.py:82 |
| CT-01  | P1 ✅ 已修 | max_cost_usd_per_execution 没有消费者，预算门实际不存在 | src/cost_tracker_r885.py:4,562-619; app/server.py:4952; ui/index.html:4860 |
| R896-EV-01  | P1 ✅ 已修 | 扩展危害 gate：任一 hazard 字段 false 即 suppressed，其余 hazard 字段未观察也被判「无危害」 | src/extended_hazard_policy.py:813-815（missing_fields 构造 :737-740） |
| R896-EV-04  | P1 ✅ 已修 | facts_v2_guard：没有任何 flags/label/evidence 的裸对象也判 ok、needs_human=false；gateway 把它当「强候选」送 rule_reentry | src/facts_v2_guard.py:133-151,280-282；src/fact_candidate_gateway.py:142-184 |
| R896-EV-09  | P1 ✅ 已修 | facts_v2_rule_adapter 只会映射 items+reagent_checks：ppe_missing/flammable_near_heat/packaging_damage/container_bulging 用真 evaluate_risk 永远 no_rule_candidate | src/facts_v2_rule_adapter.py:158-197（只构造 items 行 :158-167 与 reagent_checks 行 :181-191） |
| FB-01  | P1 ✅ 已修 | 示例块把 auto_case 自动回路案例写成「来自你的复核反馈」，并去掉 origin/human_reviewed | src/feedback_tuning_r891.py:1080-1088,1136-1166,120,2041 |
| FB-02  | P1 ✅ 已修 | accuracy_optin 的「仅本机、不上传」同意被当作 feedback_tuning/外部模型调用同意 | src/feedback_tuning_r891.py:1921-1945,86,1996; ui/index.html:1451 |
| FB-03  | P1 ✅ 已修 | 回滚先还原规则库快照、后校验闸门：失败的回滚也把规则库改成了旧版 | src/self_evolution.py:1094-1102（校验 888-902） |
| FB-09  | P1 ✅ 已修 | feedback_tuning 全模块未接 UI/API/运行入口，用户实际用不到 | app/server.py（无引用）; src/feedback_tuning_r891.py:2117-2120,2180-2188:app/server.py:56-70 只 import self_evolution；grep fee |
| TW-01  | P1 ✅ 已修 | 仿真窗口内未触发被写成「避免了触发」，本质是延迟被误报为消除 | src/twin.py:1071,1080-1081; src/twin.py:1108-1126 |
| TW-02  | P1 ✅ 已修 | _suggest_barrier 把第一个人的位置和半径最大的另一个危险源的中点当隔离栏位置 | src/twin.py:1027-1040 |
| TR-01  | P1 ✅ 已修 | restricted_area_entry 只在进入区域首帧判定；首帧 conf 低于规则阈值或 min_duration>0 后永不补发 | src/tracking.py:813-826,844-858 |
| LLM-01  | P1 ✅ 已修 | 同一 Pipeline 复用后 routing/usage 全量累积，历史调用混入本次报告并重复记账 | src/dispatcher_llm_r884.py:464-570; src/pipeline.py:225-241; src/runtime.py:101-176 |
| LLM-02  | P1 ✅ 已修 | extract_json 有多个围栏块时返回第一个而非文档承诺的最后一个 | src/llm.py:325-343（docstring 329-330；实现 335-337） |
| LLM-03  | P1 ✅ 已修 | 多图直连绕过 local_only 隐私策略，仍用 settings 的云端模型 | src/dispatcher_llm_r884.py:644-698（分流 692-698，直连 644-659，_build_direct_client 628-642）；交叉 src/agents.py:1216-1231,752-75 |
| LLM-04  | P1 ✅ 已修 | 非法 SAFETY_MODEL_DISPATCH_POLICY 静默回退 auto（云端优先） | src/dispatcher_llm_r884.py:84,116-118,186,442 |
| PT-01  | P1 ✅ 已修 | 新建同名用户模板静默覆盖旧模板，UI 仍只提示已保存 | src/prompt_templates.py:383-407；ui/index.html:4057-4067 |
| R896-MD-01  | P1 ✅ 已修 | local_only 只信 kind==local、不校验 base_url host，远端地址可被当作本机端点收到图片 | src/model_dispatcher_r880.py:808-810, 587-605, 1169-1174, 723 |
| R896-MR-01  | P1 ✅ 已修 | model_roles 整套角色/预算治理未接任何运行时；配置 agents.roles 的 enabled=true 无效果、无提示 | src/model_roles.py:1-9, 25-27 |
| PIPE-01  | P1 ✅ 已修 | r895 上传隔离后，默认 GUI 路径的告警防抖永远到不了阈值（告警候选在界面上不可达） | src/mainpath_wiring_r884.py; app/server.py; ui/index.html:mainpath_wiring_r884.py:485-493,862-866; server.py:3736-3739;  |
| PIPE-02  | P1 ✅ 已修 | CLI main.py analyze 绕过 r884 失败兜底/判官/防抖；模型失败仍显示「未识别到明确风险、待复核 0」 | src/main.py; src/pipeline.py:main.py:57-76; pipeline.py:211-214,862-1050（906-907,897） |
| PIPE-03 同 LLM-01 | P1 ✅ 已修 | PipelinePool 复用后 config.dispatch = llm.routing_summary() 是实例累计值，第二次报告串入第一次的 calls/attempts/usage/routing_log | src/pipeline.py; src/dispatcher_llm_r884.py; src/runtime.py:pipeline.py:112-114,230,241; dispatcher_llm_r884.py:504-538; |
| PREFS-01  | P1 ✅ 已修 | Webhook 通知从未接线：notify_enabled/notify_webhook 只保存、全仓无生产调用，告警实际只落盘不发送 | src/notifier_r885.py:222-245；src/mainpath_wiring_r884.py:116-144；src/mainpath_orchestrator_r788.py:144,277-285；app/serve |
| PREFS-02  | P1 ✅ 已修 | EventStore 的 review=resolved 无法关闭 incident：适配器固定写 lifecycle="active"，状态机永远看不到 clear | src/incidents.py:118-125,140,314；src/events.py:26,399-436 |
| R896-PF-01  | P1 ✅ 已修 | _is_local_url 用字符串前缀/后缀判本机，127. 开头的公网域名可绕过无 Key 限制并进入 local_only | src/model_profiles_r888.py:115-120, 440-462, 1261, 1309-1312（同类 helper 另见 src/model_dispatcher_r880.py:1015-1020） |
| R896-PF-02  | P1 ✅ 已修 | 远程 http:// 端点被接受且无警告，API Key 与图片明文出网 | src/model_profiles_r888.py; src/model_gateway.py:profiles:193-222,445-446,1364-1389；gateway:742-746,433-437 |
| R896-PF-03  | P1 ✅ 已修 | API Key 明文落主文件与 .bak；Windows 下 chmod(0o600) 不设 ACL，本机 Users 可读 | src/model_profiles_r888.py:9-10, 507-528, 594-596, 664-670 |
| ORCH-01  | P1 ✅ 已修 | rollback_to 只截断 ledger，heat/debounce/人审队列不回滚；队列锚点会指向被重写的新记录 | src/autonomous_risk_orchestrator.py:400-426,660-697,913-943,1169-1182 |
| SO-01  | P1 ✅ 已修 | 第二意见把 rejected（已判误报）用 downgrade/uncertain 改回 uncertain，属于状态升级 | src/second_opinion_review.py:12-21,1206-1246,1271-1282 |
| R896-RULES-01  | P1 ✅ 已修 | 试剂多个 confirmed 候选选主结论时 max(SEVERITY_RANK) 选反了，high 被 medium 盖掉 | src/risk_rules.py:1663（SEVERITY_RANK 定义见 :130） |
| R896-RULES-02  | P1 ✅ 已修 | “无明火/没有火焰”这类否定句被当成正在工作的明火热源，误报 confirmed high | src/risk_rules.py:408-409, 419-423 |
| R896-POLICY-01  | P1 ✅ 已修 | 41 个“用户可调”参数有 26 个没有任何消费者；改了能校验、hash 也变，但 gate 决策不变 | src/risk_policy_profile.py:257-313（PARAM_VALIDATORS）, :548-557；对照 src/risk_policy_gate.py:116-268 |
| R896-POLICY-02  | P1 ✅ 已修 | DECISION_POLICIES 明确允许 "risk"，但唯一消费者把非 human_review 一律当 SUPPRESSED，配置含义正好相反 | src/risk_policy_profile.py:82, :267, :285-286, :290；对照 src/risk_policy_gate.py:130, :205, :222 |
| R896-RT-01  | P1 ✅ 已修 | stale_超时不覆盖「缺失的下一帧」，时间线要等满窗口才推进 | src/job_runtime_r882.py:381-410,439-459,1266-1282 |
| R896-RT-02  | P1 ✅ 已修 | dispatcher 适配器不校验 schema：缺字段→ok/no-risk，字符串 risk_types→单字符 | src/job_runtime_r882.py:1495-1518 |
| R896-RT-03  | P1 ✅ 已修 | JobRuntime 无在飞超时/取消：stop() 阻塞，run() 的 drain() 可无限等 | src/job_runtime_r882.py:934-946,966-967,1204-1208,1110-1116 |
| R896-ST-01  | P1 ✅ 已修 | 慢任务无超时：VLM 挂死永久占住 _slow_pending 槽，慢路径可永久停摆且 close() 无限等 | src/streaming.py:849-863,904-908,850-853,472-495,481-483 |
| S2-01 = PT-01 | P1 ✅ 已修 | 在「新建我的模板」里输入已有同名模板，会静默覆盖旧提示词正文，界面不警告也不给恢复入口 | app/server.py:1823-1854 |
| R896-S3-01  | P1 ✅ 已修 | 回滚到“曾生效的反馈来源版本”被当成草案撤回：接口报成功、当前版本没变 | app/server.py:4313-4344,4445-4450；src/self_evolution.py:1088-1093,439-457；ui/index.html:5952-5965 |
| R896-S3-02  | P1 ✅ 已修 | 试剂登记表并发读改写无锁且写入非原子：40 并发只留 30 条，损坏会被当空表 | app/server.py:4347-4399；src/lab_memory.py:73,82-96,124-165；src/main.py:382 |
| R896-S4-02  | P1 ✅ 已修 | 真实 benchmark 的 usage 被适配器写死为 None；tokens 恒 0，台账把估算写成已测（已知问题，确认） | app/server.py:5903-5914,5213-5226 (根因 src/llm.py:840-855,985-997) |
| UI1-01  | P1 ✅ 已修 | 「高危实验」默认不勾选就静默豁免 PPE 缺失，且结果页从不回显被豁免项 | ui/index.html:1047-1052, 1055 (cross: ui/index.html:4515; app/server.py:3686-3691; src/ppe_exemption_policy.py:94-102) |
| UI1-02  | P1 ✅ 已修 | 「保留天数」没有任何运行时消费者，记录页也没有删除/清空入口 | ui/index.html:1441, 1448, 1509-1512 (cross: ui/index.html:5351-5360; scripts/cleanup_by_prefs_r885.py:8-14) |
| UI2-01  | P1 ✅ 已修 | 值班总览「需关注告警」用事件列表数组计数，筛选/分页/加载失败都会让它失真，可为 0 而全库有告警 | ui/index.html:2344-2361 |
| UI3-01  | P1 ✅ 已修 | 选了被拒的文件后旧文件仍保持选中；再点「运行分析」会分析旧文件 | ui/index.html:4247-4268, 4458-4463, 4472-4475 |
| UI3-03  | P1 ✅ 已修 | 首屏「看接入指引 / 测试连接」用固定 260ms setTimeout 抢跑 loadSettings，会把空/旧表单当新配置去测试 | ui/index.html:4451-4456, 2368-2384, 2418-2435 |
| UI3-04  | P1 ✅ 已修 | 手改 bbox 数值校验失败时只写提示、不改 state.bbox；提交仍把旧框当新框发走 | ui/index.html:3639-3657, 3700-3715, 3606-3629, 3803 |
| UI4-01  | P1 ✅ 已修 | analysis_failed 时仍显示「分析已完成」/状态「已完成」，与红色「分析未完成」并存 | ui/index.html:5604（并 5601-5605、2136） |
| UI4-02  | P1 ✅ 已修 | 视频结果把「有风险帧数」写进「需要复核」指标，口径错位 | ui/index.html:5211（并 5203、1065） |
| UI4-03  | P1 ✅ 已修 | 轮询一次失败就丢弃仍在运行的任务句柄：无法恢复/停止，可重复发起付费任务 | ui/index.html:5036-5041、5177-5183、5323-5327（对照 app/server.py 5170-5262、5364-5384、5556-5643） |
| UI4-17  | P1 ✅ 已修 | 从「分析记录」点打开后桌面端停在场景分析页首，看不到已打开的结果 | ui/index.html:5362-5367（并 2070-2073、2091-2093） |
| UI4-18  | P1 ✅ 已修 | mock 分析：「未降级·尝试 0 次」的思考块与时间线「模型调用失败，已回退为规则默认等级」互相矛盾 | ui/index.html:5437-5441（对照 src/agents.py:1526-1526） |
| UI4-19  | P1 ✅ 已修 | 「最终判定：需人工复核」与单条原始 guard「auto_decision_allowed 是 · needs_human_review 否」并排，未说明哪个生效 | ui/index.html:5405-5431 |
| VID-01  | P1 ✅ 已修 | 监控流 API 接受任意 URL / 本地路径：内网探测（SSRF）+ 任意本地视频抓帧外读 | src/stream_ingest_r876.py:445-462,464-487,535-546; app/server.py:5435-5437,5470-5489,5492-5516 |
| W3-BR-01  | P1 ✅ 已修 | 导出 YOLO 数据集的 data.yaml 写 path: .：换个工作目录训练就找不到 images/train | src/continuous_learning.py:298-304（生成 data.yaml） |
| W3-EV-01  | P1 ✅ 已修 | calibration._load_run 只读顶层目录，当前所有按会话分层的报告都读成 0 份 | src/calibration.py:212-213 |
| W3-EV-02  | P1 ✅ 已修 | calibration 以“有报告的样本”为总体：漏报标签被静默丢掉，标签外报告反被当成正常负样本 | src/calibration.py:248-264, 279-289 |
| W3-EV-03  | P1 ✅ 已修 | calibration._sample_confidence 把失败/空分析报告当 100% 置信，失败风险样本可拿 ECE=0、Brier=0 | src/calibration.py:222-233 |
| W3-EV-04  | P1 ✅ 已修 | toolkit.detect_objects 把实验室 YOLO 加载/推理失败当成“未发现任何物体”且 ok=True | src/toolkit.py:335-345 |
| W3-EV-05  | P1 ✅ 已修 | 置信门在 gateway decision=no_candidate 但 candidates 非空时无分支命中，候选被丢光并可能返回 clean no_candidate | src/abstention_confidence_gate.py:462-492, 512-541 |
| W3-EV-06  | P1 ✅ 已修 | 置信门候选帧只看 candidate.needs_human_review：guard.needs_human_review/violations 活跃时 frame 仍可为 rule_reentry_required + human_required=False | src/abstention_confidence_gate.py:502-508 |
| W3-EV-07  | P1 ✅ 已修 | 置信门没有比对 gateway candidates 与 guard.risk_candidates：guard 列 A 却接受 gateway 的 B 候选且不报 mismatch | src/abstention_confidence_gate.py:471-481 |
| W3-EV-08  | P1 ✅ 已修 | 外部一致性主解读只按 κ 点差 >0.05 就宣称“确实可传承”，无视自己报告的 CI 重叠；且把 CI 重叠等同于“噪声内” | src/external_agreement.py:322-327, 425-432 |
| W3-EV-09  | P1 ✅ 已修 | Fleiss κ 行校验是空操作（or True），缺票/未知 risk_type 仍被计入分母，返回有限但无意义的 κ；run_mode 也不校验模型返回标签 | src/external_agreement.py:148, 171, 175-198, 267 |
| W3-EV-10  | P1 ✅ 已修 | evaluate.load_predictions 先判白名单再判 status：被复核驳回的错别字 finding 仍计 invalid 并污染正常样本 FPR | src/evaluate.py:134-146 |
| W3-EXP-02  | P1 ✅ 已修 | few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾 | src/experiment_fewshot.py:540-542、620、759-762、795-798、805-813、820-823；写死常量 N_TOTAL=43/N_NORMAL=25 在 73-74 |
| W3-EXP-03  | P1 ✅ 已修 | score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反 | src/experience_eval.py:188-199、221-227（missed 定义 226） |
| W3-EXP-04  | P1 ✅ 已修 | 消融的 full 其实只是 compact 截断包：16 条教训只有 8 条（6 条 misclassification 只留 1 条），meta 却记 16 条“全部纠错教训” | src/experience_ablation.py:119、145、288-330；src/experience_dataset.py:410-415（compact 截断） |
| W3-EXP-05  | P1 ✅ 已修 | evolution_v2._read_reports 不递归、用文件名而非 report.sample_id、不剥时间戳：传给它的“评测目录”常返回 0 份报告，闸门静默 hold | src/evolution_v2.py:59-80（glob 73、文件名取 id 78）；对照 src/evaluate.py:57-116、105-116 |
| W3-LAB-03  | P1 ✅ 已修 | 跨帧试剂按几何合并时旧名保留、source 却升级为 ocr_label，label_text 混入两个不同试剂名 | src/lab_items.py |
| W3-LAB-04  | P1 ✅ 已修 | prelabel_clean 第一遍按默认 max_area=0.55 已经丢框，person 专用的 0.9 放宽永远不生效 | src/prelabel_clean.py |
| W3-LAB-05  | P1 ✅ 已修 | classify_labware 的 in_experiment 参数从未参与判断：in_experiment=False 的烧杯/试管也一律按实验器皿豁免 | src/labware_label_policy.py |
| W3-LAB-06  | P1 ✅ 已修 | _named_match 反向包含仍在：「水」命中「双氧水」规则，「乙醇胺」被当作「乙醇」 | src/reagent_rules.py |
| W3-LAB-07  | P1 ✅ 已修 | 用户库存里新增的试剂永远无法确认：OCR/VLM 确认链路只认内置 15 个试剂词表 | src/lab_items.py |
| W3-LAB-08  | P1 ✅ 已修 | 风险覆盖策略把 5 个已注册传感器融合类型全判成 unmapped：标 coverage_gap、禁自动判定、强制人审 | src/risk_coverage_policy.py |
| W3-LAB-09  | P1 ✅ 已修 | has_goggles 只要全图任意一个 goggles 框就否决 PPE 缺失：桌上闲置护目镜也能让高危实验的 ppe_missing 被降级 | src/ppe_zoom.py |
| W3-LAB-10  | P1 ✅ 已修 | OCR 置信度没有下限：0.11 分的文本仍以 ocr_label 来源确认试剂，违背「标签不清不确认」 | src/lab_items.py |
| W3-MISC-01  | P1 ✅ 已修 | 中文「不确定/未知在通风橱1」不判 unknown，返回 0.85 置信的 fume_hood_1，可被传感器融合当同区佐证 | src/zone_registry.py |
| W3-MISC-02  | P1 ✅ 已修 | R1 的 NEAR 词表不含乙醇/丙酮/易燃液体，「用酒精灯直接加热盛有乙醇的烧杯」被当「规范加热」降 uncertain | src/evidence_rules.py |
| W3-MISC-03  | P1 ✅ 已修 | apply_rules 不看当前状态：已 rejected 的误报被「降级」复活成 uncertain 并 needs_human_review=True | src/evidence_rules.py |
| W3-MISC-04  | P1 ✅ 已修 | 登记表子串匹配无词界：「硫酸」命中「硫酸铜/硫酸钠」，「乙醇」命中「乙醇胺」 | src/lab_memory.py |
| W3-SH-01  | P1 ✅ 已修 | frame_meta 深度限制直接把容器 str()：达到深度 6 的 mapping 内 forbidden 键不再过滤而泄漏 | src/autonomous_risk_shadow.py:152-190（关键 178-187） |
| W3-SH-02  | P1 ✅ 已修 | rollback_to 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，造成三份状态不一致 | src/shadow_evidence_store.py:643-728（关键 684-709） |
| W3-SH-03  | P1 ✅ 已修 | verify_ledger 默认 recover_tail=True 会先删掉损坏的 ledger 尾行再验链，篡改/损坏可得到 ok:true；rollback 也先 recover 再验链（r883 仍存在） | src/shadow_evidence_store.py:116-148,301-309,643-665 |
| W3-SH-04  | P1 ✅ 已修 | 视觉融合把 candidate/warning 等未确认状态当作『强证据』，可把高传感器报警升为 confirmed | src/sensor_fusion.py:315-320,469-473,520-531；src/evaluate.py:43-47 |
| W3-SH-05  | P1 ✅ 已修 | 只要存在任意一个正常传感器事件，未关联的视觉风险就完全不再生成（inferred_risks 消失） | src/sensor_fusion.py:644-653,556-566 |
| W3-SH-06  | P1 ✅ 已修 | risk_forecast 仍只 glob 顶层报告并覆盖同名 sample：Web 会话子目录报告全部漏读，训练/评估静默当 0 样本 | src/risk_forecast.py:561-565,686-693；对照 src/evaluate.py:92-116 |

## 3. 已修清单与测试证据（到本表写就时）

| 修复批次 | 修了什么 | 测试证据 |
|---|---|---|
| fix-s4-01-path-traversal | R896-S4-01 P0 | 43 passed / 6.90s |
| audit-agents | A-01 P0、A-02、A-03、A-04 | 821 passed / 15.77s |
| audit-model | R896-MD-01（+MD-13 同款 helper） | 150 passed / 19.10s |
| audit-profiles | PF-01、PF-02 | 134 passed / 9.63s |
| audit-feedback | FB-01、FB-02、FB-03、S3-01 | 115 passed / 7.36s |
| audit-rules | RULES-01、RULES-02、POLICY-01、POLICY-02 | 447 passed（含新 56） |
| audit-review | ORCH-01、SO-01、ORCH-02 | 126 passed / 2.42s |
| audit-pipeline | PIPE-02、PIPE-04/05/06（后三为 P2） | 274 passed / 18.62s |
| audit-fusion | TW-01、TW-02、TR-01 | 154 passed / 2.79s |
| audit-llm | LLM-01..04、PT-01（同名模板） | 231 passed / 20.10s |
| audit-runtime | RT-01..03、ST-01 | 84 passed / 3.06s |
| audit-video | VID-01 P1、VID-02/04/06 P2 | 123 passed / 21.12s |
| audit-server-4 | S4-02、S4-03、S3-02、S4-07、S3-03 | 435 passed, 2 skipped / 38.76s |
| audit-prefs | PREFS-02、PREFS-03、PREFS-06、PREFS-07 | 230 passed / 7.95s |
| audit-evidence | EV-01、EV-04 | 587 passed / 2.73s |
| audit-ui-4 | UI2-01、UI3-01/03/04、UI4-01/02/03/17/19 | 394 passed, 2 skipped / 61.43s |
| audit-ui-1 | UX-01、UX-02、UX-03（UX 复审 P1） | 新 8 passed；28 文件 390 passed, 2 skipped；另 6 GUI 文件 92 passed |
| audit-w3-exp | W3-EXP-01 P0、W3-EXP-02..05 P1 | 新 6 passed；相关 4 文件 54 passed / 0.48s |
| audit-w3-lab | W3-LAB-01、W3-LAB-02 P0 | 新 20；相关 8 文件 334 passed / 4.55s |

**UX 复审 6 个 P1：6 个均已修**（UX-01/02/03 由 audit-ui-1，UX-04/06 由 audit-ui-4，UX-05=UI4-18 由 audit-agents 根因 + audit-ui-1 UI）。

### 3b. 第二轮（2026-12-21 23:30–12-22 00:35）：剩余 39 个 P1 收口

| 批次 | 修复内容 | 测试证据 |
|---|---|---|
| audit-w3-eval | W3-EV-01..10（校准三连、toolkit 假阴性、置信门 3 条 fail-open、κ/CI、rejected 污染 FPR） | 新 16 passed；相关 473 passed / 14.24s |
| audit-w3-lab | W3-LAB-03..10（跨帧试剂、prelabel、labware、整名匹配、库存词表、传感器类型、goggles、OCR 阈值） | 新 22；相关 427 passed / 8.15s |
| audit-w3-misc | W3-MISC-01..04（中文否定 unknown、NEAR 词表、rejected 复活、登记表词界） | 新 23；相关 290 passed / 10.01s |
| audit-w3-shadow | W3-SH-01..06（frame_meta、rollback、verify 默认、强证据、inferred 保留、risk_forecast 递归） | 新 13；相关 154 passed / 9.02s |
| audit-w3-bridge | W3-BR-01（data.yaml path） | 相关 17 passed / 8.71s |
| audit-evidence | R896-EV-09（不支持 risk_type 显式 adapter_unsupported_risk_type，不调 evaluator） | 新 25；相关 598 passed / 4.05s |
| audit-agents | UI4-18/UX-05 根因（_AnalysisLLMOutcome；skipped/failed/invalid 区分；trace llm_status） | 新 13；相关 809 passed / 26.53s |
| audit-model | R896-MR-01（review.secondary shadow 真调用 + CallBudget；未支持角色启动报错） | 新 11；相关 640 passed / 33.22s |
| audit-bench | CT-01（analyze/benchmark 预算门 + 402 + UI budget，逐请求 usage） | 新 9；相关 297 passed, 2 skipped / 26.41s |
| audit-prefs | PREFS-01（alert_triggered → AsyncNotifier 后台 webhook + 审计，只带摘要） | 新 4；相关 169 passed / 21.05s |
| audit-ui-1 | UX-05 UI 文案 + UI1-01 高危默认勾+豁免 warning + UI1-02 保留天数如实文案/命令入口 | 新 7；32 文件 426 passed, 2 skipped |
| audit-feedback | FB-09 后端：feedback-tuning preview/draft + 独立 opt-in 开关，不自动应用 | 新 7；相关 315 passed, 2 skipped / 28.65s |
| audit-profiles | PF-03 安全边界：Windows ACL 收紧 + .bak 去 Key；主文件明文/旧配置保留 | 新 6；相关 140 passed / 56.23s |
| audit-ui-1 | FB-09 UI 卡片 + PIPE-01 可选 camera_id（默认空不变；可生成/复用/清除） | 新 8；34 文件 440 passed, 2 skipped |

**结果：P1 91/91 个原始 ID 已修（含 4 组重复；去重 87/87）；P0 5/5；UX 6/6。P2 334 条只有少量顺带修复，未逐项清。**
## 4. 该有却没有的功能（MISSING 类，最值得补的）

- **CT-01 P1** 单次花费上限 `max_cost_usd_per_execution` 没有消费者：设了也照跑，预算门是装饰。
- **PREFS-01 P1** webhook 通知从未接线：notify_enabled/notify_webhook 只保存，全仓无生产调用，告警只落盘不发送。
- **FB-09 P1** `feedback_tuning` 整个模块未接 UI/API/运行入口（用户用不到）。
- **MR-01 P1** `model_roles` 整套角色/预算治理未接运行时：配置 enabled=true 没效果也没提示。
- **EV-09 P1** facts adapter 只映射 items+reagent_checks，缺 ppe_missing/flammable_near_heat/packaging_damage/container_bulging 的真实映射。
- **UI1-02 P1** 保留天数没有任何运行时消费者，记录页也没有删除/清空入口。
- 其它 P2：模板库不进分析流水线（PT-04）、警报复诵/升级/ack 未接（PREFS-04）、分析无超时/取消（UI3-15）、视频无取消/总超时（VID-07）、无「清除已保存 API Key」入口（UI2-09）、事件/记录无分页（UI3-16、UI4-07）、RiskLedger/IncidentService 零生产调用（PREFS-10）、model_policy 偏好无消费者（PREFS-14）。

## 5. 设计/UX 反人性（择要）

- UX-01 手机 390/360 顶栏塌陷（面包屑一字一行、药丸被裁、横向滚动条）。
- UX-02 首屏被 5 层提醒/引导占满，1440×900 看不到上传区。
- UX-03 两套模型/Key 入口并存，用推荐模型只导向旧单模型表单。
- UX-04 ↔ UI4-17 点开分析记录回到页首，看不到结果（像没反应）。
- UX-05 ↔ UI4-18 mock 分析思考块写「尝试 0 次/未降级」，时间线又写「模型调用失败，已回退」，报告又写「模型调用 3 次」。
- UX-06 ↔ UI4-19 最终判定「需人工复核」与 guard 原始字段「auto_decision_allowed 是」并排不解释。
- UI1-01 P1 不勾「高危实验」就静默豁免 PPE 缺失，结果页从不回显被豁免项。
- UI4-01 P1 analysis_failed 时仍显示「分析已完成」，与红色「分析未完成」并存。
- UI4-02 P1 视频把「有风险帧数」写进「需要复核」指标，口径错位。
- UI4-03 P1 轮询失败一次就丢任务句柄，可重复发起付费任务。
- UI3-01 P1 选了被拒文件后旧文件仍选中，再点运行会分析旧文件。
- UI3-03 P1 首屏测试连接用 260ms setTimeout 抢跑 loadSettings；UI3-04 bbox 校验失败仍提交旧坐标。

## 6. 每路审计清点

| 审计 key | 条数 | P0/P1/P2 | 报告 |
|---|---:|---|---|
| agents | 11 | 1/5/5 | code_audit_r896_agents.md |
| bench | 18 | 0/1/17 | code_audit_r896_bench.md |
| evidence | 15 | 0/3/12 | code_audit_r896_evidence.md |
| feedback | 12 | 0/4/8 | code_audit_r896_feedback.md |
| fusion | 16 | 0/3/13 | code_audit_r896_fusion.md |
| llm | 14 | 0/5/9 | code_audit_r896_llm.md |
| model | 18 | 0/2/16 | code_audit_r896_model.md |
| pipeline | 12 | 0/3/9 | code_audit_r896_pipeline.md |
| prefs | 14 | 0/2/12 | code_audit_r896_prefs.md |
| profiles | 10 | 0/3/7 | code_audit_r896_profiles.md |
| review | 13 | 0/2/11 | code_audit_r896_review.md |
| rules | 15 | 0/4/11 | code_audit_r896_rules.md |
| runtime | 15 | 0/4/11 | code_audit_r896_runtime.md |
| server1 | 7 | 0/0/7 | code_audit_r896_server1.md |
| server2 | 13 | 0/1/12 | code_audit_r896_server2.md |
| server3 | 10 | 0/2/8 | code_audit_r896_server3.md |
| server4 | 16 | 1/1/14 | code_audit_r896_server4.md |
| ui1 | 17 | 0/2/15 | code_audit_r896_ui1.md |
| ui2 | 11 | 0/1/10 | code_audit_r896_ui2.md |
| ui3 | 17 | 0/3/14 | code_audit_r896_ui3.md |
| ui4 | 23 | 0/6/17 | code_audit_r896_ui4.md |
| video | 19 | 0/1/18 | code_audit_r896_video.md |
| w3_bridge | 16 | 0/1/15 | code_audit_r896_w3_bridge.md |
| w3_eval | 28 | 0/10/18 | code_audit_r896_w3_eval.md |
| w3_exp | 12 | 1/4/7 | code_audit_r896_w3_exp.md |
| w3_lab | 19 | 2/8/9 | code_audit_r896_w3_lab.md |
| w3_misc | 21 | 0/4/17 | code_audit_r896_w3_misc.md |
| w3_shadow | 18 | 0/6/12 | code_audit_r896_w3_shadow.md |

- **第二轮后全量回归**：`pytest tests -q --tb=short` → **3736 passed, 2 skipped, 2 xfailed in 125.78s (exit 0)**；原始输出 `full_pytest_r896_round2.txt`（不设 `PYTHONIOENCODING`；整仓 pytest 会误收第三方 tests）。
- **Git**：分支 `1221night`；第一轮 commit `d8d31e7`、`3a7df0d`；第二轮收口 commit `2edce92`（`r896 round2: fix all remaining P1s (91/91 IDs, 87/87 unique); tests 3736 passed`）。未 push。

> 说明：以上为静态审查 + 子智能体 tmp 下的最小复现；不是独立验收、不是安全认证。未重启线上服务、未删任何数据。旧报告/旧会话全部保留。



---

## v2.0 后记（2026-12-22 04:00）：P2 334 清零 + 残余修复

本文件上文保留 00:40 的 P1 第二轮结论（`2edce92`，3736 passed）。01:37–04:00 之后：原 P2 334 条已 **305 fixed / 21 already_fixed / 8 wontfix / 0 handoff**（`P2_CLOSURE_LEDGER_r896.md/.json`）；残余 P1/E2E/证据链补修后最终全量 **4273 passed, 2 skipped, 6 warnings in 165.12s**（`full_pytest_final_r896.txt`），evidence_audit **133 passed / 0 xfailed**（`EVIDENCE_AUDIT_r921.md`）。代码 HEAD `8101ee2`（未 push）。主复盘终稿升级 v2.0，§15 是当前口径；仍是不独立验收、约 62% NO-GO；UI1-02 retention 自动清理与 UI4-18 旧报告回填未做。详见 `P2_CLOSURE_LEDGER_r896.md` 与主复盘 §15。


---

## v2.1 后记（2026-12-22 07:50）：用户点名 1–5 项落地 + EA-11

07:13 用户要求做 1 UI4-18 旧报告/PDF 回填、2 UI1-02 retention 自动清理、3 真浏览器 E2E、4 真 VLM E2E；5 真 RTSP 做不了→模拟流。四项均已补做（详见主复盘 §15.5 / `RETRO_FOLLOWUP_0713_ADDENDUM_r896.md`）：旧报告 6 mock 回填/2 api unknown+PDF同口径；retention_auto 默认 false 的安全 daemon/API/UI（仅 tmp 测试，未真实 apply）；真 Flask+Edge headless 14/14；glm-4v-flash 真实 1 次调用成功；本地 HTTP+真 cv2 模拟流 3 帧/stop 3s 内已取消。另修 r930 EA-11 未引用伪造告警→双向绑定 invalid，证据 135 passed/0 xfailed。最终全量 **4293 passed, 2 skipped, 6 warnings in 174.90s**；代码 **dab1725**；未 push。准确率仍约 62% NO-GO，真 RTSP/独立金标未验。


---

## v2.2 后记（2026-12-22 08:10）：真 RTSP 协议 + VLM 默认全链

用户追加“RTSP 和 VLM 能测一下吗”。已做：本地 MediaMTX v1.11.3 RTSP 协议实测（ffmpeg testsrc2→TCP→cv2 3帧、Flask /api/stream start/done/stop 0.26s；**非真摄像头**；含建连 fps=0.506+meets_1fps=false 如实）；VLM 默认 `/api/analyze` multi_agent 全链 HTTP200，glm-4v-flash 5次真调用成功，13071 tokens，36.39s，无 fallback/analysis_errors。r940 复核 EA-01..11 全 PASS（33 passed 0 xfailed）。最终全量 **4294 passed, 2 skipped, 6 warnings in 193.58s**；RTSP test commit `38c02d9`。已 push origin/1221night。仍无独立金标、准确率 NO-GO；本地 RTSP 非真摄像头；无长时流/鉴权；VLM test_client 非独立监听端口。

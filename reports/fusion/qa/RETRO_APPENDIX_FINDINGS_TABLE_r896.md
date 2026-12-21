# 附录 H｜r896 代码审计完整发现名录（430 条）

- 项目：`lab-safety-agent v0.1`（`D:\XHHinfo\projects\lab-safety-agent-v0.1`）。
- 整理日期：2026-12-22（Asia/Shanghai）。性质：只读汇总附录，不改代码、不 commit。
- 主数据源：[CODE_AUDIT_r896_MASTER.md](CODE_AUDIT_r896_MASTER.md) 与 28 路 `code_audit_r896_*.json`（同目录 `*.md` 为各路报告）。
- 机器可读版：[RETRO_APPENDIX_FINDINGS_TABLE_r896.json](RETRO_APPENDIX_FINDINGS_TABLE_r896.json)（430 条完整标题、位置、状态、类型、审计路，P0 另带一句根因）。

## H.0 口径与读表说明

1. **覆盖范围**：28 路（第一波 22 + 第三波 6）代码审计，快照约 73,800 行（`src`/`server`/`ui`；tests 未逐行审）。审查日期 2026-12-21 22:00–23:05；本附录只汇总发现，不是独立验收，也不是安全认证。
2. **行数与状态口径**：原始发现 **430 条 = P0 5 + P1 91 + P2 334**。P0 **5/5 已修**；P1 **91/91 原始 ID 已修**（含 4 组重复，去重后 **87/87 独立 P1**）；P2 **334 条多数未逐项动，只有部分随修复批次顺带**，本附录不逐条断言其已修。
3. **去重**：430 条原始 ID 互不相同；其中 4 对 P1 是**不同 ID 指向同一问题**，去重后独立问题 426 条。`dup` 行只参与原始 91 的计数，不重复计入独立 87。
4. **行号是快照**：表中位置全部是**修复前快照行号**，修复后行号已经漂移；定位请以 ID、完整标题和原报告为准，不要把行号当作当前源码位置。P2 原条目仍是当时的审查结论，本次未逐条重新核验。
5. **类型字段**：取自各路 JSON 的 `category` 或 `type`（model / profiles / video 用 `type`）；等级取 `priority` / `severity` / `level`（w3_eval 用 `level`）。
6. **UX 复审边界**：`UX_REAUDIT_r894.md` 另有 14 条（P0=0 / P1=6 / P2=8），**不在 430 条内**；6 个 UX P1 全部已修（UX-01/02/03、UX-04/06、UX-05=UI4-18），其中 UX-04/05/06 与 UI4-17/18/19 重叠。本附录只在边界说明提及，不纳入统计。
7. **脱敏**：本附录只保留 ID、标题、快照位置、状态与 P0 根因，不转录证据中的密钥值或本机复现数据；完整证据原文见各路 JSON/MD。表内标题超长时按上限截断并以 `…` 标记，完整原文在 JSON。
8. **一致性校验（生成时）**：28 个 JSON 的 `findings` 合计 430 条；逐路条数与 MASTER §6 清点完全一致；`by_level` 合计 5/91/334；`by_type` 合计 430；原始 ID 唯一 430 个。

## H.1 汇总统计

### H.1.1 按等级

| 等级 | 条数 | 占原始行 | 状态（MASTER 口径） |
|---|---:|---:|---|
| P0 | 5 | 1.2% | ✅ 5/5 已修 |
| P1 | 91 | 21.2% | ✅ 91/91 原始 ID 已修；去重后 87/87 独立 |
| P2 | 334 | 77.7% | 多数未逐项动，只有部分顺带；未逐条核验，不标已修 |
| **合计** | **430** | **100.0%** | 去重后独立问题 426 条（P0 5 + P1 87 + P2 334） |

### H.1.2 按类型 × 等级

| 类型 | P0 | P1 | P2 | 合计 |
|---|---:|---:|---:|---:|
| BUG | 3 | 60 | 224 | 287 |
| DESIGN | 0 | 13 | 62 | 75 |
| MISSING | 0 | 10 | 27 | 37 |
| SECURITY | 2 | 8 | 21 | 31 |
| **合计** | **5** | **91** | **334** | **430** |

> 类型是各路审计的原始归类（BUG / DESIGN / MISSING / SECURITY），未由本附录重新判级。

### H.1.3 按审计路（28 路）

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

### H.1.4 P1 的 4 组重复对（91 → 87）

| 保留主条目 | 标 `dup` 的条目 | 所在审计路（主 / dup） | 同一问题摘要 |
|---|---|---|---|
| `PT-01` | `S2-01` | `llm` / `server2` | 新建同名用户模板静默覆盖旧模板，界面只提示已保存 |
| `R896-POLICY-01` | `A-05` | `rules` / `agents` | 41 个可调政策参数中 26 个 gate 根本不读 |
| `R896-POLICY-02` | `A-06` | `rules` / `agents` | 政策把 `risk` 当合法值，gate 却把非 `human_review` 一律映射 suppressed |
| `LLM-01` | `PIPE-03` | `llm` / `pipeline` | Pipeline 复用后 routing/usage 实例累计，串入下一份报告 |

> 去重算式：91 − 4 = **87** 独立 P1；与 MASTER 口径一致（第一波 54 + 第三波 33 = 87）。

## H.2 P0 全部 5 条（✅ 5/5 已修）

| # | ID | 标题 | 位置（快照，修复前） | 状态 | 一句根因 |
|---:|---|---|---|---|---|
| 1 | `R896-S4-01` | 分析记录详情把 record_id 当文件路径，任意 .json 可读（含配置里的 API Key） | app/server.py:5723-5736 (根因 src/report_pdf_r875.py:1422-1431) | ✅ 已修 | `record_id` 经 `&lt;path:record_id&gt;` 直接进入 `load_analysis_record`，`suffix=='.json' and is_file()` 即可当记录路径读取，未限制在报告目录内、未做 ID 合法性校验，任意本机 `.json`（含带 `api_key` 的配置）可被读出。 |
| 2 | `A-01` | combined_precheck 的 crop 工具复检直接重建 facts，已确认风险可被静默清空 | src/agents.py:1066-1080（核心 1075-1078） | ✅ 已修 | combined_precheck 的 crop 复检分支在第二轮 `_inspect_once` 后直接 `_facts_from_result` 重建 facts，没有像其它补检分支那样先 `_merge_precheck_results`，把首轮已 confirmed 的 ppe_missing 等事实覆盖清空。 |
| 3 | `W3-EXP-01` | record_correction 写入路径绕过 check_no_leakage：人工纠错一条 test 图即可把 test 样本 id/标签关系写进 experience.json | src/experience_dataset.py:808-840（对照 build():718-719；唯一调用 check_no_leakage 处） | ✅ 已修 | `record_correction()` 在 `build_experience()` 后直接写 `experience.json`，没有像 `build()` 那样调用 `check_no_leakage` 或做 test_ids 过滤，人工纠错一条 test 图即可把 test 样本 id 与标签关系写进经验包。 |
| 4 | `W3-LAB-01` | 中文别名按子串命中：无水硫酸铜被确认成硫酸，丙酮酸被确认成丙酮，乙醇胺被确认成乙醇 | src/lab_items.py:75-77, 480-482, 514-517 | ✅ 已修 | 中文别名走 `alias in text` 子串匹配、`_canonical_reagent` 也用 `alias in name` 兜底，没有词界/整名约束，短别名命中更长的另一化学名（无水硫酸铜→硫酸、丙酮酸→丙酮、乙醇胺→乙醇）。 |
| 5 | `W3-LAB-02` | VLM 自报名 + 任意一个含「瓶」的证据 + 库存名命中就确认试剂，且把 label_text 伪造成库存名 | src/lab_items.py:60-66, 590-607 | ✅ 已修 | VLM 试剂分支只要自报名命中库存、证据出现任意『瓶/容器』等泛词且 `label_text` 为空，就把 source 置为 inventory 并回填库存名；没有独立 OCR 标签或人工确认，`_reagent_observation_visible` 的门槛被泛词绕过。 |

> P0 修复证据索引（详见 MASTER §1、§3）：`R896-S4-01` → `SECURITY_FIX_S4-01_r896.md`（43 passed）；`A-01` → `FIX_A_AGENTS_r896.md`（821 passed）；`W3-EXP-01` → `FIX_W3_EXP_r896.md`（新 6 passed，相关 54 passed）；`W3-LAB-01/02` → `FIX_W3_LAB_P0_r896.md`（新 20 回归，相关 334 passed）。这些数字仅转述 MASTER，不是本附录重跑。

## H.3 P1 全部 91 条（按审计路分组）

> 状态列：`✅ 已修` 或 `dup → 主条目`（共 4 条 dup）。91 条原始 ID 全部有修复记录；去重后独立 87 条。标题上限 100 字，超出截为 99 字 + `…`；完整标题见配对 JSON。位置仍为修复前快照行号。

### H.3.1 agents｜规则/复核 Agent（agents.py）（P1 5 条，其中 dup 2）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `A-02` | 规则已 rejected 的项被复核 Agent 当成“新的驳回冲突”，默认路径也会写 needs_human_review | src/agents.py:1879-1887（v == 'rejected' 分支）, 1948-1950（_fallback_verdict） | ✅ 已修 |
| `A-03` | 任意 truthy 补漏结果都会把 reagent_rechecked 置真，标签区域不可见也能 confirmed | src/agents.py:1044-1048, 1092-1096, 478；下游 src/risk_rules.py:1758, 1799-1801 | ✅ 已修 |
| `A-04` | 复核/分析的 LLM severity 无白名单：任意字符串落地，非字符串可抛 TypeError 崩溃 | src/agents.py:1899-1901, 1762-1763, 1532-1555 | ✅ 已修 |
| `A-05` | 政策“全部可调”名不副实：41 个 params 中 26 个判定参数 gate 根本没读 | src/risk_policy_gate.py:85-268；src/risk_policy_profile.py:257-313；config/risk_policy_r746.json:14,20 | dup → R896-POLICY-01 |
| `A-06` | 政策把 risk 当合法值，gate 却把除 human_review 外的所有值映射成 suppressed | src/risk_policy_gate.py:128-130, 203-205, 219-222；src/risk_policy_profile.py:82 | dup → R896-POLICY-02 |

### H.3.2 bench｜成本预算 / benchmark（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `CT-01` | max_cost_usd_per_execution 没有消费者，预算门实际不存在 | src/cost_tracker_r885.py:4,562-619; app/server.py:4952; ui/index.html:4860 | ✅ 已修 |

### H.3.3 evidence｜扩展危害 gate / facts 证据适配（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-EV-01` | 扩展危害 gate：任一 hazard 字段 false 即 suppressed，其余 hazard 字段未观察也被判「无危害」 | src/extended_hazard_policy.py:813-815（missing_fields 构造 :737-740） | ✅ 已修 |
| `R896-EV-04` | facts_v2_guard：没有任何 flags/label/evidence 的裸对象也判 ok、needs_human=false；gateway 把它当「强候选」送 rule_reentry | src/facts_v2_guard.py:133-151,280-282；src/fact_candidate_gateway.py:142-184 | ✅ 已修 |
| `R896-EV-09` | facts_v2_rule_adapter 只会映射 items+reagent_checks：ppe_missing/flammable_near_heat/packaging_damage/co… | src/facts_v2_rule_adapter.py:158-197（只构造 items 行 :158-167 与 reagent_checks 行 :181-191） | ✅ 已修 |

### H.3.4 feedback｜反馈调优 / 自进化（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `FB-01` | 示例块把 auto_case 自动回路案例写成「来自你的复核反馈」，并去掉 origin/human_reviewed | src/feedback_tuning_r891.py:1080-1088,1136-1166,120,2041 | ✅ 已修 |
| `FB-02` | accuracy_optin 的「仅本机、不上传」同意被当作 feedback_tuning/外部模型调用同意 | src/feedback_tuning_r891.py:1921-1945,86,1996; ui/index.html:1451 | ✅ 已修 |
| `FB-03` | 回滚先还原规则库快照、后校验闸门：失败的回滚也把规则库改成了旧版 | src/self_evolution.py:1094-1102（校验 888-902） | ✅ 已修 |
| `FB-09` | feedback_tuning 全模块未接 UI/API/运行入口，用户实际用不到 | app/server.py（无引用）; src/feedback_tuning_r891.py:2117-2120,2180-2188:app/server.py:56-70 只 import self_evolution；grep feedback_tuning_r891 在 app/server.py 与 ui/index.html 均 0；CLI 注释 'AI is not wired yet'，run 固定 llm_call=None, write=False。 | ✅ 已修 |

### H.3.5 fusion｜时序 / 跟踪融合（twin）（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `TW-01` | 仿真窗口内未触发被写成「避免了触发」，本质是延迟被误报为消除 | src/twin.py:1071,1080-1081; src/twin.py:1108-1126 | ✅ 已修 |
| `TW-02` | _suggest_barrier 把第一个人的位置和半径最大的另一个危险源的中点当隔离栏位置 | src/twin.py:1027-1040 | ✅ 已修 |
| `TR-01` | restricted_area_entry 只在进入区域首帧判定；首帧 conf 低于规则阈值或 min_duration&gt;0 后永不补发 | src/tracking.py:813-826,844-858 | ✅ 已修 |

### H.3.6 llm｜LLM 调度 / 解析 / 提示模板（P1 5 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `LLM-01` | 同一 Pipeline 复用后 routing/usage 全量累积，历史调用混入本次报告并重复记账 | src/dispatcher_llm_r884.py:464-570; src/pipeline.py:225-241; src/runtime.py:101-176 | ✅ 已修 |
| `LLM-02` | extract_json 有多个围栏块时返回第一个而非文档承诺的最后一个 | src/llm.py:325-343（docstring 329-330；实现 335-337） | ✅ 已修 |
| `LLM-03` | 多图直连绕过 local_only 隐私策略，仍用 settings 的云端模型 | src/dispatcher_llm_r884.py:644-698（分流 692-698，直连 644-659，_build_direct_client 628-642）；交叉 src/agents.py:1216-1231,752-757；src/model_dispatcher_r880.py:808-809 | ✅ 已修 |
| `LLM-04` | 非法 SAFETY_MODEL_DISPATCH_POLICY 静默回退 auto（云端优先） | src/dispatcher_llm_r884.py:84,116-118,186,442 | ✅ 已修 |
| `PT-01` | 新建同名用户模板静默覆盖旧模板，UI 仍只提示已保存 | src/prompt_templates.py:383-407；ui/index.html:4057-4067 | ✅ 已修 |

### H.3.7 model｜模型调度器（dispatcher）（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-MD-01` | local_only 只信 kind==local、不校验 base_url host，远端地址可被当作本机端点收到图片 | src/model_dispatcher_r880.py:808-810, 587-605, 1169-1174, 723 | ✅ 已修 |
| `R896-MR-01` | model_roles 整套角色/预算治理未接任何运行时；配置 agents.roles 的 enabled=true 无效果、无提示 | src/model_roles.py:1-9, 25-27 | ✅ 已修 |

### H.3.8 pipeline｜主流水线 / 时域融合（P1 3 条，其中 dup 1）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PIPE-01` | r895 上传隔离后，默认 GUI 路径的告警防抖永远到不了阈值（告警候选在界面上不可达） | src/mainpath_wiring_r884.py; app/server.py; ui/index.html:mainpath_wiring_r884.py:485-493,862-866; server.py:3736-3739; ui/index.html:4506-4516 | ✅ 已修 |
| `PIPE-02` | CLI main.py analyze 绕过 r884 失败兜底/判官/防抖；模型失败仍显示「未识别到明确风险、待复核 0」 | src/main.py; src/pipeline.py:main.py:57-76; pipeline.py:211-214,862-1050（906-907,897） | ✅ 已修 |
| `PIPE-03` | PipelinePool 复用后 config.dispatch = llm.routing_summary() 是实例累计值，第二次报告串入第一次的 calls/attempts/usage/ro… | src/pipeline.py; src/dispatcher_llm_r884.py; src/runtime.py:pipeline.py:112-114,230,241; dispatcher_llm_r884.py:504-538; runtime.py:168-176（idle_ttl 300 在 108） | dup → LLM-01 |

### H.3.9 prefs｜偏好 / 通知 / 事件（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `PREFS-01` | Webhook 通知从未接线：notify_enabled/notify_webhook 只保存、全仓无生产调用，告警实际只落盘不发送 | src/notifier_r885.py:222-245；src/mainpath_wiring_r884.py:116-144；src/mainpath_orchestrator_r788.py:144,277-285；app/server.py:3731-3739 | ✅ 已修 |
| `PREFS-02` | EventStore 的 review=resolved 无法关闭 incident：适配器固定写 lifecycle="active"，状态机永远看不到 clear | src/incidents.py:118-125,140,314；src/events.py:26,399-436 | ✅ 已修 |

### H.3.10 profiles｜模型档案 / 密钥 / URL（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-PF-01` | _is_local_url 用字符串前缀/后缀判本机，127. 开头的公网域名可绕过无 Key 限制并进入 local_only | src/model_profiles_r888.py:115-120, 440-462, 1261, 1309-1312（同类 helper 另见 src/model_dispatcher_r880.py:1015-1020） | ✅ 已修 |
| `R896-PF-02` | 远程 http:// 端点被接受且无警告，API Key 与图片明文出网 | src/model_profiles_r888.py; src/model_gateway.py:profiles:193-222,445-446,1364-1389；gateway:742-746,433-437 | ✅ 已修 |
| `R896-PF-03` | API Key 明文落主文件与 .bak；Windows 下 chmod(0o600) 不设 ACL，本机 Users 可读 | src/model_profiles_r888.py:9-10, 507-528, 594-596, 664-670 | ✅ 已修 |

### H.3.11 review｜复核 / 编排（review）（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `ORCH-01` | rollback_to 只截断 ledger，heat/debounce/人审队列不回滚；队列锚点会指向被重写的新记录 | src/autonomous_risk_orchestrator.py:400-426,660-697,913-943,1169-1182 | ✅ 已修 |
| `SO-01` | 第二意见把 rejected（已判误报）用 downgrade/uncertain 改回 uncertain，属于状态升级 | src/second_opinion_review.py:12-21,1206-1246,1271-1282 | ✅ 已修 |

### H.3.12 rules｜风险规则 / 策略 gate（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RULES-01` | 试剂多个 confirmed 候选选主结论时 max(SEVERITY_RANK) 选反了，high 被 medium 盖掉 | src/risk_rules.py:1663（SEVERITY_RANK 定义见 :130） | ✅ 已修 |
| `R896-RULES-02` | “无明火/没有火焰”这类否定句被当成正在工作的明火热源，误报 confirmed high | src/risk_rules.py:408-409, 419-423 | ✅ 已修 |
| `R896-POLICY-01` | 41 个“用户可调”参数有 26 个没有任何消费者；改了能校验、hash 也变，但 gate 决策不变 | src/risk_policy_profile.py:257-313（PARAM_VALIDATORS）, :548-557；对照 src/risk_policy_gate.py:116-268 | ✅ 已修 |
| `R896-POLICY-02` | DECISION_POLICIES 明确允许 "risk"，但唯一消费者把非 human_review 一律当 SUPPRESSED，配置含义正好相反 | src/risk_policy_profile.py:82, :267, :285-286, :290；对照 src/risk_policy_gate.py:130, :205, :222 | ✅ 已修 |

### H.3.13 runtime｜作业运行时 / 流式慢任务（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-RT-01` | stale_超时不覆盖「缺失的下一帧」，时间线要等满窗口才推进 | src/job_runtime_r882.py:381-410,439-459,1266-1282 | ✅ 已修 |
| `R896-RT-02` | dispatcher 适配器不校验 schema：缺字段→ok/no-risk，字符串 risk_types→单字符 | src/job_runtime_r882.py:1495-1518 | ✅ 已修 |
| `R896-RT-03` | JobRuntime 无在飞超时/取消：stop() 阻塞，run() 的 drain() 可无限等 | src/job_runtime_r882.py:934-946,966-967,1204-1208,1110-1116 | ✅ 已修 |
| `R896-ST-01` | 慢任务无超时：VLM 挂死永久占住 _slow_pending 槽，慢路径可永久停摆且 close() 无限等 | src/streaming.py:849-863,904-908,850-853,472-495,481-483 | ✅ 已修 |

### H.3.14 server2｜服务端 API 2 / 模板 / registry（P1 1 条，其中 dup 1）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `S2-01` | 在「新建我的模板」里输入已有同名模板，会静默覆盖旧提示词正文，界面不警告也不给恢复入口 | app/server.py:1823-1854 | dup → PT-01 |

### H.3.15 server3｜服务端 API 3 / 版本 / 登记表（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S3-01` | 回滚到“曾生效的反馈来源版本”被当成草案撤回：接口报成功、当前版本没变 | app/server.py:4313-4344,4445-4450；src/self_evolution.py:1088-1093,439-457；ui/index.html:5952-5965 | ✅ 已修 |
| `R896-S3-02` | 试剂登记表并发读改写无锁且写入非原子：40 并发只留 30 条，损坏会被当空表 | app/server.py:4347-4399；src/lab_memory.py:73,82-96,124-165；src/main.py:382 | ✅ 已修 |

### H.3.16 server4｜服务端 API 4 / 记录 / benchmark（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S4-02` | 真实 benchmark 的 usage 被适配器写死为 None；tokens 恒 0，台账把估算写成已测（已知问题，确认） | app/server.py:5903-5914,5213-5226 (根因 src/llm.py:840-855,985-997) | ✅ 已修 |

### H.3.17 ui1｜UI 1 / 首屏、设置与豁免（P1 2 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI1-01` | 「高危实验」默认不勾选就静默豁免 PPE 缺失，且结果页从不回显被豁免项 | ui/index.html:1047-1052, 1055 (cross: ui/index.html:4515; app/server.py:3686-3691; src/ppe_exemption_policy.py:94-102) | ✅ 已修 |
| `UI1-02` | 「保留天数」没有任何运行时消费者，记录页也没有删除/清空入口 | ui/index.html:1441, 1448, 1509-1512 (cross: ui/index.html:5351-5360; scripts/cleanup_by_prefs_r885.py:8-14) | ✅ 已修 |

### H.3.18 ui2｜UI 2 / 总览、模型面板与版本（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI2-01` | 值班总览「需关注告警」用事件列表数组计数，筛选/分页/加载失败都会让它失真，可为 0 而全库有告警 | ui/index.html:2344-2361 | ✅ 已修 |

### H.3.19 ui3｜UI 3 / 上传、分析与 bbox（P1 3 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI3-01` | 选了被拒的文件后旧文件仍保持选中；再点「运行分析」会分析旧文件 | ui/index.html:4247-4268, 4458-4463, 4472-4475 | ✅ 已修 |
| `UI3-03` | 首屏「看接入指引 / 测试连接」用固定 260ms setTimeout 抢跑 loadSettings，会把空/旧表单当新配置去测试 | ui/index.html:4451-4456, 2368-2384, 2418-2435 | ✅ 已修 |
| `UI3-04` | 手改 bbox 数值校验失败时只写提示、不改 state.bbox；提交仍把旧框当新框发走 | ui/index.html:3639-3657, 3700-3715, 3606-3629, 3803 | ✅ 已修 |

### H.3.20 ui4｜UI 4 / 结果、记录与轮询（P1 6 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `UI4-01` | analysis_failed 时仍显示「分析已完成」/状态「已完成」，与红色「分析未完成」并存 | ui/index.html:5604（并 5601-5605、2136） | ✅ 已修 |
| `UI4-02` | 视频结果把「有风险帧数」写进「需要复核」指标，口径错位 | ui/index.html:5211（并 5203、1065） | ✅ 已修 |
| `UI4-03` | 轮询一次失败就丢弃仍在运行的任务句柄：无法恢复/停止，可重复发起付费任务 | ui/index.html:5036-5041、5177-5183、5323-5327（对照 app/server.py 5170-5262、5364-5384、5556-5643） | ✅ 已修 |
| `UI4-17` | 从「分析记录」点打开后桌面端停在场景分析页首，看不到已打开的结果 | ui/index.html:5362-5367（并 2070-2073、2091-2093） | ✅ 已修 |
| `UI4-18` | mock 分析：「未降级·尝试 0 次」的思考块与时间线「模型调用失败，已回退为规则默认等级」互相矛盾 | ui/index.html:5437-5441（对照 src/agents.py:1526-1526） | ✅ 已修 |
| `UI4-19` | 「最终判定：需人工复核」与单条原始 guard「auto_decision_allowed 是 · needs_human_review 否」并排，未说明哪个生效 | ui/index.html:5405-5431 | ✅ 已修 |

### H.3.21 video｜视频 / 监控流（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `VID-01` | 监控流 API 接受任意 URL / 本地路径：内网探测（SSRF）+ 任意本地视频抓帧外读 | src/stream_ingest_r876.py:445-462,464-487,535-546; app/server.py:5435-5437,5470-5489,5492-5516 | ✅ 已修 |

### H.3.22 w3_bridge｜持续学习 / YOLO 导出（P1 1 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-BR-01` | 导出 YOLO 数据集的 data.yaml 写 path: .：换个工作目录训练就找不到 images/train | src/continuous_learning.py:298-304（生成 data.yaml） | ✅ 已修 |

### H.3.23 w3_eval｜校准 / 评测 / 一致性 / 置信门（P1 10 条）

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

### H.3.24 w3_exp｜经验数据集 / few-shot / 消融（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EXP-02` | few-shot 报告把主结果的样本量、token 数与整段结论写死：--limit/换模型/换 modes 后报告正文与自己的表矛盾 | src/experiment_fewshot.py:540-542、620、759-762、795-798、805-813、820-823；写死常量 N_TOTAL=43/N_NORMAL=25 在 73-74 | ✅ 已修 |
| `W3-EXP-03` | score() 的 miss_rate 不把「失败的风险样本」算漏报，与它自己写的“失败算答错”及 per_class recall 口径相反 | src/experience_eval.py:188-199、221-227（missed 定义 226） | ✅ 已修 |
| `W3-EXP-04` | 消融的 full 其实只是 compact 截断包：16 条教训只有 8 条（6 条 misclassification 只留 1 条），meta 却记 16 条“全部纠错教训” | src/experience_ablation.py:119、145、288-330；src/experience_dataset.py:410-415（compact 截断） | ✅ 已修 |
| `W3-EXP-05` | evolution_v2._read_reports 不递归、用文件名而非 report.sample_id、不剥时间戳：传给它的“评测目录”常返回 0 份报告，闸门静默 hold | src/evolution_v2.py:59-80（glob 73、文件名取 id 78）；对照 src/evaluate.py:57-116、105-116 | ✅ 已修 |

### H.3.25 w3_lab｜试剂 / 实验室物品 / PPE（P1 8 条）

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

### H.3.26 w3_misc｜区域 / 证据规则 / 登记表（P1 4 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-MISC-01` | 中文「不确定/未知在通风橱1」不判 unknown，返回 0.85 置信的 fume_hood_1，可被传感器融合当同区佐证 | src/zone_registry.py:26-29,190-191,212-214 | ✅ 已修 |
| `W3-MISC-02` | R1 的 NEAR 词表不含乙醇/丙酮/易燃液体，「用酒精灯直接加热盛有乙醇的烧杯」被当「规范加热」降 uncertain | src/evidence_rules.py:18-20,50-52 | ✅ 已修 |
| `W3-MISC-03` | apply_rules 不看当前状态：已 rejected 的误报被「降级」复活成 uncertain 并 needs_human_review=True | src/evidence_rules.py:81-86,114-124 | ✅ 已修 |
| `W3-MISC-04` | 登记表子串匹配无词界：「硫酸」命中「硫酸铜/硫酸钠」，「乙醇」命中「乙醇胺」 | src/lab_memory.py:280-304（关键 292、298） | ✅ 已修 |

### H.3.27 w3_shadow｜影子账本 / 传感器融合 / 预测（P1 6 条）

| ID | 标题（≤100 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-SH-01` | frame_meta 深度限制直接把容器 str()：达到深度 6 的 mapping 内 forbidden 键不再过滤而泄漏 | src/autonomous_risk_shadow.py:152-190（关键 178-187） | ✅ 已修 |
| `W3-SH-02` | rollback_to 先截断 ledger 再读 queue；queue 损坏时返回失败但 ledger 已回卷，造成三份状态不一致 | src/shadow_evidence_store.py:643-728（关键 684-709） | ✅ 已修 |
| `W3-SH-03` | verify_ledger 默认 recover_tail=True 会先删掉损坏的 ledger 尾行再验链，篡改/损坏可得到 ok:true；rollback 也先 recover 再验链（r8… | src/shadow_evidence_store.py:116-148,301-309,643-665 | ✅ 已修 |
| `W3-SH-04` | 视觉融合把 candidate/warning 等未确认状态当作『强证据』，可把高传感器报警升为 confirmed | src/sensor_fusion.py:315-320,469-473,520-531；src/evaluate.py:43-47 | ✅ 已修 |
| `W3-SH-05` | 只要存在任意一个正常传感器事件，未关联的视觉风险就完全不再生成（inferred_risks 消失） | src/sensor_fusion.py:644-653,556-566 | ✅ 已修 |
| `W3-SH-06` | risk_forecast 仍只 glob 顶层报告并覆盖同名 sample：Web 会话子目录报告全部漏读，训练/评估静默当 0 样本 | src/risk_forecast.py:561-565,686-693；对照 src/evaluate.py:92-116 | ✅ 已修 |

> `server1` 路无 P1（7 条全为 P2），故 H.3 未单列该路；其条目见 H.4。

## H.4 P2 全部 334 条（按审计路分组，精简表）

> **统一状态：未逐项修 / 少量顺带。** P2 多数未逐项动，只有部分随修复批次顺带；本表不逐条判定或标注哪条已修，也未对原结论逐条复核。下表短标题上限 60 字（超出截为 59 字 + `…`），完整标题见 JSON；位置为修复前快照行号。P2 原条目仍是当时快照的审查结论。

### H.4.1 agents｜规则/复核 Agent（agents.py）（P2 5 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `A-07` | 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence | src/agents.py:1450, 1458-1465；src/tools.py:92 | 未逐项修 / 少量顺带 |
| `A-08` | 障碍物不确定占位只写进 facts 不写进 result，后续任意补漏合并即丢失 | src/agents.py:897-925, 981-982, 1004-1005, 1016-1018, 1044-1050 | 未逐项修 / 少量顺带 |
| `A-09` | legacy 的 PPE 预检查被包在 tools 开关里：关工具就连 ppe_check 一起静默跳过 | src/agents.py:1206-1227 (esp. 1223)；configs/strategy_current.json:41；src/pipeline.py:151 | 未逐项修 / 少量顺带 |
| `A-10` | risk_policy_gate --show-policy-hash 只声明未实现，单独使用还报缺 --candid… | src/risk_policy_gate.py:332-347 | 未逐项修 / 少量顺带 |
| `A-11` | 主动关闭 analysis LLM 被 legacy 报告成“模型调用失败”，制造假故障审计 | src/agents.py:1524-1526, 1676-1680 | 未逐项修 / 少量顺带 |

### H.4.2 bench｜成本预算 / benchmark（P2 17 条）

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

### H.4.3 evidence｜扩展危害 gate / facts 证据适配（P2 12 条）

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

### H.4.4 feedback｜反馈调优 / 自进化（P2 8 条）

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

### H.4.5 fusion｜时序 / 跟踪融合（twin）（P2 13 条）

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

### H.4.6 llm｜LLM 调度 / 解析 / 提示模板（P2 9 条）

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

### H.4.7 model｜模型调度器（dispatcher）（P2 16 条）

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

### H.4.8 pipeline｜主流水线 / 时域融合（P2 9 条）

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

### H.4.9 prefs｜偏好 / 通知 / 事件（P2 12 条）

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

### H.4.10 profiles｜模型档案 / 密钥 / URL（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-PF-04` | 仅补写默认端口 :443 被误判为换源站：旧 Key 被清空并停用，.bak 中旧 Key 也被抹掉 | src/model_profiles_r888.py:166-175, 962, 982-986, 1029-1030, 1044-1046 | 未逐项修 / 少量顺带 |
| `R896-PF-05` | 首次迁移失败也写空档案文件，修好旧配置后永不自动重试 | src/model_profiles_r888.py:686-690, 699-720 | 未逐项修 / 少量顺带 |
| `R896-PF-06` | 统筹调度 AI / orchestrator 用途只存不用，全生产代码无消费者（UI 已明示暂无消费端） | src/model_profiles_r888.py:5-7, 59；ui/index.html:1404；src/feedback_tuning_r891.py:1773-1786；src/dispatcher_llm_r884.py:255-285 | 未逐项修 / 少量顺带 |
| `R896-PF-07` | add_user_model(registry=[...]) 不修改调用方列表也不落盘，返回成功却静默丢注册 | src/model_gateway.py:216-225, 796-816 | 未逐项修 / 少量顺带 |
| `R896-PF-08` | check_health 只擦 detail，恶意 /models 把 Key 回显成模型 id 时进入 endpoi… | src/model_gateway.py:347-357, 440-452 | 未逐项修 / 少量顺带 |
| `R896-PF-09` | r883 仍存在：save_registry 固定 .tmp 且无锁；并发 add_user_model 丢注册/报… | src/model_gateway.py:189-199, 796-815 | 未逐项修 / 少量顺带 |
| `R896-PF-10` | r883 仍存在：_models_url 不处理 query/fragment，带参数 baseURL 拼出错误健康检… | src/model_gateway.py:255-275 | 未逐项修 / 少量顺带 |

### H.4.11 review｜复核 / 编排（review）（P2 11 条）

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

### H.4.12 rules｜风险规则 / 策略 gate（P2 11 条）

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

### H.4.13 runtime｜作业运行时 / 流式慢任务（P2 11 条）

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

### H.4.14 server1｜服务端 API 1（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `R896-S1-01` | validate_llm_base_url 仅字面量判断，私网/回环可绕过（r883 P2-15 仍存在） | app/server.py:1302-1317 | 未逐项修 / 少量顺带 |
| `R896-S1-02` | _pending_review_count 与 EventStore 复核队列口径仍不一致（r883 P2-8 仍存在） | app/server.py:978-1001 | 未逐项修 / 少量顺带 |
| `R896-S1-03` | _sanitize_note 漏打码中文紧邻的盘符路径与 UNC 路径 | app/server.py:888-895 | 未逐项修 / 少量顺带 |
| `R896-S1-04` | config 不可读时用户模型仍可编辑（can_toggle=True），点击必然 409 | app/server.py:1169-1170,1194-1196 | 未逐项修 / 少量顺带 |
| `R896-S1-05` | 「我的模型」未按 runtime 规则过滤 capabilities / fusion_source，纯文本模型被当成… | app/server.py:1215-1291 | 未逐项修 / 少量顺带 |
| `R896-S1-06` | registry 用户模型的 kind 被改成 "user"、status 另算，可用性与 runtime 相反 | app/server.py:1270-1284 | 未逐项修 / 少量顺带 |
| `R896-S1-07` | 事件入库失败只在内存响应里，报告写盘后再塞 event_error；仅启动时 sync，重启前不自愈（r883 P2-… | app/server.py:1497-1498（联动 3808-3813, 3833-3836） | 未逐项修 / 少量顺带 |

### H.4.15 server2｜服务端 API 2 / 模板 / registry（P2 12 条）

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

### H.4.16 server3｜服务端 API 3 / 版本 / 登记表（P2 8 条）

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

### H.4.17 server4｜服务端 API 4 / 记录 / benchmark（P2 14 条）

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

### H.4.18 ui1｜UI 1 / 首屏、设置与豁免（P2 15 条）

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

### H.4.19 ui2｜UI 2 / 总览、模型面板与版本（P2 10 条）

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

### H.4.20 ui3｜UI 3 / 上传、分析与 bbox（P2 14 条）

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

### H.4.21 ui4｜UI 4 / 结果、记录与轮询（P2 17 条）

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

### H.4.22 video｜视频 / 监控流（P2 18 条）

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

### H.4.23 w3_bridge｜持续学习 / YOLO 导出（P2 15 条）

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

### H.4.24 w3_eval｜校准 / 评测 / 一致性 / 置信门（P2 18 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EV-11` | 外部一致性实验的“逐模型预测分布”用全部成功调用计数，不按主结果的 complete-case ids 过滤，分母与… | src/external_agreement.py:385-389, 407-414 | 未逐项修 / 少量顺带 |
| `W3-EV-12` | evaluate 的 --names 不校验数量/唯一性：同名实验（或同为 reports 的目录）在 out-jso… | src/evaluate.py:664-676 | 未逐项修 / 少量顺带 |
| `W3-EV-13` | TOOL_MANIFEST 明说“没有 reason 的申请会被视为无效”，execute_all 却照常执行并 ok… | src/toolkit.py:49-50, 171-182 | 未逐项修 / 少量顺带 |
| `W3-EV-14` | read_text 的 min_score 只在第一次创建 OCR 引擎时生效，后续请求换阈值被静默忽略 | src/toolkit.py:268-275 | 未逐项修 / 少量顺带 |
| `W3-EV-15` | crop_region 对带 alpha 的 PNG 截图必崩：RGBA region 直接 save 成 JPEG | src/toolkit.py:209; src/tools.py:280-285 | 未逐项修 / 少量顺带 |
| `W3-EV-16` | toolkit 的通用 COCO 回退权重硬编码 D:\XHHinfo\relate-sandbox 绝对路径，换机/… | src/toolkit.py:540-543 | 未逐项修 / 少量顺带 |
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

### H.4.25 w3_exp｜经验数据集 / few-shot / 消融（P2 7 条）

| ID | 短标题（≤60 字） | 位置（快照） | 状态 |
|---|---|---|---|
| `W3-EXP-06` | record_correction 不更新 manifest.json：每次纠错后 manifest 的 sha256… | src/experience_dataset.py:808-840（对照 build() 的 manifest 写入 748-795、summary() 843-863） | 未逐项修 / 少量顺带 |
| `W3-EXP-07` | stratified_limit 不保证数量：--limit 1~5 实际返回 6 条，limit=16/20 返回… | src/experience_eval.py:76-103（配额 92-99、切片 100-103） | 未逐项修 / 少量顺带 |
| `W3-EXP-08` | experience_eval.render_markdown 写死「分母恒为 43」「全部 6 类」「43 张图里多… | src/experience_eval.py:342-346、401-402 | 未逐项修 / 少量顺带 |
| `W3-EXP-09` | evolution_v2._macro_f1 把 RISK_TYPES 写死成 5 类（漏掉白名单里的 packagi… | src/evolution_v2.py:36-43、226-244、265-276；对照 src/evaluate.py:41、293-303、344-346 | 未逐项修 / 少量顺带 |
| `W3-EXP-10` | few-shot 的配对 bootstrap 先丢掉所有失败行再算 CI/verdict，和表格 accuracy（失… | src/experiment_fewshot.py:847-891（860-868 过滤 ok、取交集）；对照 score()（experience_eval.py:195-198） | 未逐项修 / 少量顺带 |
| `W3-EXP-11` | experience_eval._verdict 的显著性闸门只看 accuracy CI：McNemar 显著仍写「… | src/experience_eval.py:525-537（对照 401 的说明、389-390 的调用） | 未逐项修 / 少量顺带 |
| `W3-EXP-12` | build_correction_records 文档承诺的 image_available 字段从未输出，纠错集也没… | src/experience_dataset.py:638-664（docstring 642-643） | 未逐项修 / 少量顺带 |

### H.4.26 w3_lab｜试剂 / 实验室物品 / PPE（P2 9 条）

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

### H.4.27 w3_misc｜区域 / 证据规则 / 登记表（P2 17 条）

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

### H.4.28 w3_shadow｜影子账本 / 传感器融合 / 预测（P2 12 条）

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

## H.5 机器可读版与复核说明

- 配对 JSON `RETRO_APPENDIX_FINDINGS_TABLE_r896.json` 的 `findings` 为 430 条：`id`、`level`、`type`、`route`、`route_theme`、`title`（完整）、`location`（快照）、`status`、`status_text`、`duplicate_of`（仅 dup）、`root_cause`（仅 P0）。`summary` 含按等级/类型/审计路统计及 4 组重复对。
- `status` 取值：P0/P1 主条目为 `fixed`；4 个重复 P1 为 `duplicate`（`duplicate_of` 指主条目）；P2 全部为 `p2_not_individually_fixed`。
- 统计与 MASTER §0/§6 对齐：430 行、5/91/334、28 路逐路计数一致；原始 ID 唯一 430 个，同题重复为 4 对不同 ID。
- 本附录未改动其它项目文件、未改代码、未 commit；所有「已修」状态均转述 MASTER / 各 FIX 文档，不表示本附录重新验收。

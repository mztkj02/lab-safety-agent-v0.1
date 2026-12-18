# 超越固定 4 环节的架构候选（可落地 / 可验证版）

- 分支 / HEAD：`1218noon` / `0a92a32`（审计基线 `466a2cf`、修复提交 `50eb060` 为对照）
- 任务：`task-32`；范围：只写本文件；**未写代码、未调 API、未跑 blind_v1、未提交 git**
- 性质：**架构调研与提案**。本文不含任何新实验结果；所有数字均为引用既有报告，附口径。

## 0. 口径与不变量（先声明，后文所有数字遵守）

1. **本文不改整体结论**：整体 **NO-GO 未变**；`evaluation_status = pending_api_evaluation / approved=false`（`configs/strategy_current.json`）。任何候选架构都不构成放行依据。
2. **临时标签非金标**：`real_ehs_blind_v2` 147 条为**临时标签**（`freeze_eligible=false`、`authorization_status=pending_permission`、`is_gold=false`），只可用于分诊与一致性观察，不得当验收金标（`reports/fusion/swarm_blindv2_integrity.md`）。
3. **`real_ehs_blind_v1` 已消费**：19 张、已冻结、已跑过一次；**不得用于调参或回归**（`reports/risk_parallel/reagent_recall/BLIND_V1_FN_ANALYSIS.md`）。本文只把它当**失败画像**读。
4. **指标层级**：blind_v1 与 normal30 报告均声明「无 track ID，只报 sample-level，不计算 event-level」。本文所有召回/漏报均为**样本级**。
5. **dev 集数字是方向性证据**：A/B 两组都是参与过迭代的 dev 集、单次运行、无置信区间显著性（`reports/fusion/AB_MEASUREMENTS.md`）。
6. **派生统计标注**：§1.3–§1.5 是我**从冻结报告产物重新统计**得到的，口径写在各处；不是官方指标文件里的数字。
7. **不编造实验**：所有"最小可试实验"都是**待做**的提案，标注了预期观察项，**没有声称任何结果**。
8. **"新能源"不适用**：全仓 `reports/**.md` 检索「新能源/电池/锂电/储能」**0 命中**；本文不把它当作当前失败面来编。

## 1. 现行 4 环节的真实基线（提案的靶子）

### 1.1 代码级链路（HEAD `0a92a32`）

`PerceptionAgent._run_combined`（单次 mega-prompt，1 次 `perception_combined`）→ 可选 `perception_obstruction` / `perception_flammable` / `perception_confidence_repair` / `perception_combined_followup` → `risk_rules.evaluate_risk`（**唯一默认判定者**）→ `EvidenceReviewAgent` 阈值复核 + `_finalize_rule_arbitration`（单链 arbitration）→ 后置：`evidence_rules` / `evidence_recheck` / `ppe_zoom`+goggles veto / `focused_review` → `_temporal_fuse` → `sensor_fusion` → 落盘。
（来源：`reports/fusion/pipeline_role_audit.md` §2–§3、`src/agents.py`、`src/pipeline.py`。）

**4 环节 = 感知出 facts → 规则判状态 → 阈值复核 → 确定性仲裁。** 其设计前提是「facts 齐了，规则就能判」。

### 1.2 失败画像（引用，非新实验）

| 口径 | 数值 | 来源与限制 |
|---|---|---|
| blind_v1（19 张真实 EHS，全正例，已消费） | TP 11 / FP 5 / FN 8；样本漏报率 **42.11%**；条件召回 **57.89%**；Macro F1 **0.7333**（95% CI 0.451–0.900）；Micro F1 0.6286；弃权 5/19（26.32%）；误报样本 4；告警率 68.42% | `reports/risk_parallel/real_ehs_blind_v1/metrics.md` + `reports/release_next/evidence/blind_v1_metrics.json`。每类仅 3~5 正例，CI 重叠时不得声称谁更好 |
| blind_v1 分类别 | `flammable_near_heat` 4/1/1（支持 5）；`reagent_management` **7/0/7（支持 14）** | 同上；reagent 是主要漏报池 |
| blind_v1 成本 | 均 **63.37 s/样本**、**4.16 次模型调用**、**0 次工具调用**、共 79 次调用 | 同上 |
| normal30（30 张全正常） | 正常误报率 **10.0%**（3/30）、弃权 23.3%、告警 10.0%；均 41.47 s/样本、4.3 次调用 | `reports/risk_parallel/normal30_secondopinion/comparison.md`（sample-level） |
| dev A/B（方向性） | normal dev 30 → FPR 10.0%、alert 13.3%、弃权 26.7%；real EHS clear dev 19 → 0 漏报、Macro F1 0.900 | `reports/fusion/AB_MEASUREMENTS.md`；dev 集、单次、无显著性 |
| focused 历史探针 | 43 图 20TP/0FN/10FP → **入链 7FP、正常误报 30.4%** | `reports/fusion/orchestration_model_design.md` L13；**不宜全开** |
| 43 图 dev 专项 | v1 18 正例 12/5/6（条件漏报 33.33%、正常误报 16.00%）；v2 22 正例 13/4/9（40.91%、9.52%）；4.14 调用/37.32 s | `reports/risk_parallel/REPORT.md` §1 |
| canary | 2 张**合成图**，Gate A 2/2 PASS，7 次 HTTP、22 272 tokens、50.7 s | `reports/fusion/real_vision_canary.md`；**是链路健康检查，不是准确率**，非完整 Gate B |

### 1.3 【关键发现 A】blind_v1 的 11 个 TP 里，**9 个只由 `focused_review` 旁路产出**

*口径（我的派生统计）*：逐张读 `reports/risk_parallel/real_ehs_blind_v1/multi/*_report.md`，按「状态：confirmed」块抽取 `risk_type` + `规则 ID`，与 `real_ehs_blind_v1_labels.csv` 对齐。

| 来源 | 命中样本 | 数量 |
|---|---|---|
| `FOCUSED-DS-*`（第二模型直出 confirmed） | 001, 003, 010, 011, 014, 016, 017, 018, 019 | **9 / 11 TP** |
| `RR-*`（确定性规则） | 006, 009 | 2 / 11 TP |
| 无 confirmed | 002, 004, 005, 007, 008, 012, 013, 015 | 8 = 全部 FN/误报样本 |

- 分类别：`flammable_near_heat` 4 个 TP **全部**来自 focused；`reagent_management` 7 个 TP 中 5 个来自 focused、2 个来自规则。
- **含义**：确定性 4 环节在真实盲测上的样本级召回只有 **2/19 ≈ 10.5%**；召回几乎全部寄生在一条**已被审计判为 BLOCKER 的旁路**上。

### 1.4 【关键发现 B】`50eb060` 已把这条旁路封为 `uncertain` → 按构造召回会塌

*口径（推断，未重跑）*：`git show 50eb060 -- src/focused_review.py` 显示 focused 命中现在固定产出 `status="uncertain"`、`severity="uncertain"`、`needs_human_review=True`、`review_verdict="second_opinion"`；同时 `configs/strategy_current.json` 的 `evidence_rules` 由 `[]` 改为 `["R1","R2"]`。
**推断**：若按 HEAD `0a92a32` 重跑 blind_v1，上述 9 个 focused-only TP 将变成 uncertain/弃权，样本级 TP 会从 11 掉到 **2**，弃权率从 26.32% 升到 ~73.7%。
**这是基于报告产物 + 代码 diff 的推断，不是实测**，必须在 shadow 上先验证再写进任何结论。
**含义**：当前设计在「审计合规 ↔ 召回」之间做了一次**未经量化的一次性交换**；架构问题不是「环节不够」，而是**第二意见的证据没有回流到规则层**。

### 1.5 【关键发现 C】「主动取证」在链路上是**死代码**

*口径（我的派生统计）*：blind_v1 `avg_tool_calls = 0.0`、normal30 `avg_tool_calls = 0.0`。代码里 `crop_region` 已实现（`src/toolkit.py:187`），`agents.py:501` 保留 `crop_region` 请求、`agents.py:1066-1080` 执行后带裁剪图重跑一次——但触发完全依赖 VLM **主动在 `tool_requests` 里申请**，而 mega-prompt 只写「只有局部细节看不清时才申请」。实测中它**从未触发**。
**含义**：blind_v1 的 5 个 reagent FN（002/005/007/013/015）恰恰是「细节看不清」类样本（标签模糊 / 无目标容器 / 设备家具为主），**这正是 crop + 定点重问该上场的场景，但通道从未打开**。

### 1.6 并行任务的独立根因读数（互补，不冲突）

`task-34`（`reports/fusion/failure_data_plan.md`）对 blind_v1 8 个 FN 的独立归因：**①VLM 感知遗漏 4/8（容器/火焰/加热设备完全未检出）②规则身份门误杀 2/8（`label_precheck` 可信但 name 含「未确认」被降级）③错类 1 ④GT-fact 冲突 1**。
**关系**：task-34 讲的是「facts 层为什么缺」；本文 §1.3–1.5 讲的是「**谁**把这些 facts 变成了 confirmed」。两条合起来指向同一个架构缺口：**facts 层缺 + 第二意见被隔离**。

### 1.7 现行 4 环节真正缺的东西（一句话）

4 环节假设「**一次性**、**全量**、**单帧**地把所有事实一次问全」。而 real EHS 的真实形态是：**同一张图里有 5~8 个容器、每个容器要单独问标签状态；热源与可燃物要单独问距离；人要单独问 PPE**。一次性 mega-prompt 必然漏；漏了就直接沉到 uncertain；补漏靠的是一条会 FP 的旁路。

---

## 2. 候选架构 / 增量模式（8 个，可组合）

> 每个给：核心机制与数据流 → 解决当前哪个具体问题 → 与现行 4 环节的差异/为何可能更好 → 模型/数据/时延成本 → 验收指标（dev / 盲测 / 人工）→ 失败模式 → 1 周内最小实验。

### A1 假设驱动验证（Hypothesis-Driven Verification, HDV）★核心推荐

- **一句话**：不再问「图里有什么风险」，而是**先由规则/上一轮不确定项生成待验证假设**，再让第二模型**逐条回答能否证伪该假设**，答案作为**结构化 facts 回灌 `evaluate_risk`**。
- **机制/数据流**：`facts → evaluate_risk → 假设集 H（每条含 `risk_type + 待证事实槽位`）→ 第二模型对每条假设回结构化槽位（例：`containers[{liquid_visible,label_status,identity_confirmed}]`）→ **facts 合并** → `evaluate_risk` 重算 → 仲裁 → 结论`。
- **解决的具体问题**：§1.3 的 9/11 召回寄生在旁路；§1.4 的旁路封堵后召回塌陷；§1.6①感知遗漏 4/8。**把 focused 的召回能力搬进规则层，而不是删掉它。**
- **与 4 环节的差异**：4 环节里复核 = 「看已有结论是否降级」；HDV = 「按假设去补事实」。仲裁仍是唯一终裁者（合规不破），但**证据入口从「模型直写结论」变成「模型填槽位」**。
- **成本**：第二模型调用 1~2 次/样本（现 `focused_review` 已具备该通道：`commandcode.ai` + `deepseek-v4.1-flash`，可指向异 provider）。时延 +8~15 s/样本（blind_v1 基线 63.37 s → ~75 s）。
- **验收指标**：dev（`real_ehs_clear_verified_labels` 19 + `normal30_secondopinion_labels` 30）：**Δrecall ≥ +0.10 且 ΔFPR = 0**（正常集 FPR 不高于 10.0% 基线）；盲测：`reagent_management` 条件召回 ≥ 0.70（task-34 设的停止条件）；人工：≥90% 的 confirmed 能追溯到「假设 → 槽位答案 → 规则」。
- **失败模式**：①第二模型同源自证（现有全部角色共用一个 `self.llm`，focused 需异 provider 才算独立，`src/model_roles.py:assess_independence` 已实现该判定）；②假设集由规则生成 → 规则盲区进不了假设集（**必须允许 open-vocab 假设入口**）；③槽位答案被模型编造（需 `confidence` + `validation_error` 归零机制，沿用 `_sanitize_row`）。
- **最小实验（1 周内）**：**不改主线**。用 blind_v1 冻结报告的 `facts` + 既有 `focused_review` 原始回答（`focused_gate_probe/real_ehs_reagent_results.json` 已有 per-container 结构化输出，15 张里 4 张 hit），离线做「假设→槽位→规则重算」回放，看 9 个 focused-only TP 有几个能被规则路径重新捞回。**只读回放，不调 API、不改 src。**

### A2 主动取证（Active Evidence Acquisition：crop / zoom / OCR 定点重问）

- **一句话**：让「看不清」变成一次**受预算约束的取证动作**（裁剪放大 + 定点重问 + OCR），而不是一次 `uncertain`。
- **机制/数据流**：`不确定项（含 bbox 或 image_sha256） → 取证计划（裁剪哪块、问哪个槽位） → crop/zoom → 新图 + 原图并喂 → 结构化事实补充 → 回灌规则`。
- **解决的具体问题**：§1.5（0 次工具调用，死代码）；blind_v1 5 个 reagent FN（标签模糊/无标签小瓶）；`flammable_near_heat` 的距离不可靠（`reports/risk_parallel/REPORT.md` §8.1：02 缺可靠热源—纸卷距离、03 缺独立可燃物）；PPE 俯视样本（头部裁剪未稳定返回结论）。
- **与 4 环节的差异**：4 环节把「证据不足」直接输出为 `uncertain`；A2 把「证据不足」变成**一次可审计的取证任务**，并有明确的成本上限。
- **成本**：每样本 ≤2 次额外视觉调用（`MAX_IMAGES_PER_CALL=4`、`max_tool_rounds=1` 已有约束），时延 +5~12 s；本地 OCR（`D:\XHHinfo\ocr.py`，RapidOCR 离线）零 API 成本。
- **验收指标**：dev：针对 19 张 clear dev + blind_v1 中「不可判定」子集，**取证后 uncertain 率下降 ≥ 20%（相对）且 FPR 不升**；盲测：不可判定标签比例（blind_v1 当前 0，但弃权 26.32%）与召回同时改善；人工：每次取证都能指出「看了哪块、看到什么、因此哪个槽位变了」。
- **失败模式**：①裁剪把关键上下文切掉（crop 后要保留原图并置 context）；②取证循环变成「多问几次直到答 yes」（需每样本硬预算 + 单调约束：取证次数不可由模型自选）；③`crop_region` 实际返回图与请求不符（`toolkit.py` 已有 ok/失败分支，需在审计里留 `crop_bbox`）。
- **最小实验（1 周内）**：**只读**复算 blind_v1 的 `multi/*_report.json` 里 `tool_calls.jsonl` 与「事实缺口」样本的对应关系，产出一张「哪 5 个 FN 若 crop 可解 / 哪 2 个不可解」的人工判定表；若 ≥3 个可解，再在 dev 上做一次受控 crop 探针（需 lead 批准 API）。

### A3 开放词表检测 + 关系推理（Open-Vocab Grounding + Relation Reasoning）

- **一句话**：用**开放词表检测器**先把「所有容器/热源/可燃物/人体」框出来（而不是问 VLM「图里有什么」），再让 VLM 只做**框之间的关系推理**。
- **机制/数据流**：`检测器（YOLO/RF-DETR + OCR） → 实例级 object table（bbox + 类别 + OCR 文本 + 材质） → VLM 关系判定（谁挨着谁 / 是否接触 / 是否同台面 / 是否在实验区） → 关系 facts → 规则`。
- **解决的具体问题**：§1.6①「容器/火焰/加热设备**完全未检出**」（这是**枚举/检出**问题，不是**判断**问题，prompt 再怎么改也补不齐）；`reagent_management` 14 支持数里 7 FN；`relations` 里 `distance_cm` 不可靠。
- **与 4 环节的差异**：4 环节把「存在性」和「关系」都交给同一个 VLM 一次输出；A3 把**存在性交给检测器（可枚举、可复核、可漏检统计）**，VLM 只判关系（判错不改检出率）。仓库已有 `lab_yolo.py`、`rfdetr_ab/`、`sahi_val/`、`tiled_yolo/` 等基础。
- **成本**：本地检测器推理（已有 `lab_items_yolo.pt` 219 MB、`yolo26m.pt`）；VLM 关系判定 1 次（可比现在**更少**，因为不必让它做全量描述）。时延不一定增加（可能持平或下降）。
- **验收指标**：dev：**容器召回率**（GT 容器被检出比例）作为新指标先建后测；盲测：`reagent_management` 条件召回 ≥0.70；人工：检出漏检表（哪张图漏了哪个容器、为什么）。
- **失败模式**：①开放词表检测器在**真实 EHS 低分辨率图**上召回远低于合成图（必须先在 blind_v1 19 张上测「容器检出率」，不要假设 YOLO 学过 EHS 柜子）；②框到实例的**身份**仍需 OCR/登记���，检测器解决不了「这是不是试剂」；③小目标/遮挡漏检 → 反而更容易 FP（把不确定的东西框成确定对象）。
- **最小实验（1 周内）**：**只读**跑现有检测器在 blind_v1 19 张上的输出，与 GT「试剂柜/化学品存放问题」粗标签对照，人工标出「画面里到底有几个容器」，产出**容器级检出率基线表**（这正是 task-34 说的「感知遗漏 50%」的量化入口）。

### A4 双模型分歧作为不确定性（Disagreement ≠ Vote）

- **一句话**：两个**独立**模型不一致时，**分歧本身就是不确定性的度量**，输出 `uncertain + 人审`，而不是投票取多数、也不是取 confidence 高的。
- **机制/数据流**：`主模型 facts + 异 provider 第二模型 facts → 对齐到同一「假设×槽位」网格 → 逐槽位比较（一致 / 分歧 / 单方缺） → 分歧槽位 → escalation`。
- **解决的具体问题**：§1.3 的旁路 9 个 TP **同时带来 3 个错类 FP**（`reagent_management→spill/flammable/food` 各 1，`blind_v1_metrics.json:confusions`）与 `focused` 历史 **7FP / 正常误报 30.4%**；§1.4 的召回/合规交换。分歧映射能**直接定位「哪一条事实不可信」**，而不是整条结论二选一。
- **与 4 环节的差异**：4 环节的仲裁是**单链**（`arbitrate_findings` 默认不在链上；`pipeline_role_audit` §6 已指出）；A4 明确引入**双模型同题对照**，把仲裁输入从「两个 finding」换成「两张事实表」。
- **成本**：2 倍视觉调用（主 + 独立第二模型）；`src/external_agreement.py` 已实现**无金标**的一致性度量（Fleiss' κ、Δ非 normal 比例），可**直接复用**，不必自研统计。
- **验收指标**：dev：分歧样本的 **uncertain 命中率**（分歧→人工，与人工金标一致率 ≥0.8）；盲测：盲测集上分歧标记的 **ECE/可靠性**（先建分箱校准曲线）；人工：人审队列按分歧排序的**命中率**（Top-10 里真问题占比）。
- **失败模式**：①两个模型共享同源/同族 → 「分歧」是噪声不是信号（必须用 `assess_independence` 卡口：异 provider + 异 host + 异族 + 异凭据组）；②分歧率过高 → 全变 uncertain，系统失去可用性（要设「分歧→uncertain」的比例上限）；③模型间差异是**风格差异**不是事实差异（需对齐到槽位级而不是自由文本级）。
- **最小实验（1 周内）**：**零 API**。用 `src/external_agreement.py` 的既有度量，在 `reports/real_ehs_blind_v2_adjudication/` 的 **147 条临时标签 + 105 条争议**上算一次一致性画像：双人标注分歧率 28.6%（三分类完全一致）/ 53.7%（二分类）——**注意这测的是人，不是模型**，只用来判断「一致性度量这套工具链可复用」，不得当模型分歧数据。

### A5 选择性升级级联（Selective Escalation Cascade）

- **一句话**：**便宜模型先筛，只在"可能有问题且不确定"的少数样本上花贵模型的钱**，并把「是否升级」写进审计。
- **机制/数据流**：`Tier-0 规则/轻量检测（无 LLM）→ Tier-1 主 VLM（只在 Tier-0 有候选或先验高风险时跑）→ Tier-2 贵模型/主动取证（仅 uncertain 或高风险遮挡）→ Tier-3 人审`。
- **解决的具体问题**：**成本**：blind_v1 63.37 s / 4.16 调用每张，其中大量样本什么都没发生；normal30 弃权 23.3%（= 白花的钱）；§1.4 的封堵将把弃权推到 ~73.7%（成本与弃权双爆）。级联让**预算集中在真正难样本**。
- **与 4 环节的差异**：4 环节是**固定 4 段全量跑**；A5 把「跑哪一段」变成**预算驱动的路由**，并把「为什么升级」变成一等审计字段（`orchestration_model_design.md` 已有调度骨架与预算字段的雏形）。
- **成本**：理论下降。Tier-1 只跑有候选的样本 → normal 集模型调用可大幅降；升级比例需实测（无现成数据，**不要假设**）。
- **验收指标**：dev：**每样本平均调用数 ≤ 2.5**（blind_v1 基线 4.16）**且** normal FPR ≤ 10.0%；盲测：条件召回不下降（reagent ≥0.70）；人工：升级触发日志可回放。
- **失败模式**：①Tier-0 漏 → 整条链不启动（**Tier-0 必须高召回，哪怕高 FP**）；②预算耗尽 → 弃权淹没（弃权率上限要设）；③路由本身变成隐式 LLM 决策 → 违反「LLM 不选模型」（必须纯代码路由）。
- **最小实验（1 周内）**：**只读**。用冻结的 19+30 份报告产物做**成本画像**：按样本统计「模型调用数 × 是否有 confirmed」→ 画「Tier-1 早停」的收益曲线（有多少样本第 1 次调用后就已经能定论）。零 API。

### A6 事件级视频状态机（Event-level Video State Machine）

- **一句话**：把视频分析从「逐帧判风险」改成「维护一张**场景状态表**，风险 = 状态迁移事件」。
- **机制/数据流**：`帧 → 实例级状态（谁在哪、什么在什么位置、状态字段的时序） → 状态机（idle→active→violation→resolved） → 事件（violation 起始帧/结束帧/持续时长）`。
- **解决的具体问题**：现行 `_temporal_fuse` 只做**同 key 跨帧聚合 + confidence 调整**，且**在复核之后运行、不回写 arbitration**（`pipeline_role_audit` §6.4）；`tracking.py` 已有 zone/dwell 事件；指标口径长期卡在 sample-level（blind_v1/normal30 都声明「不计算 event-level」）。事件级能给出**时间段**与**持续性**，正是 `_temporal_fuse` 注释里说的课程要求。
- **与 4 环节的差异**：4 环节是**帧独立**判定（状态机是「逐帧判定 + 事后聚合」）；A6 是**跨帧状态先行、判定基于状态迁移**，单帧结论成为状态机的一个投影。
- **成本**：不新增模型调用；增加 tracking 依赖（`supervision` 可选，缺失时降级为帧级，已设计 `status="unavailable"`）。
- **验收指标**：dev：在已有视频样本上产出 event-level 指标（事件持续时长分布、同一场景重复告警压缩率）；盲测：event-level 需**新冻结集**（当前 blind_v1 无 track ID）；人工：事件时间戳是否可用。
- **失败模式**：①无 track ID 的单帧集无法验证（**必须先有新数据**）；②状态机迁移被设计成「帧级结论的多数票」，只是换皮；③跟踪漂移/ID switch 造成假事件（须用 zone + IoU 双重约束）。
- **最小实验（1 周内）**：**只读**。审计现有 `_temporal_fuse` + `tracking.py` 的事件类型清单，产出一份「现有 video 证据能支持哪些 event-level 指标、缺哪些标注」的差距表；不跑视频、不改码。

### A7 风险账本 / 外部记忆（Risk Ledger & External Memory）

- **一句话**：把「这个实验室有哪些容器、哪个试剂放哪、上次这柜子被判定过什么」变成**可持久查询的账本**，让判定的先验来自**现场事实**而不是单帧猜测。
- **机制/数据流**：`登记/识别事件 → 账本（容器 id、位置、材质、危险类、标签状态、上次判定、证据指纹） → 作为 facts 前置注入 + 规则一致性校验（位置/状态冲突检测）`。
- **解决的具体问题**：`reagent_management` 需要「试剂身份」才能判危险类（`src/lab_memory.py` 文档原话：「视觉模型对这个瓶子里装的是什么几乎无从判断」）；§1.6②**规则身份门误杀 2/8**（`blind_002/013`：`label_precheck` 可信但 name 含「未确认」被降级 —— **账本能提供独立于单帧的身份事实**，从而绕开单帧身份门）；`blind_008`（废液桶无标签）的正例判定。
- **与 4 环节的差异**：4 环节的「历史」只有 `configs/policy.json` 案例和 `knowledge/lab_kb.sqlite`（84 条人工标签），都是**泛化先验**，不是**这台实验室的现场状态**。A7 把现场状态变成一等公民。
- **成本**：零额外模型调用（复用已有 `lab_memory` / `knowledge_base` / `events.py` SQLite 事件库）；成本在**登记的人力**与**账本过期**风险。
- **验收指标**：dev：注入账本后，`reagent_management` 的**身份门误杀率**（blind_v1 002/013 类）下降；盲测：同容器跨图一致率；人工：账本条目的人工抽检准确率。
- **失败模式**：①账本过期/错 → **比没有账本更危险**（会把过期事实当证据）→ 必须带时间戳与「过期即降级」；②用账本补事实会**绕过证据门控**（ledger 事实 ≠ 图内可见证据，必须与图内证据分栏，不许合并成一条 `confirmed`）；③隐私/授权（人像、实验室敏感信息）。
- **最小实验（1 周内）**：**只读**。审计 `src/lab_memory.py` + `src/events.py` + `memory/lab_inventory.json` 的现有内容与空缺，产出「账本 v0 字段清单 + 哪些 blind_v1 FN 会被哪条账本事实救回」的映射表（`blind_002/013` 需 task-34 已验证的 v0.13 回放结论作交叉）。

### A8 人机协同分诊（Human-in-the-Loop Triage）

- **一句话**：把 `uncertain` 从「失败」重新定义为**分诊队列项**，用**排序 + 预算**决定人看哪几条。
- **机制/数据流**：`uncertain / 分歧 / 高风险 → 打分（严重度 × 证据缺口类型 × 先验） → 队列 → 人裁决 → 裁决回流为 `case`/账本/规则修正`。
- **解决的具体问题**：§1.4 推断的弃权潮（~73.7%）；`orchestration_model_design.md` L19「预算尽→uncertain+人审」已是设计意图但无落地；A4 的「分歧→uncertain」必须有出口，否则弃权率失控；§1.6②规则误杀靠人裁决兜底。
- **与 4 环节的差异**：4 环节把 `uncertain` 当**终点**（评测里算弃权、不算对错）；A8 把它当**任务**，并要求人裁决**回流**成资产（`events.py` 已有 `reviewer/review_note/resolution` 字段，`src/knowledge_base.py` 的 `labels` 表 84 条就是这么来的）。
- **成本**：零模型成本，**人力成本是主要成本**；必须先定「人每天看几条」的预算。
- **验收指标**：dev：队列 Top-K 命中率（K=10，真问题占比）；盲测：同口径；人工：每条裁决耗时 + 裁决理由可复用率。
- **失败模式**：①人只挑简单的看（adversarial 选择偏差）→ 队列必须**强制顺序 + 记录跳过**；②裁决不回流 → 只是把噪声转给人；③人审变成「批量点同意」→ 需要抽样复核。
- **最小实验（1 周内）**：**只读 + 人工**。从 blind_v1 8 个 FN + 5 个弃权 + 4 个误报样本出发，构造 19 条排序队列，让 1 位人工排序并记录命中/耗时（半天工作量），先量「排序是否有信息量」。

---

## 3. 横向比较

| 候选 | 主要解决 | 新增模型成本 | 新增数据依赖 | 1 周可做 | 可组合性 |
|---|---|---|---|---|---|
| A1 HDV 假设驱动验证 | 9/11 TP 寄生旁路、感知遗漏 4/8 | +1~2 次/样本（异 provider） | 假设集模板（可先手写） | ✅ 只读回放 | 与 A2/A4/A5 强耦合，是**枢纽** |
| A2 主动取证 | 「看不清」类 FN、距离不可靠 | +1~2 次/样本 | bbox/OCR（本地已有） | ✅ 只读画像 | 与 A1 互补（取证=取事实，HDV=问什么） |
| A3 开放词表检测 + 关系 | 容器/热源**完全未检出** | 可能**持平或更低** | 真实 EHS 检出率标注 | ✅ 只读基线表 | 与 A1/A2 组合（先框再问） |
| A4 分歧即不确定性 | focused 7FP/正常误报 30.4%、错类 3 | ×2 | 无（复用 `external_agreement`） | ✅ 零 API | 需要 A1 的槽位对齐才划算 |
| A5 选择性升级级联 | 63 s/4.16 调用、弃权 23.3% | 应**下降** | 无 | ✅ 只读成本画像 | 是**路由外壳**，包住 A1/A2/A4 |
| A6 事件级状态机 | sample-level 口径天花板、temporal 不回写审计 | 持平 | **需要新视频标注** | ⚠️ 仅差距表 | 独立，但需要独立数据集 |
| A7 风险账本/外部记忆 | 身份门误杀 2/8、试剂身份不可判 | **零** | 现场登记（人力） | ✅ 只读映射表 | 与 A1 组合可降低「取证次数」 |
| A8 人机协同分诊 | 弃权潮、uncertain 无出口 | 零 | 人力 | ✅ 半天人工 | **所有不确定性的出口**，必须有 |

---

## 4. 推荐组合（3 阶段路线）

### 阶段 1 —— 现在就能做（只读 / 低风险，不动主线，不调 API）

1. **A1 的离线回放**（最高优先）：用 blind_v1 冻结产物 + `focused_gate_probe` 的 per-container 结构化输出，离线验证「假设→槽位→规则重算」能捞回多少个 focused-only TP。**目标是把 §1.3 的 9 个 TP 变成规则路径能解释的 TP。**
2. **A5 的成本画像**：用 19+30 份冻结报告产物算「早停收益曲线」，量化 Tier-1 路由的空间。
3. **A3 的容器检出率基线表**：跑现有检测器在 blind_v1 19 张上，产出「GT 容器 vs 检出容器」表 —— 这是 §1.6①「感知遗漏 50%」的量化入口。
4. **A2 的取证可行性表**：对 8 个 FN 人工判定「crop 后能否看到关键细节」。
5. **A7 的账本字段清单 + 救回映射表**（`blind_002/013` 用 task-34 的 v0.13 回放结论交叉）。
6. **A8 的 19 条排序队列人工试验**（半天）。

> 阶段 1 全部**只读**，不消耗盲测、不调 API，产出物是一组「哪个架构值得做」的量化依据。

### 阶段 2 —— 下一轮（需 lead 批准 API 与 shadow，1~2 轮）

1. **A1 落地**：focused 通道改成 **facts-only 回灌规则**（对齐 `pipeline_role_audit` §7.2 的既定方向），异 provider 才允许升级；默认 off、shadow 先行。**这是把召回搬回合规路径的唯一路径。**
2. **A5 路由**：把级联塞进调度骨架；纯代码路由，LLM 不选模型；先 shadow 测「调用数下降 vs 召回不降」。
3. **A2 受控开启**：给 `crop_region` 一个**由不确定项驱动**（而非模型自选）的触发条件 + 每样本硬预算。
4. **A4 影子**：先只记录「两模型逐槽位分歧」，不改变结论；用 `external_agreement` 的度量工具算可靠性曲线。
5. **统一后处理终裁**（沿用 `pipeline_role_audit` §7.1）：`evidence_rules / recheck / ppe_zoom veto / focused / temporal / sensor fusion` 全部写回同一 `arbitration`，`rule_status` 与真实规则原判可区分。

### 阶段 3 —— 需要数据或外部条件

1. **A6 事件级**：需要**带 track ID 的冻结视频集**（当前 blind_v1/normal30 都无 track ID，事件级指标无从算起）。
2. **A7 账本**：需要现场登记投入 + 过期策略 + 授权；也需要 task-34 推动的 **blind_v2 扩到 n≥80 并双标仲裁后冻结**（当前 147 条是临时标签，`freeze_eligible=false`，不可用）。
3. **A3 开放词表检测器**：若基线表显示真实 EHS 检出率不足，需要**真实 EHS 标注数据**训练/微调，这是数据任务不是架构任务。
4. **A8 人机协同**：需要人审预算与裁决回流流程（`events.py` 已有字段，缺流程）。

---

## 5. 不做什么，以及为什么

| 不做 | 原因 |
|---|---|
| **不再加第 5/6 个固定环节** | 现行问题不是「环节少」。§1.3 显示 11 个 TP 里 9 个来自**一个**非规则环节；再加同型环节只会放大「谁改写结论」的审计面，而不提升证据质量 |
| **不再把 LLM 当终裁者** | 合规与可审计（`arbitration` 单一终裁、无自由文本升级）是本项目已确认的底线（`orchestration_model_design.md` L7–L9、§25 验收） |
| **不重开 focused 直出 `confirmed`** | §1.3 的 9 个 TP 不能成为复活理由：它同时带来 3 个错类 FP 与历史 30.4% 正常误报。正确做法是 **A1：结论权回规则，证据权给第二模型** |
| **不按 blind_v1 调参、不拿 blind_v1 当回归集** | 已消费（§0.3）；blind_v2 冻结前只有**临时标签**，不得当金标 |
| **不宣称任何新架构已验证** | 本文所有「验收指标」都是**待测目标**；阶段 1 之前不存在任何新架构的效果数字 |
| **不把「多模型」写成「多智能体」** | 现在所有视觉角色共用**同一个** `self.llm` 实例（`pipeline_role_audit` §4.1），加 prompt 不产生独立性；独立性必须靠 `assess_independence`（异 provider + 异 host + 异族 + 异凭据组） |
| **不引入本地小模型做终判/独立复核** | `qwen2.5vl:3b` 实测 9.46 s/图、`PPE=null`、可见风险=null、把蓝色液体当透明塑料（`reports/local_vlm_smoke/result.json`）；只能做初筛/人审辅助 |
| **不把 forecast 提到证据链** | 仍是后处理排序、不改 findings、不作门控；ECE/Brier 过线前保持 off |
| **不为「新能源」等新场景开新架构分支** | 仓内检索 0 命中、无样本、无标注；等有真实样本和标注再谈，避免又一次「为想象中的场景调架构」 |
| **不动 `blind_v1` / 不调 API / 不提交 git（本任务）** | 任务边界 |

---

## 6. 证据索引（全部可复算）

| 结论 | 来源 |
|---|---|
| 现行 4 环节真实链路、模型共用、写回缺口 | `reports/fusion/pipeline_role_audit.md`（§2–§6）、`src/agents.py`、`src/pipeline.py` |
| focused 旁路 = BLOCKER；`evidence_rules=[]` 使 R1/R2 实关；降级不回写 | `reports/fusion/focused_review_audit.md`（F1–F4）；**注：`50eb060` 已把 `evidence_rules` 改为 `["R1","R2"]` 并把 focused 改为 `uncertain`** |
| blind_v1 指标（TP/FP/FN、漏报率、弃权、成本、混淆对） | `reports/risk_parallel/real_ehs_blind_v1/metrics.md`、`reports/release_next/evidence/blind_v1_metrics.json` |
| 9/11 TP 来自 focused（§1.3 派生） | `reports/risk_parallel/real_ehs_blind_v1/multi/*_report.md` 的「状态：confirmed / 规则 ID」块，逐张对齐 `real_ehs_blind_v1_labels.csv` |
| 50eb060 后召回塌陷（§1.4 推断） | `git show 50eb060 -- src/focused_review.py`、`git diff 466a2cf HEAD -- configs/strategy_current.json` |
| 0 次工具调用、crop 是死代码（§1.5 派生） | blind_v1 / normal30 metrics 的 `avg_tool_calls`；`src/agents.py:501,1066-1080`、`src/toolkit.py:187` |
| 8 FN 构念边界（只有 blind_008 属窄构念） | `reports/risk_parallel/reagent_recall/BLIND_V1_FN_ANALYSIS.md` |
| normal 侧 FPR / 弃权 | `reports/risk_parallel/normal30_secondopinion/comparison.md`、`reports/fusion/AB_MEASUREMENTS.md` |
| focused 历史误报（7FP、正常 30.4%） | `reports/fusion/orchestration_model_design.md` L13 |
| 感知遗漏 / 身份门误杀根因（并行任务） | `reports/fusion/failure_data_plan.md`（task-34） |
| 无金标一致性度量工具 | `src/external_agreement.py`（Fleiss' κ 等） |
| 角色独立性与预算治理（已有，未接主流程） | `reports/fusion/model_roles_registry.md`、`src/model_roles.py` |
| 盲测候选与临时标签边界 | `reports/fusion/swarm_blindv2_integrity.md`、`reports/real_ehs_blind_v2_adjudication/agreement_report.md` |
| 合成图 canary（非准确率） | `reports/fusion/real_vision_canary.md` |
| 现有外部记忆 / 事件库 | `src/lab_memory.py`、`src/events.py`、`src/knowledge_base.py`、`src/storage_sidecar.py` |

*（本文件为唯一产出；未写代码、未调 API、未跑 blind_v1、未提交 git。）*

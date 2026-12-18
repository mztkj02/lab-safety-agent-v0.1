# A↔B 交叉复核：v0.13 核心 A/B 口径 与 可选 forecast 融合

- 复核人：fusion-cross-a（A）、fusion-cross-b（B）
- 时间：2026-12-18 12:40 +08:00（Asia/Shanghai）
- 方式：**只读**。未改 `src/`、未重跑 benchmark、未重跑 pytest；复核对象为已落盘的 metrics/comparison/manifest、源码、git 元数据。
- 复核对象：`reports/fusion/AB_MEASUREMENTS.md`、`reports/fusion/FUSION_STATUS.md`；旁证：`reports/fusion/kimi_code_cross_review.md`、`reports/fusion/cross_review_ds.md`。
- 原始证据：`D:\XHHinfo\tmp\ab_eval\{A_clear, A_normal30, B_clear_real2, B_normal30_real2}\{metrics.json, comparison.json, metrics.md, multi\run_manifest.json}`。

## 0. 总结论

1. **AB_MEASUREMENTS.md 的数字与原始 tmp 完全对得上**：A_clear 19/19、Macro P/R/F1 = 0.867/1.000/0.900；B_clear_real2 18 有效 + 1 fail，miss 15、Macro P/R/F1 = 0.400/0.111/0.173；A_normal30 30/30，FPR 0.100、alert 0.133；B_normal30_real2 27 有效 + 3 fail，FPR 1/27 = 0.037。**计算没有造假，但口径与措辞有多处夸大/不对称。**
2. 这些结果来自**已用于迭代的 dev 集（非盲测）、n=19/30、单次运行**。只能称“**方向性开发证据**”。不能写“证明/statistically significant/真实世界更优”。保留 A 为默认、不整包替换 v0.13 核心，是可接受的保守工程决定，但理由须写“当前 dev 证据方向性支持”，不是统一定论。
3. **FUSION_STATUS.md 的两条代码层说法夸大**（“rule_confirmed”命名、“JSON/MD 均带风险预测块”）。“813 passed, 2 xfailed”有 `reports/fusion/final_review.md:105-116` 的 12:23 独立复跑记录，但 FUSION_STATUS 未附原始日志、本轮未重跑；`ACCEPTANCE_SUMMARY.md:72` 的“原始日志已留档”对不上现存日志（`chemeq25_risk_consumption/pytest_full.txt` 尾部 776 passed / 2 xfailed，`flammable_recall/pytest_full.txt` 818 passed / 2 xfailed），不能当 813 的原始证据。“direct replacement caused 123 test failures”只有 `candidates/v0.13/README.md:8` 与 FUSION_STATUS 的文字，无失败清单/日志，属未复核声明。
4. **`backup/teammate-v0.13-core` 是本地 git 分支（不是目录）**：`git show-ref` 实测 `30c1e9e refs/heads/backup/teammate-v0.13-core`；`backup/` 目录不存在，远端无该分支/tag（final_review M3）。AB_MEASUREMENTS 的 “branch `backup/teammate-v0.13-core` / tag `candidate-v0.13`” 作为 branch 引用成立，只是不能当目录路径。保留处应写 `candidates/v0.13/` + 本地分支 `backup/teammate-v0.13-core` + tag `candidate-v0.13`（均指向 30c1e9e）。
5. **AB 两个跑次都没有验证 a08097a 的 `RISK_FORECAST_ENABLED` 可选接线**：A 的 49 份报告顶层 `risk_forecast` 全为空 `{}`、config 无该键；B 的 49 份报告顶层 `risk_forecast` 全非空（9 个键）、config 无该键，属 v0.13 候选自带预测块。AB 比较的是“A 稳定核（无预测块）”vs“B 候选（自带预测块）”，B 跑次还在 a08097a 之前；不能拿 AB 当开关验收（详见 §3.2）。
6. 与 `cross_review_ds.md` 一致的前置条件：**v0.13 不得整文件吸收**；在移动“未确认试剂身份门”之前，必须先修 present 与 missing/detached 的 conflict 归一化，并在 140 份 dev facts 上重放确认无新增 normal FP（详见 §5）。

---

## 1. 原始数字复现（A/B 最终有效跑）

| 跑次 | 样本 / 有效 | 分析失败 | Macro P | Macro R | Macro F1 [95% CI] | Micro F1 | 其他 |
|---|---|---|---|---|---|---|---|
| A_clear | 19 / 19 | 0 | 0.867 | 1.000 | 0.900 [0.600, 1.000] | 0.950 | missed 0；abstain 0/19；alert 19/19 |
| B_clear_real2 | 19 / 18 | 1（`ehs_035_shu_2023_06_p04_005`） | 0.400 | 0.111 | 0.173 [0.000, 0.375] | 0.286 | missed 15；miss_rate 0.833（15/18 有效）；abstain 2/18 = 0.111 |
| A_normal30 | 30 / 30 | 0 | —（全 normal，无正类） | — | — | — | FPR 3/30 = 0.100；alert 4/30 = 0.133；warning 1/30 = 0.033；abstain 8/30 = 0.267 |
| B_normal30_real2 | 30 / 27 | 3（`commons_006`、`commons_066`、`commons_067`） | — | — | — | — | FPR 1/27 = 0.037；abstain 4/27 = 0.148；**无 alert/warning 字段** |

逐类（原始 comparison.json）：

- A_clear：flammable_near_heat support 3（P1 R1）、food_or_drink 9（1/1）、ppe_missing 2（1/1）、reagent_management 4（1/1）、spill_or_obstruction 1（P0.333 R1，FP 2）。**Macro P 0.867 被 spill 类（支持数 1、2 个 FP）单独拉低**。
- B_clear_real2：flammable_near_heat 3（全 0）、food_or_drink 9（R0.222，TP2 FN7）、ppe_missing 2（0）、reagent_management **3**（R0.333，TP1 FN2；A 为 4，差的一张即失败的 ehs_035）、spill_or_obstruction 1（0）；FP 0。
- B_normal30_real2：唯一计到的类是 ppe_missing（support 0、FP 1）；即 1/27 的 FPR 来自这 1 个样本。

---

## 2. 口径 / 证据问题（必须改，按严重度）

| # | 问题 | 证据 | 应写的口径 |
|---|---|---|---|
| C1 | **B 的 83.3% 是“18 张有效样本”分母**，把 1 张 fail 排除了；A 的 19/19 与 B 的 18/19 分母不同 | comparison.json：B sample_count 18、failed_samples 1、missed_samples 15、miss_rate 0.8333；A sample_count 19 | 写“**有效样本口径 n=18**：15/18 漏报”。若按全 19 张、失败记为无发现：**16/19 = 84.2% 漏报，micro recall 3/19 = 15.8%**；逐类 macro recall 约 **0.094**（reagent support 4、TP1 → 0.25；reviewer 重算）。**方向不变，但分母必须写明** |
| C2 | 83.3% 与 Macro R 0.111 是**两个不同指标**，原表并列易误读 | comparison.json miss_rate=.8333、macro.recall=.1111 | 写明 “83.3% = sample-level 漏报率（15/18 有效）；Macro R 0.111 = 逐类 recall 平均（逐类 support 3/9/2/3/1）” |
| C3 | **FPR / alert 定义不对称**：A 给 “FPR 10.0%、alert 13.3%”，B 只给 “FPR 3.7%”；B 无 alert 字段 | A_normal30: false_positive_samples 3→.100，alert_samples 4→.1333，warning .0333，abstain .2667；B_normal30_real2: false_positive_samples 1→.0370，abstain .1481，无 alert/warning | 写成同口径：FPR = 误报样本/已分析正常样本（A 3/30，B 1/27 有效）。**不能写“B 总体误报更低/更优”**：B 只覆盖 27 有效样本，另有 3/30 分析失败、4/27 弃权；A 另有 warning 3.3%、弃权 26.7%。alert 只能报 A（4/30），B 未输出该字段 → 不可比 |
| C4 | **失败原因与请求格式混杂未控** | 4 张 B 失败样本的 `analysis_errors` 全是：“场景感知 Agent：结构化感知调用失败：无法从模型返回中解析 JSON”（输出被截断，错误串仅 237 字符）；manifest：A `image_format=base64`，B `image_format=data_uri` | 写“失败属于模型输出解析路径（非规则核判错）”；“same glm-4v-flash API”只对 model=glm-4v-flash、base_url=https://open.bigmodel.cn/api/paas/v4 成立，**不是完全同条件**；fail 是否由 data_uri 引起未验证，不要下因果结论。样本 ID 列表两组一致（19/19、30/30），图片内容未逐字节 hash 比对 |
| C5 | **A 的跑次不是 clean commit**，“current 1211noon-opt stable”不是可复现标识 | A manifest：git_commit d74605d、dirty=true、git_diff_sha256 194f3fdd…、diff_bytes 12,630,594、strategy_version v0.9-rules-fast、strategy_sha256 87ae67f7…；B manifest：30c1e9e、strategy v0.13；两跑次均在 a08097a 之前 | 写明 commit/dirty/strategy：A = d74605d + dirty diff；B = 30c1e9e clean。截至 12:40 复核时逐条核过 A manifest 的 dirty 状态：349 条 tracked 修改全在 `reports/` 下、无 `src/` 修改，另有未跟踪的 data/candidates/docs；代码可与 d74605d 对上，但仍不是 clean commit。（注：12:41 之后工作树另出现 `src/risk_rules.py` 与 `tests/test_risk_rules.py` 的未提交改动——另一线按 §5 修 conflict 归一化，不影响 A 跑次 manifest 的上述记录。）A manifest 的 data_files 指向 `D:\XHHinfo\tmp\common_eval\*_labels.csv`（报告引用的 `reports/risk_parallel/*_labels.csv` 也实际存在）；应写 manifest 实际读取路径 |
| C6 | **`backup/teammate-v0.13-core` 是分支不是目录**（初稿误判为路径不存在，已按 B 回执更正） | `git show-ref`：`30c1e9e refs/heads/backup/teammate-v0.13-core`、`30c1e9e refs/tags/candidate-v0.13`；`Test-Path backup` = False；远端无该分支/tag（final_review M3） | 写“本地分支 `backup/teammate-v0.13-core`（无同名目录）/ tag `candidate-v0.13` / `candidates/v0.13/`”；不要写“路径不存在/证据错误”。AB_MEASUREMENTS 原文 branch 引用成立 |
| C7 | **测试数字的证据要分清** | `final_review.md:105-116`：12-18 12:23 左右独立复跑 `813 passed, 2 xfailed, 3 warnings in 32.89s`（未设 RISK_FORECAST_ENABLED）；FUSION_STATUS 未附原始日志；现存旧日志 `chemeq25_risk_consumption/pytest_full.txt` 尾部 `776 passed, 2 xfailed in 30.32s`（10:07）、`flammable_recall/pytest_full.txt` **尾部 `818 passed, 2 xfailed in 72.26s`**（10:39），与 813 对不上；`ACCEPTANCE_SUMMARY.md:72` 却称“原始日志已留档”。“direct replacement caused 123 test failures”仅见 `candidates/v0.13/README.md:8` 与 FUSION_STATUS 文字，无失败清单/日志 | 写：“813 passed, 2 xfailed 有 final_review.md 的独立复跑记录，但 FUSION_STATUS 未附原始日志，本轮未重跑；旧日志 776/818 不能当 813 证据；123 failures 为未复核声明”。**不能降成纯无依据，也不能当已核事实** |
| C8 | **0.891 是队友自报、不同数据集** | `candidates/v0.13/README.source.md:22`：“43 样本 test Macro F1 0.321 → 0.891、FPR 0.440 → 0.080、Miss 0.186 → 0.023” | 只能写“teammate 自报的 43 样本 web/synthetic 结果”，**不可与 19/30 的 dev 结果同表直接比**，也不是独立复核 |
| C9 | **小样本、非盲测、无显著性** | n=19/30；逐类 support 1–9；A/B 的 dev 集已用于迭代（探针/dev），非盲测；AB_MEASUREMENTS 未附逐类表、CI、检验 | 只能称“**方向性开发证据**”。原始 metrics.md 的 bootstrap 95% CI：A_clear F1 0.600–1.000，B_clear_real2 0.000–0.375（点估计不重叠）——但 n=19、逐类 support 1–9，CI 极宽且不稳定，**不能据此称“统计显著”**；不作“真实世界更优”的外推 |
| C10 | “real EHS clear dev” 只是 19 张真实 EHS 子集 | sample_ids 均为 `ehs_*`，来自 real_ehs_curated | 可保留“真实 EHS 子集（19 张、verified labels）”的描述；**不能外推为“真实世界总体更优”**；且非独立盲测（曾用于迭代） |

---

## 3. FUSION_STATUS.md 逐条核对

| 声明 | 核对结果 |
|---|---|
| teammate branch `origin/1211noon` latest `30c1e9e` (2026-12-18 11:13:15 +0800) | ✅ `git rev-parse origin/1211noon` = 30c1e9ec…，log 时间一致 |
| 新 `risk_forecast.py`、`calibration.py`、`evolution_v2.py`、forecast model 已并入；core `risk_rules.py`/`agents.py`/`strategy_current.json` 保持本地 | ✅ 文件存在；merge commit 4306328；`git diff 1211noon-opt -- src/risk_rules.py src/agents.py configs/strategy_current.json` 为空 |
| 可选融合：`RISK_FORECAST_ENABLED=1` 时在正常报告后追加 `config.risk_forecast`；默认关；异常写入 `config.risk_forecast_error` | ✅ `src/pipeline.py:254-262`：env 仅为 `1/true/on/yes` 且 `not llm.is_simulated` 才进 try；失败只写 `config.risk_forecast_error`；`models.py` 仅新增 `risk_forecast` 字段 |
| 现有回归 813 passed, 2 xfailed | ⚠️ 有 `final_review.md:105-116` 的 12:23 独立复跑记录（`813 passed, 2 xfailed in 32.89s`，未设开关），但 FUSION_STATUS 未附原始日志、本轮未重跑；现存旧日志是 776 / 818，不能当 813 证据（C7）。**不能降成纯无依据，也不能当已核事实** |
| “direct replacement caused 123 test failures” | ⚠️ **未找到落盘证据 → 未复核声明**（C7） |
| Kimi Code reviews saved (`kimi_risk_rules.md`/`kimi_agents.md`/`kimi_pipeline.md`) | ✅ 三个文件存在 |

### 3.1 代码层夸大（B 复核、A 独立确认）

- **`_rule_confirmed_types` 命名可能夸大“规则确认”**：`src/risk_forecast.py:302-320` 第一段循环才 `evaluate_risk(facts)` 取规则 confirmed；**第二段循环（314-319）直接收集 `report["findings"]` 中所有 `status=="confirmed"` 的项，未校验 `rule_id`/来源**。因此非 simulated 的 LLM/VLM confirmed findings 也会计入 `rule_confirmed`，进而被 `forecast` 以 max(p, 0.85) 抬升。a08097a 仅把字段收紧为 `status=="confirmed"`，**未解决来源归属**。建议改名或在文档中注明口径。
- **无 Markdown 渲染**：全库 grep `risk_forecast` 仅出现在 `src/models.py`（字段）、`src/pipeline.py`（开关）、`src/risk_forecast.py`（自身）。**没有 md 渲染函数引用它** → `ITERATION_REPORT` 的“JSON/MD 均带风险预测块”不成立（开启后仅 JSON 顶层 + config 有；md 无）。
- **测试覆盖未见**：grep 仅 `tests/test_iter_forecast_evolution.py` 提到 risk_forecast；其用例为 calibration/forecast roundtrip/hybrid/fit 评估等，**未见 env 开关、`is_simulated` 跳过、异常降级路径的用例**（仅 grep 级检查，未跑 pytest）。

### 3.2 AB 跑次不是 optional 接线的验收（A/B 共同确认）

- 逐份统计 49 份 A 报告与 49 份 B 报告的 `risk_forecast`：**A 顶层全为空 `{}`、config 无该键；B 顶层全非空（9 个键：version/probabilities/predicted_risks/rule_confirmed/overall_score/overall_level/top_risks/drivers/recommendations），config 无该键**。说明 A 跑的是“稳定核（无预测块）”，B 跑的是“v0.13 候选自带预测块”；两边都没有出现 `config.risk_forecast`，**AB 跑次未开启/未验证 a08097a 的 `RISK_FORECAST_ENABLED` 可选接线**（B 在 30c1e9e，且两跑次均在 a08097a 之前）。不能拿 AB 当开关的验收证据。
- 标签逐列比对（B 复核、A 抽核）：仓库 `reports/risk_parallel/*_labels.csv` 与 `D:\XHHinfo\tmp\common_eval\*_labels.csv` 的 19/30 行数一致、sample_id 顺序一致，**仅 file_path 列改为绝对路径**，其余标签列相同。报告引用仓库路径可以，但应注明 manifest 实际读的是 tmp/common_eval 绝对路径副本。
- B 的 manifest 比 A 少了 `data_files` 与 `strategy_sha256` 两个字段 → 无法从 B manifest 独立核图片哈希/策略哈希；已核的是两边 sample_id 列表一致 + A 侧 manifest 记录。

---

## 4. 建议的措辞修正（本次只读，未改原文）

**AB_MEASUREMENTS.md 表格脚注建议**（不改数字）：

> 口径：A_clear n=19（0 失败）；B_clear_real2 **有效 n=18，另有 1 失败（ehs_035）**；83.3% 为 **15/18 有效样本**的漏报率。若把失败按“无发现”计入全 19 张，漏报 16/19=84.2%、micro recall 15.8%。B 的 Macro R 0.111 是**逐类 recall 平均**，与 sample-level 漏报率不同。Normal：A 30/30 分析，FPR 3/30=10.0%，alert 4/30=13.3%（warning 3.3%、abstain 8/30=26.7%）；B 27/30 有效（3 失败），FPR 1/27=3.7%，abstain 4/27=14.8%，无 alert 字段。两组均同 model=glm-4v-flash、同 base_url，但 image_format 为 base64 vs data_uri，非完全同条件。均为已用于迭代的 dev 集、非盲测、小样本，仅作方向性开发证据；无逐类/CI/显著性检验，不作“真实世界更优”的结论。

**决策句建议**：“keep A as default” 保留为保守工程决策，但应写明：这是**当前 dev 证据方向性支持**下的选择，不是统计显著或真实世界普适结论；B 核心保持 `candidates/v0.13` + tag `candidate-v0.13` + 本地分支 `backup/teammate-v0.13-core`（均 30c1e9e；无同名目录）。

**FUSION_STATUS.md 建议**：813 passed 注明“有 final_review.md 独立复跑记录、无原始日志、本轮未重跑，旧日志 776/818 不能当证据”；123 test failures 标注未复核声明；将“JSON/MD 均带风险预测块”改为“仅 JSON 顶层 + config”；“rule_confirmed” 注明包含全部 confirmed findings 来源未过滤。

---

## 5. 引用 `cross_review_ds.md` 的前置条件（必须先满足）

与 [cross_review_ds.md](cross_review_ds.md) 双方已签署的结论一致：

- **v0.13 不得整文件吸收**，只能逐 feature `cherry-pick` / 独立 feature flag + 影子 A/B；`our_features_to_preserve.md` 的 P0/P1/focused_review 本地项全部保留。
- **前置阻塞**：`risk_068` 的 `inst_5f557be22f4d7dc5` 同时有 `present`（label_text=Sigma-Aldrich Sodium ethoxide, ghs=true, conf .99）与 `missing/detached`（ghs=false, conf 1.0）两条 label check；当前 negative 集合未含 `missing/detached`/`detached/missing` 原串 → `label_check_conflict=None`，取了 conf 1.0 的 missing row，且容器证据 gate 拦不住。**在修好 conflict 归一化（至少把上述串纳入 negative，或先 normalize 再判冲突）、使 risk_068 重算为 uncertain，并重放 140 份 final dev facts 确认无新增 normal FP 之前，身份门保持、不批准移门。**
- 满足前置条件后，才可做独立 feature flag 的窄豁免：**仅 `RR-REAGENT-LABEL-001`**，仅在可信 label_precheck + `label_check_complete=true` + `label_region_visible=true` + `ghs_visible=false` + confidence≥0.7 + 容器证据下，不碰 open/位置/化学身份。
- `blind_002`/`blind_013` 的 2 个 FN 离线挽回**只是诊断证据，不是新的 blind 结果**，不得用于在 blind_v1 上调参。

---

## 6. 复核边界

- 只读；未改 `src/`、未改 `AB_MEASUREMENTS.md`/`FUSION_STATUS.md`、未重跑 benchmark/pytest。
- 数字均从原始 `metrics.json`/`comparison.json`/`run_manifest.json` 读取；图片未逐字节 hash 比对，仅核对 sample_id 列表一致。
- 原始失败样本的错误串在 report JSON 中被截断为 237 字符；fail 的根因仅能确认是“结构化感知调用 JSON 解析失败”，不能确认更深层原因。

---

## 7. 双签

- **A（fusion-cross-a）**：已独立复核原始 metrics/comparison/manifest、`src/pipeline.py` 开关、`src/risk_forecast.py` 与测试文件名；同意本文件 §0–§6 的结论与口径修正。 2026-12-18 12:40 +08:00
- **B（fusion-cross-b）**：已亲自独立核对 `src/pipeline.py:254-262`、`src/risk_forecast.py:302-320,398-433`、49+49 份报告的 `risk_forecast` 字段、原始 `metrics.json`/`comparison.json`/`run_manifest.json`、仓库标签与 tmp 绝对路径副本的逐列比对，并复读 `cross_review_ds.md`；逐项确认 C1–C10、§3.1 两条代码夸大、§3.2「AB 不是 optional 接线验收」及 §5 的 DS 前置条件。**同意 §0–§6，签署双签。** 2026-12-18 12:41 +08:00

**双签生效**：A（fusion-cross-a）与 B（fusion-cross-b）均确认本文件是双方共同复核记录。对外引用 A/B 数字必须带 C1–C5、C9–C10 的口径说明；`RISK_FORECAST_ENABLED` 选项默认关闭可用，但不得宣称“风险预测已验收”，且须先按 §3.1 修 `rule_confirmed` 来源过滤、补 Markdown 渲染与开关/降级测试；v0.13 吸收与试剂身份门按 §5 的前置条件执行。

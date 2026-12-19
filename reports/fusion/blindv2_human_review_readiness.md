# blind_v2 人工复核与冻结就绪度只读审计（task-60）

- 审计人：`blindv2-readiness`（只读审计；零 API；未改任何 CSV/标签/配置；未冻结）
- 审计时间：**2026-12-19 13:07:44 +08:00（Asia/Shanghai）**；一切计数/哈希以此时磁盘状态为准
- 并发提示：审计期间 `no_label_human_review.csv` 与 `human_reply_log.md` 于 **13:03:22** 被更新（补入无标签 #11–#22 的 `human_visual_status`）；本报告采用更新后的最新版本，旧读取结果作废
- 范围：`reports/real_ehs_blind_v2_adjudication/`、`reports/real_ehs_blind_v2_candidates/`、`docs/real_ehs_blind_v2_protocol.md`、`reports/fusion/blind_v2_authorization_*.md`、`reports/fusion/swarm_blindv2_integrity*.md`、`reports/fusion/POST_RELEASE_1218NOON.md`
- 未触碰：`blind_v1`、任何默认配置、任何 CSV 只读列；本任务唯一写入文件为本报告

## 0. 就绪度结论（一页版）

> **结论：现在不能按协议冻结为 blind_v2 金标；严格协议 `frozen_labels.csv` 可封行数 = 0。**
> 用户“buildv2可以先凍結”的口头/微信内部指令可以支持**先封一个全 147 行的版本化、非金标内部快照**，但不得设置 `is_gold=true`、`freeze_eligible=true`、`authorization_status=cleared`，不得当最终盲测指标/验收依据，不得对外发布。建议另建快照目录与 `snapshot_manifest.json`，**不要**生成占位协议文件 `frozen_labels.csv`/`freeze_manifest.json`。

| 就绪项 | 当前状态（13:07:44） | 判定 |
|---|---|---|
| 人工视觉状态覆盖 | hard25 25/25；no_label 22/22（含 13:03 新填 12 条 P2）；去重后 **43/147（29.25%）** 有人工 `human_visual_status`，104/147 仅 provisional | 未完成（人工只覆盖争议/漏报候选，不是全量金标） |
| hard25 字段 | `human_visual_status`/`reviewer`/`reviewed_at`/`note`/`human_evidence_visual` 25/25 非空；`human_risk_type` 7/25（yes/partial 9 行中 7 行有；0019、0041 缺） | 形式 25/25，内容有 3 处待补/待确认 |
| no_label 字段 | `human_visual_status`/`reviewer`/`reviewed_at` 22/22；`human_risk_type` **6/22**；`human_evidence_visual` **10/22** | 状态已补齐，yes/partial 的 type/evidence 缺 5 条（12 条 P2 全缺 type/evidence） |
| 只读列未被改动 | hard25 25/25、no_label 22/22 与 first/second/kimi 及 `kimi_hard_disagreements.csv`/`no_label_risk_scan.json` 逐条一致；相对空白模板仅人工列变化；12-18 只读快照 9/9 文件哈希一致 | **PASS** |
| 源数据完整性（本次复算） | 147/147 原图存在且 SHA256 匹配；147 唯一 SHA；manifest/first/second/provisional SHA 一致；risk_type 无越界；yes/partial 证据非空（first/second/provisional） | **PASS**（哈希门本身不构成授权/金标） |
| 授权 | 147/147 `authorization_status=public_official_page_no_open_license_pending_permission`、`freeze_eligible=false`；manifest `freeze_eligible_count=0`；授权函模板“尚未发出”；6 家官方渠道清单已找到但 **0/6 已授权** | **BLOCK** |
| 冻结/金标字段 | provisional 147/147 `freeze_eligible=false`、`is_gold=false`；summary `gold=false`、`freeze_allowed=false`；无任何已生成 `frozen_labels.csv`/`freeze_manifest.json`/`adjudication_labels.csv`（仅空白 schema） | 未冻结、非金标 |
| 双标/仲裁 | first/second 是两个 agent 标注（annotator=`blind-v2-label`/`blind-v2-adjudicator`），非人工双标；第二标锁定前已收到首标聚合统计（`pre_annotation_audit.json`）；Kimi 第三人审是模型不是人；105 争议仅 25 hard + 22 no-label 获人工裁决，其余 58 条争议只有 Kimi 模型票；42 条首=二一致未被人工复核 | **BLOCK**（不能称独立人工双盲金标） |
| 交叉一致性 | **bv2_0097 跨表冲突**：hard25=`no`（02:28） vs no_label=`partial`+spill（02:36）；其余 3 条重叠（0003/0025/0032）一致 | **BLOCK**：需用户一句话裁决 |
| 冻结前 QC/快照哈希 | 无人工回填后的新只读快照（12-18 快照不含 human 表/回复日志，且早于人工回填）；无 freeze manifest/QC 记录；旧 README/zip/评测附件早于回填 | 待补（可由本次哈希清单起步） |

**当前能否当盲测指标：不能。** 依据：①授权未放行且 `freeze_eligible=false`；②89 条 provisional `yes` 中 87 条从未人审，仅有的 2 条人审（bv2_0014、bv2_0027）都被用户判 `no`（选择偏差，不是 FPR 估计，但足以说明 provisional yes 未经验证）；③9 条人工 `yes` 中仅 5 条具备类型+非占位证据，且证据均取自“所选一审 AI 票描述”；④存在 1 条未裁决冲突；⑤人工只覆盖 43/147，且用户已看过候选与票面，不是盲态。

### 对 lead 三问的短答

1. **严格协议 frozen_labels 能封哪些/多少？** **0 行。** 授权 0/147 放行是硬门；此外无人工仲裁记录/冻结 manifest，人工 yes 只有 5 行内容较全（0011、0029、0107、0126、0138）+ 1 行待确认（0118），且该 6 行证据是“所选一审 AI 票描述”而非独立人工证据；0012/0030/0144 仅 `yes` 无 type/evidence；0019/0041 仅占位；0097 冲突。
2. **是否应封全 147 行 provisional+human_override 版本化快照？** **建议：可以，但只作非金标内部研究快照。** 另建版本目录，不改协议 frozen 路径；明确 `is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`freeze_eligible=false`；记录用户口头/微信“可以先冻结”为内部决策，不冒充机构书面授权；0097 标 `conflict_pending` 不计入任何类别/正例。
3. **本 agent 是否改 CSV/冻结？** 没有；只写本报告。

## 1. 只读完整性 / “未被改动”逐条核对

### 1.1 12-18 只读快照 9/9 通过

`readonly_snapshot_20261218.json`（2026-12-18T15:32:24+08:00）记录的 9 个文件，13:04 复算 bytes+sha256 **全部一致**：

| 文件 | bytes | sha256（前16） | 结果 |
|---|---:|---|---|
| `reports/real_ehs_blind_v2_candidates/manifest.json` | 252468 | `987dc5cc2701ea91` | OK |
| `reports/real_ehs_blind_v2_candidates/first_pass_labels.csv` | 135901 | `d5c8e1e943cf30c5` | OK |
| `reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv` | 52645 | `08303e0cfbc08b0a` | OK |
| `reports/real_ehs_blind_v2_adjudication/kimi_third_pass.jsonl` | 56832 | `f19522367e84ef36` | OK |
| `reports/real_ehs_blind_v2_adjudication/kimi_third_pass_summary.md` | 1339 | `6d2ced1a7af2ae6c` | OK |
| `reports/real_ehs_blind_v2_adjudication/provisional_labels_third_pass.csv` | 71234 | `9539ab02b387b952` | OK |
| `reports/real_ehs_blind_v2_adjudication/kimi_hard_disagreements.csv` | 6321 | `de3a050c24647fc3` | OK |
| `reports/real_ehs_blind_v2_adjudication/kimi_k31pro_hard25.jsonl` | 16288 | `abf8d867cdbd9ce9` | OK |
| `reports/real_ehs_blind_v2_adjudication/agreement_report.json` | 1168 | `b52a79faf2db6dd0` | OK |

限制：该快照**不覆盖**人工表、`human_reply_log.md`、`kimi_third_pass_raw.jsonl`、`second_pass_manifest.csv`、`pre_annotation_audit.json`、`disagreements.csv` 等；人工回填后需要新快照锚定（见 §5.2 哈希）。

### 1.2 hard25 只读列逐条比对（25/25，0 mismatch）

- `human_review_hard25.csv` n=25、ID 唯一、ID 集合 = `kimi_hard_disagreements.csv`（行序不同，不影响按 ID 对齐）。
- 每行 `first_status` = `kimi_hard_disagreements.first` = `first_pass_labels.visual_status`；`second_status` = `kimi_hard_disagreements.second` = `second_pass_labels.visual_status`；`kimi_for_coding_status` = `kimi_hard_disagreements.kimi` = `provisional_labels_third_pass.kimi_status`：**25/25 全一致**。
- `kimi_hard_disagreements.csv` 25 行与 `kimi_third_pass.jsonl` 的 kimi 状态/类型/证据/confidence 25/25 一致（由 `blind_v2_provisional_labels.py` 派生）。
- git 空白模板（commit `62a32b9`）→ 当前：列名/25 ID/顺序完全一致，**只有** `human_evidence_visual, human_risk_type, human_visual_status, note, reviewed_at, reviewer` 六列发生变化；`first_status/second_status/kimi_for_coding_status/sample_id/review_priority` 未变。
- `bv2_0027`：`first_status=partial`、`second_status=no`、`kimi_for_coding_status=yes`；人工列 `human_visual_status=no`、`human_risk_type=""`、`reviewer=user-wechat`、`reviewed_at=2026-12-19 12:51 +08:00`、`human_evidence_visual` = “药品柜内瓶装试剂有标签且摆放较整齐（用户微信选第二AI/second pass回答的表述）”，与 `second_pass_labels.csv` 该行 evidence 完全对应（仅加注来源后缀）；`human_reply_log.md` L29–33 记录原文“buildv20027選第二個ai的回答”与映射。**0027=no/second pass 核对通过**。

### 1.3 no_label 只读列逐条比对（22/22，0 mismatch）

- `no_label_human_review.csv` n=22、ID 唯一、P1 10 / P2 12；无 `note` 列（与 README/日志一致，人工说明只能写 `human_reply_log.md`）。
- 22 行 `first_status/second_status/kimi_status/sha256/file_path/first_evidence/second_evidence/kimi_evidence/triage_reason/priority/triage_score/risk_types` 与 `first_pass_labels.csv`、`second_pass_labels.csv`、`provisional_labels_third_pass.csv`、`no_label_risk_scan.json` 逐条一致（readonly 12 列与 scan JSON mismatch 0）。
- git 空白模板（commit `b28fb32`）→ 当前：列名/22 ID/顺序一致，**只有** `human_evidence_visual, human_risk_type, human_visual_status, reviewed_at, reviewer` 五列变化；只读列全部未改。
- 13:03 更新后的 `no_label_human_review.csv` 人工列与 `human_reply_log.md` L35–55 的 #11–#22 逐条映射一致（见 §2.2）。
- tracked 派生文件 `kimi_hard_disagreements.csv`/`provisional_labels_third_pass.csv`/`kimi_third_pass.jsonl`/`agreement_report.json`：`git diff HEAD` 干净；raw bytes 与 HEAD 差异仅为 CRLF/LF（归一化后相等）。

### 1.4 源数据本次独立复算

- 147/147 `first_pass_labels.file_path` 原图存在；重算 SHA256 与首标记 147/147 吻合；147 张 SHA 互异。
- `manifest.images` 147 条 ID = first_pass ID 集合；manifest SHA 与 first_pass 147/147 一致；second_pass 147/147、provisional 147/147 SHA 与 first_pass 一致。
- risk_type：first/second/provisional 非空值全部在允许 6 类内，无越界；first/second yes/partial 均有 risk_type 与 evidence/issue_description；provisional yes/partial 均有 provisional_risk_type；`no` 行 risk_type 全空。
- provisional 中 42 条 `basis=first=second` 的 `kimi_evidence` 为空属设计（未送 Kimi 第三票），不是字段缺失；105 条 `basis=kimi_third_pass` 有 Kimi 证据。
- 说明：以上证明数据文件未被改动、哈希自洽；**不等于**授权、双人独立或金标成立。

## 2. 人工复核完成度（截至 13:07:44）

### 2.1 `human_review_hard25.csv`（mtime 12:51:42；sha256 `526f47de4eafdb6088420a2d0671998401c05b48f4dd9c387408bdba04980577`）

| 人工列 | 已填 | 说明 |
|---|---:|---|
| `human_visual_status` | **25/25** | yes 4 / partial 5 / no 16（唯一值，无冲突） |
| `reviewer` | **25/25** | 均 `user-wechat` |
| `reviewed_at` | **25/25** | 批次时间 02:26–02:30 或 12:51（0027） |
| `note` | **25/25** | 均注明来源批次/人工按一审或二审/待补事项 |
| `human_risk_type` | **7/25** | 9 条 yes/partial 中 7 条有；**bv2_0019、bv2_0041 空**；16 条 no 空属协议设计 |
| `human_evidence_visual` | **25/25 非空（内容待区分）** | 见下方证据来源；**0019、0041 是占位“待补具体可见证据”** |

hard25 的 yes/partial（9 条）逐条：

| sample | human_status | human_risk_type | human_evidence_visual（要点） | 证据来源/缺口 |
|---|---|---|---|---|
| bv2_0011 | yes | other | 氧气瓶竖放在汇流排旁，未见防倾倒固定装置 | 取所选一审票描述；用户按一审 |
| bv2_0019 | partial | **缺** | “用户人工：仅为疑似警告（证据不足，待补具体可见证据）” | **占位，非可见证据；type/evidence 待用户补** |
| bv2_0041 | partial | **缺** | “用户人工：仅识别为打开，但不能算警告（待补具体可见证据）” | **占位，非可见证据；type/evidence 待用户补** |
| bv2_0126 | yes | reagent_management | 玻璃瓶放在无遮挡的开放台架上 | 取所选一审票描述；用户按一审 |
| bv2_0003 | partial | spill_or_obstruction | 货架上物品堆放较乱，但未直接看到通道堵塞 | 取所选二审票描述；与 no-label 表一致 |
| bv2_0025 | partial | other | 插排放在地面，未见明显破损或串接 | 取所选二审票描述；与 no-label 表一致 |
| bv2_0032 | partial | other | 插排和适配器放在地面，线缆较乱 | 取所选二审票描述；与 no-label 表一致 |
| bv2_0118 | yes | spill_or_obstruction | 实验设备摆放混乱 | 取所选一审票描述；**日志 L17 注明 risk_type 待用户确认、可见证据待补** |
| bv2_0138 | yes | reagent_management | 危化品柜门敞开，柜内化学品可见 | 取所选一审票描述；用户按一审 |

- no 的 16 条证据：4 条“用户人工判断：无风险”/1 条“识别出错并非垃圾”；其余为所选二审票描述或人工判无，属“人工选择票/判无理由”，不是独立人工描述的可见阳性证据。对 `no/partial` 不进入严格正例集，故不构成严格正例阻塞。
- 0027 见 §1.2；其 evidence 为二审描述 + 用户选第二 AI，用户人工状态 no 与所述二审 no 一致，但注意 **kimi=yes**，不可写“与 Kimi 一致”。

### 2.2 `no_label_human_review.csv`（mtime 13:03:22；sha256 `11aec00d33ee1e6d67ad7532e81c936c905f5d97ff304c0525d733482cd61815`）

**13:03 状态**：`human_visual_status` **22/22**（yes 5 / partial 6 / no 11）；`reviewer` 22/22（均 `user-wechat`）；`reviewed_at` 22/22；`human_risk_type` **6/22**；`human_evidence_visual` **10/22**。

- P1（top10，02:34–02:36 已填）：`human_visual_status` 10/10、`human_risk_type` 6/10（yes/partial 的 6 条）、`human_evidence_visual` 10/10（no 的证据是所选票描述+注记，非独立描述；0029/0107 为按一审描述）。
- P2（12 条，#11–#22，13:03 新填）：**12/12 仅填 `human_visual_status`、`reviewer`、`reviewed_at`**；`human_risk_type`、`human_evidence_visual` **全部为空**（表无 note 列，日志 L54 明确“用户未提供，不代猜/不取 AI 证据冒充人工”）。

| # | sample_id | priority | human_visual_status（13:03） | 未填字段 | 备注 |
|---:|---|---|---|---|---|
| 11 | bv2_0071 | P2 | no | human_risk_type, human_evidence_visual | no：type 空符合设计；无人工证据/理由记录 |
| 12 | bv2_0072 | P2 | no | human_risk_type, human_evidence_visual | no：同上 |
| 13 | bv2_0088 | P2 | **partial** | **human_risk_type, human_evidence_visual** | **yes/partial 必须补 type+可见证据** |
| 14 | bv2_0092 | P2 | no | human_risk_type, human_evidence_visual | no：无人工证据/理由 |
| 15 | bv2_0114 | P2 | no | human_risk_type, human_evidence_visual | no：同上 |
| 16 | bv2_0133 | P2 | no | human_risk_type, human_evidence_visual | no：同上 |
| 17 | bv2_0033 | P2 | **partial** | **human_risk_type, human_evidence_visual** | **yes/partial 必须补 type+可见证据** |
| 18 | bv2_0012 | P2 | **yes** | **human_risk_type, human_evidence_visual** | **严格正例候选但缺 type/证据** |
| 19 | bv2_0030 | P2 | **yes** | **human_risk_type, human_evidence_visual** | **严格正例候选但缺 type/证据** |
| 20 | bv2_0045 | P2 | no | human_risk_type, human_evidence_visual | no：无人工证据/理由 |
| 21 | bv2_0078 | P2 | no | human_risk_type, human_evidence_visual | no：同上 |
| 22 | bv2_0144 | P2 | **yes** | **human_risk_type, human_evidence_visual** | **严格正例候选但缺 type/证据** |

- 这 12 条中 **yes/partial 共 5 条（0088、0033、0012、0030、0144）** 是严格正例/partial 集所必需的 type/可见证据缺口；7 条 no 的 `human_evidence_visual` 为空只是“无人工可见理由”，不阻止其排除出正例集，但若要保留人工 `no` 的可审计理由，建议用户补一句（如“未见目标风险”）。
- 任务发起时“no_label 10/22 已填”的状态已在 **13:03:22** 变为“22/22 有状态、10/22 有证据、6/22 有类型”；旧口径 10/22 仅适用于 13:03 前的文件版本/旧任务描述。
- `human_reply_log.md` L55 汇总句 “整体yes=3? 含top10 yes2 → total yes5；partial5；no12” 与 no_label CSV 的 yes5/partial6/no11 不一致：该汇总按 bv2_0097=no 计数（与 hard25 一致），而 no_label CSV 中 0097=partial，进一步佐证 0097 冲突（见 §3 C1）。

### 2.3 人工状态汇总（去重 43 条 = hard25 25 ∪ no_label 22；重叠 4）

- 唯一人工已审 **43/147 = 29.25%**；**104/147 从未人审**（其中 provisional yes 87、provisional partial 17）。
- hard25：yes 4 / partial 5 / no 16。
- no_label：yes 5 / partial 6 / no 11。
- 合并去重：**yes 9**（0011、0012、0029、0030、0107、0118、0126、0138、0144）；**partial 7**（0003、0019、0025、0032、0033、0041、0088，另 0097 冲突）；**no 26**；**冲突 1（0097）**。若把 0097 判为 partial → partial 8/no 26；若判为 no → no 27/partial 7。
- 重叠 4 条：0003、0025、0032 两表一致（partial，同类型/同证据）；**0097 两表冲突**。

## 3. QC 发现（按严重度）

- **C1（BLOCK）bv2_0097 跨表人工状态冲突**
  - hard25：`human_visual_status=no`、evidence“用户人工判断：无风险”、reviewed_at 02:28、note“判无（与二审 no 一致）”。
  - no_label：`human_visual_status=partial`、`human_risk_type=spill_or_obstruction`、evidence“生物安全柜工作面有棕色残留和杂物（用户微信按二审）”、reviewed_at 02:36、priority P1。
  - 回复日志同时存在：02:28 “无：…97…” → 回填 no（L10–12 明说覆盖一审 yes/二审 partial）；02:36 “二二二二一” #06–#10 → #07 bv2_0097=二审 partial（L24–26）。两处原文不同时点互相矛盾；02:28 为 hard25 批次、02:36 为 no-label 批次，无法从日志判定最终意图。**02:28 的日志自己已按“覆盖二审 partial”处理，而 note 写“与二审 no 一致”是错记**（该行 second_status=partial、kimi=no；判 no 实为覆盖二审 partial、贴合 Kimi no）。
  - 处置：请用户明确“0097 最终是 no 还是 partial”。确认前不得二选一静默合并；严格集不收（no/partial 均不进）；全量快照中 `merged_visual_status=conflict_pending`，不计入任何状态统计之分子；两张原表保留原值不改。
- **C2（BLOCK for strict positives）证据来源不是独立人工可见证据**
  - hard25 9 条 yes/partial 中 7 条 `human_evidence_visual` 与所选一/二审的模型描述逐字一致（见 §2.1 表）；no_label top10 的 10 条证据也来自所选票描述并加注“用户微信按一审/二审”。
  - 其中严格正例候选 6 条（0011、0029、0107、0118、0126、0138）证据全部是“人工选中的一审 AI 票描述”；0019/0041 为占位待补；0118 日志明确 risk_type/可见证据待确认。
  - 这可以作为“用户采纳某票”的裁决草稿，但不能在未确认的情况下写成“人工独立可见证据”；严格冻结前需用户确认采用该证据原文或改写成自己的可见描述。
- **C3（BLOCK）人工覆盖不足、provisional yes 未经验证**
  - 104/147 从未人审；provisional yes 89 中仅 2 条（0014、0027）被人审，且两条都被判 no；87 条 provisional yes 仍只有模型票。虽有选择偏差（人审对象是硬分歧/临时 no，不是随机样本），不能算 FPR/准确率，但“provisional yes 可直接当金标”明确不成立。
  - 42 条 first=second 一致的数据无人工复核；105 争议中仅 25 hard + 22 no-label（去重后 43）有人工裁决；其余 Kimi 模型仲裁不构成人工仲裁；协议要求的 `adjudication_labels.csv`/`disagreement_report.csv`/`agreement_metrics.csv` 只有空白 schema。
- **C4（HIGH）盲态与双标口径**
  - first/second 标注者均为 agent（`blind-v2-label`/`blind-v2-adjudicator`），不是两位人类标注者；`pre_annotation_audit.json` 记录第二标锁定前收到首标聚合统计（`aggregate_first_pass_stats_received_before_lock=true`），故不能称“独立人工双盲”；Kimi 是模型第三票。现有材料只能称“模型初筛/二筛 + 用户对争议与临时 no 候选的人工裁决草稿”。
- **C5（MEDIUM）文档/附件滞后**
  - `README_人工复核说明.md`（mtime 01:56，sha `527aa2a2…`）仍写“现在人工标签仍是 0 行已填”，且未含 13:03 P2 进展；`build_v2_人工复核包_20261219.zip`（01:57）是空模板包；`reports/real_ehs_blind_v2_adjudication/README.md` 仍写“等待候选 manifest”；`no_label_risk_scan.json` 是人工回填前基线（只读列仍可作基线）；`human_reply_log.md` L55 计数句与 CSV 不一致；`POST_RELEASE_1218NOON.md` L90 仍写“no-label remains 10/22”（13:03 前状态）。这些不影响原始数据，但对外/归档引用会误导。
- **C6（MEDIUM）无协议冻结产物/无新快照**
  - `reports/real_ehs_blind_v2_adjudication/schemas/` 下 6 个 CSV 仅有表头模板；目录无 `frozen_labels.csv`、`freeze_manifest.json`、`adjudication_labels.csv`、`disagreement_report.csv`、`agreement_metrics.csv` 实体。12-18 只读快照早于全部人工回填，未锚定 hard25/no_label/reply_log 当前哈希。

## 4. 授权 / 冻结 / 非金标字段来源核对

| 来源文件 | 字段/记录 | 当前值 | 判定 |
|---|---|---|---|
| `reports/real_ehs_blind_v2_candidates/manifest.json` | `authorization.status` / `note` / `freeze_eligible_count` | `public_official_page_no_open_license_pending_permission`；官方公开不等于开放许可；`0` | pending，0 行可冻结 |
| 同上 | `status` / `model_run_count` / `counts` | `candidate_screening_complete_pending_second_annotation_and_authorization`；0；177=147+30，first yes125/partial21/no1 | 候选阶段，非冻结状态 |
| `first_pass_labels.csv` | `authorization_status`、`freeze_eligible` | 147/147 `…pending_permission`；147/147 `false` | 全 pending/false |
| `second_pass_labels.csv` | （无授权/冻结列；`notes`） | annotator=`blind-v2-adjudicator`×147；首二标 exact 一致 42、争议 105（`agreement_report.json`） | 无授权放行记录 |
| `provisional_labels_third_pass.csv` | `authorization_status`/`freeze_eligible`/`is_gold`/`note` | 147/147 pending；147/147 false；147/147 false；“provisional only; human adjudication + authorization required” | 临时标签、非金标 |
| `provisional_labels_summary.json` | `gold`/`freeze_allowed`/`note` | `false`/`false`；“Kimi third-pass is a model adjudicator, not human gold” | 非金标、不可冻结 |
| `pre_annotation_audit.json` | `aggregate_first_pass_stats_received_before_lock` / `second_pass_locked_at` | `true`；second pass sha `08303e0c…`；锁定 2026-12-18T10:59:52+08:00 | 盲态已披露暴露，非独立人工双标 |
| `readonly_snapshot_20261218.json` | `note` | “does not freeze or authorize labels; all freeze_eligible=false pending_permission” | 只读快照，非授权 |
| `reports/fusion/blind_v2_authorization_request.md` | 模板状态；回执 | “尚未发出”；`[]` 待填；授权包回执仅确认 147/147 pending + freeze=false；“官方页面可公开访问不等于开放许可” | **不是授权书、不是回执** |
| `reports/fusion/blind_v2_authorization_contacts.md` | 6 家；结论 | 6/6 仅公开一般联系渠道、0/6 授权专用渠道、0/6 已授权；“未取得书面授权前保持 pending_permission、freeze_eligible=false、不得对外发布或再分发”（L93） | 无书面授权 |
| `human_reply_log.md` L55 | 用户微信原话“buildv2可以先凍結” | 仅在该句被转述；无单独决定记录、无时间戳规范字段、未更新任何 `authorization_status`/`freeze_eligible` | **内部口头指令，不是源授权/不是 gold 放行** |
| `docs/real_ehs_blind_v2_protocol.md` §9/§10 | 冻结门控；`freeze_manifest.json` 必填 | 双标齐全+文件存在/SHA+去重+`authorization_status` 明确放行+最终 yes+允许 risk_type+`adjudicated/agreed`；需冻结 manifest/哈希 | 当前无一整套门控满足 |

**结论：** 147/147 源图授权 `pending_permission`、`freeze_eligible=false`、`is_gold=false` 未被任何新增文件改动；用户“先冻结”只是内部处置授权，既不等于来源机构的书面许可，也不自动解除协议冻结门控。不得在报告/README/清单里写“已授权/授权通过/可对外发布”。

## 5. 可执行冻结结论

### 5.1 严格协议 `frozen_labels.csv`：0 行；候选短名单需先补门控

协议 §9 每行需同时满足：双标齐全、ID/文件/SHA 一致、去重、**授权明确放行**、最终 `visual_status=yes`、`risk_type` 允许枚举、`adjudication_status=agreed|adjudicated`。现在授权 0/147 放行、无人工仲裁/冻结产物，故**严格可封 0 行**。

人工 yes 9 行逐条筛选（仅内容层，授权门均未过）：

| sample | 人工状态 | human_risk_type | human_evidence_visual | 内容筛选 | 严格冻结缺项（全部还缺授权 + 人工仲裁记录/双标） |
|---|---|---|---|---|---|
| bv2_0011 | yes | other | 氧气瓶…未见防倾倒固定装置（所选一审） | **候选** | 授权；用户确认沿用该证据；仲裁记录 |
| bv2_0029 | yes | other | 多只气瓶…未见固定装置（所选一审） | **候选** | 授权；确认证据；仲裁记录 |
| bv2_0107 | yes | flammable_near_heat | 培养箱上堆放杂物（所选一审） | **候选** | 授权；确认证据；仲裁记录 |
| bv2_0126 | yes | reagent_management | 玻璃瓶放在无遮挡的开放台架上（所选一审） | **候选** | 授权；确认证据；仲裁记录 |
| bv2_0138 | yes | reagent_management | 危化品柜门敞开，柜内化学品可见（所选一审） | **候选** | 授权；确认证据；仲裁记录 |
| bv2_0118 | yes | spill_or_obstruction | 实验设备摆放混乱（所选一审） | **待确认后才是候选** | 授权；用户确认 risk_type 保留 + 可见证据（日志 L17 明示待确认）；仲裁记录 |
| bv2_0012 | yes | **空** | **空** | **不可入** | 需用户补 type+可见证据；授权；仲裁记录 |
| bv2_0030 | yes | **空** | **空** | **不可入** | 同上 |
| bv2_0144 | yes | **空** | **空** | **不可入** | 同上 |

- **内容最全的 5 行**：`bv2_0011、bv2_0029、bv2_0107、bv2_0126、bv2_0138`；6 行待确认：`0118`；3 行缺 type/evidence：`0012、0030、0144`。这 5 行只是“QC 候选/拟议正例”，不是 `freeze_eligible` 行。
- 即使把它们视为候选：它们全部是首/二标不一致、人工选一审的样本；first/second 是 agent 标注且第二标盲态已泄露，仍不满足“独立人工双标”；所有 5 条证据为所选一审票文字；且无 `adjudicator`/`adjudicated_at_iso`/`final_evidence` 落盘。若用户坚持冻结，只能用 §5.2 的非金标快照，不得写入 `frozen_labels.csv` 或宣称金标。
- 另：human partial 7 行不进入严格正例集（协议 §4.1/§9）；human no 26 行不进；0097 冲突不进；104 未人审的 provisional 不进；provisional yes 89 一律不进（模型临时票，`is_gold=false`）。

### 5.2 建议：封“全 147 行 provisional + human_override”版本化内部快照（非金标）

**建议封，且只作内部研究快照/审计基线。** 理由：用户已口头允许先冻结；当前人工回填状态首次齐了 43 条状态（含 13:03 的 12 条 P2）且只读列核对无改动，适合把“模型临时标签 + 人工覆盖 + 公开缺口”定格为一个可复现版本，防止继续漂移；但任何“gold/盲测”宣称均不成立。若用户确认 0097，再出 v1.1 或 v2；旧版保留不改。

**目录与命名（建议）**
- 新目录，如 `reports/real_ehs_blind_v2_snapshots/20261219_provisional_human_override_v1/`（不要放在 `schemas/`；不要命名 `frozen_labels.csv`/`freeze_manifest.json`）。
- 文件：`README.md`（顶部醒目“非金标/非最终盲测/不可对外发布”）、`snapshot_labels.csv`、`snapshot_manifest.json`、`AUTHORIZATION_DECISION.md`、`OPEN_ISSUES.md`、`SHA256SUMS.txt`（+ 可选 zip 与外置 `.zip.sha256`）；建议同时放 `inputs/` 只读副本或至少把输入哈希列全。

**`snapshot_labels.csv` 建议列（147 行，每行一条）**
- 标识/来源：`sample_id, file_path, sha256, source_id, institution, institution_type, source_title, source_url`
- 模型临时票（非金标）：`provisional_visual_status, provisional_basis, provisional_risk_type, provisional_kimi_or_evidence, first_status, second_status, kimi_status`
- 人工覆盖（只有真填过的才写，**禁止用 AI 值回填人工列**）：`human_visual_status, human_risk_type, human_evidence_visual, reviewer, reviewed_at, human_review_source, human_note, human_evidence_origin`；`human_review_source ∈ {hard25, no_label, hard25+no_label}`；`human_evidence_origin ∈ {user_typed_visible, ticket_text_user_adopted_pending, user_no_reason, placeholder_pending, not_provided}`
- 合并展示：`merged_visual_status`（有人工状态且无冲突→人工值；0097→`conflict_pending`；否则→provisional 值）、`merged_status_origin ∈ {human_wechat, provisional_model, conflict_unresolved}`、`conflict_flag`、`conflict_detail`（0097 存两份原值/时间）
- 审计常量/门控：`snapshot_version`、`gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`freeze_eligible=false`、`authorization_status=public_official_page_no_open_license_pending_permission`
- 缺口标记：`type_evidence_status ∈ {complete, missing_human_type, missing_human_evidence, status_only, placeholder_pending, user_confirmation_pending, conflict_pending, provisional_only}`（与 §5.1 候选逻辑一致）
- 不要出现名为 `final_visual_status`/`final_evidence`/`freeze_status=frozen` 的协议金标列；若消费方需要兼容，只能命名 `snapshot_*` 并在 README 写明“非协议 final”。

**`snapshot_manifest.json` 建议字段**
- `snapshot_id`/`snapshot_version`/`kind="provisional_plus_human_override_internal_snapshot"`/`protocol_version="1.0"`/`created_at`（ISO8601+08:00）/`created_by`
- `is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`freeze_eligible=false`、`frozen_labels_produced=false`
- `owner_instruction`：`channel="wechat"`、`quote="buildv2可以先凍結"`、`received_at`（如实记录）、`scope="internal versioned snapshot only; not source authorization; not gold; not blind metric"`、`recorded_by`、`raw_record_ref="human_reply_log.md#13:03"`
- `source_authorization`：`status=public_official_page_no_open_license_pending_permission`、`samples=147`、`cleared=0`、`institutions_total=6`、`institutions_written_authorized=0`、`note="模板尚未发出；本快照不是许可/授权"` 
- `counts`：candidates 147；provisional yes89/partial36/no22（kimi basis 105、first=second 42）；human_reviewed_unique 43；human_status unique yes9/partial7/no26/conflict1（或注明 0097 计入冲突）；never_human_reviewed 104（provisional yes87/partial17）；hard25 25（yes4/partial5/no16）；no_label 22（yes5/partial6/no11）；human_yes: content_candidates5, pending_confirmation1, missing_type_evidence3；provisional_yes human-reviewed2（both human no）
- `conflicts`：`bv2_0097` 两来源原值/时间/证据/日志行；`open_issues`：0019/0041 占位；0118 待确认；0012/0030/0144、0088/0033 缺 type/evidence；104 provisional-only；42 agreed 未人审；第二标盲态暴露
- `inputs`：每个输入 `{path, bytes, sha256, mtime}`；至少含 §5.3 列出的全部；`readonly_snapshot_verify="9/9 match at 13:04"`
- `outputs`：`{path, bytes, sha256}` 对 `snapshot_labels.csv`、`README.md`、`AUTHORIZATION_DECISION.md`、`OPEN_ISSUES.md`、`snapshot_manifest.json`、`SHA256SUMS.txt`（不把 manifest 自身哈希写入 manifest 导致自指；`SHA256SUMS.txt` 可含 manifest 以外全部 + 另给外部校验）
- `verification`：`image_sha_match=147/147`、`readonly_cols_checked="25/25 + 22/22"`、`duplicate_sha=0`、`recomputed_at`、`verifier`
- `limitations`：事后人工复核非盲态；非两人独立人工双标；第二标聚合泄漏；Kimi 模型票；无授权；不可作验收/最终盲测/OOS 泛化；published/再分发禁止。

**`AUTHORIZATION_DECISION.md` 建议内容**
- 用户微信原话“buildv2可以先凍結”及收到时间、记录人；明确“仅授权项目内部冻结为版本化非金标快照；不改变 6 家来源机构的 pending_permission；不构成书面许可；不授权公开/再分发/最终盲测发表”。
- 明确“本记录不是机构授权函回执，不冒充任何盖章/邮件白纸”；之前授权函模板仍为未发出的模板。
- 状态：`source_authorization_status` 全部保持 pending；`freeze_eligible=false`；`is_gold=false`。

**限制（写进 README 顶部）**
1. 非金标、不可当最终盲测指标/验收证据/准确率分母；2. 非独立人工双盲（43/147 人审，且用户已见票面）；3. 源图授权仍 pending，内部冻结≠对外许可；4. 0097 未定、5 条 yes/partial 缺 type/evidence、0019/0041 占位、0118 待确认；5. 覆盖偏差：人审的是硬分歧/临时 no 候选而非随机样本；6. 旧版不改，后续变更出新版本。

### 5.3 哈希清单（审计时实测，2026-12-19 13:07:44 +08:00）

| 文件 | bytes | sha256 | mtime |
|---|---:|---|---|
| `reports/real_ehs_blind_v2_candidates/manifest.json` | 252468 | `987dc5cc2701ea91faba14101cceb838d849ca2233485e161e5e48ee317721ad` | 2026-12-18 10:46:34 |
| `reports/real_ehs_blind_v2_candidates/first_pass_labels.csv` | 135901 | `d5c8e1e943cf30c5874edb364c94c8a6c8016f89fdbc319f13b0e13e9e6cc08e` | 2026-12-18 10:46:34 |
| `reports/real_ehs_blind_v2_adjudication/second_pass_labels.csv` | 52645 | `08303e0cfbc08b0a842c72782d58338933e91f2573f8a520b602d5e9f325baf5` | 2026-12-18 10:59:52 |
| `reports/real_ehs_blind_v2_adjudication/kimi_third_pass.jsonl` | 56832 | `f19522367e84ef36d2ba90ff420be2dbed73a63c309e08d68d402fcb213a072f` | 2026-12-18 13:38:05 |
| `reports/real_ehs_blind_v2_adjudication/provisional_labels_third_pass.csv` | 71234 | `9539ab02b387b95279ec06ee50e1abdc59da2ca05e3bede1e64233153031be3b` | 2026-12-18 13:40:26 |
| `reports/real_ehs_blind_v2_adjudication/kimi_hard_disagreements.csv` | 6321 | `de3a050c24647fc309082c14d36aa620bdb0f2a75ac0cffb2d4b1d9a9ce62d9a` | 2026-12-18 13:40:26 |
| `reports/real_ehs_blind_v2_adjudication/kimi_k31pro_hard25.jsonl` | 16288 | `abf8d867cdbd9ce915d4a4f1561ed87a8ef27314b58980e669c5a8f332286844` | 2026-12-18 14:53:43 |
| `reports/real_ehs_blind_v2_adjudication/agreement_report.json` | 1168 | `b52a79faf2db6dd03bbae90ed8a36f5716351485303a8e660c06d7f2e1d960be` | 2026-12-18 13:21:44 |
| `reports/real_ehs_blind_v2_adjudication/pre_annotation_audit.json` | 2223 | `b28b46d27031f54f99ba3d9ee32ec02c99acc29233861a6072f52655f84dfb5a` | 2026-12-18 10:51:10 |
| `reports/real_ehs_blind_v2_adjudication/provisional_labels_summary.json` | 417 | `3a90094af068ad6faf81ceeaf746f6b232beb858af974bc59dc84f5cbcd2a7fd` | 2026-12-18 13:40:26 |
| `reports/real_ehs_blind_v2_adjudication/second_pass_manifest.csv` | 80772 | `1a77fce72ea29af209a17a1a7f36e1c7fdeb801a1ea42c7e60faaab96a6e9e4f` | 2026-12-18 10:51:09 |
| `reports/real_ehs_blind_v2_adjudication/no_label_risk_scan.json` | 22858 | `c69eb413faf3fececb40817826650e0b225035fc79dcba4071af48b15730d709` | 2026-12-18 18:06:34 |
| `reports/real_ehs_blind_v2_adjudication/readonly_snapshot_20261218.json` | 2046 | `77f599d80aedb26f934f48a51bf4e8d1cb1b0a833804e487f049dc6dd5bef638` | 2026-12-18 15:32:24 |
| `reports/real_ehs_blind_v2_adjudication/human_review_hard25.csv` | 5137 | `526f47de4eafdb6088420a2d0671998401c05b48f4dd9c387408bdba04980577` | 2026-12-19 12:51:42 |
| `reports/real_ehs_blind_v2_adjudication/no_label_human_review.csv` | 13486 | `11aec00d33ee1e6d67ad7532e81c936c905f5d97ff304c0525d733482cd61815` | 2026-12-19 13:03:22 |
| `reports/real_ehs_blind_v2_adjudication/human_reply_log.md` | 4871 | `74ecba7b62648f5f6242539b683ab9c0a1ee142a3e15c98b75437e925b7b1f87` | 2026-12-19 13:03:22 |

> 新快照必须把这 3 个 12-19 人工文件的最新哈希写入 inputs；若在落盘前又变化（例如 0097 或 P2 type/evidence 回填），须重新测量并对齐版本，不能沿用本表。12-18 只读快照不覆盖这 3 个文件。

## 6. 建议的合法冻结步骤

### A. 现在可做（非金标内部快照，用户口头已允许）
1. **补记录内部指令**：在独立 `AUTHORIZATION_DECISION.md` 记录微信原话、实际收到时间、渠道、范围；不要改任何来源 `authorization_status`，不要写“已获机构授权”。
2. **先向用户确认 0097**（一句话：no 还是 partial+spill）；如暂未回，快照将 0097 标 `conflict_pending`，不计入任何类别/正例；不静默采信任一表。
3. **列出待用户补的 8 条**：yes/partial 缺 type+可见证据：`0012、0030、0144、0088、0033`；占位待补：`0019、0041`；待确认：`0118`。可随快照附回执一起再发用户，不阻塞“非金标快照”落盘（缺口必须在快照里显式标出）。
4. **生成新目录与 `snapshot_labels.csv`+`snapshot_manifest.json`+README+SHA256SUMS**（字段见 §5.2）：只从 `provisional_labels_third_pass.csv` 与两张人工表现值机械构建；人工列空就留空，不用 AI 回填；0097 冲突写入 conflict 字段；所有 `is_gold/freeze_eligible/blind_metric_eligible=false`。
5. **复核哈希**：计算所有 inputs/outputs sha256+bytes，比对 §5.3 与 §1.1；重算 147 图片 SHA；README 顶部非金标声明；zip（可选）后外置 sha256；旧文件不动。
6. **对外口径**：内部消息写“已封 blind_v2 内部非金标快照 vX（147 行，43 条人工状态覆盖，源授权仍 pending，不作盲测/验收）”；不得写“blind_v2 已冻结为金标/已通过验收”。

### B. 要做严格协议 gold freeze（未来，当前 0 行满足）
1. 取得 6 家机构书面授权并逐家核对主体/图片清单/用途/派生物/期限；仅对覆盖的样本与用途更新 `authorization_status`（不能用用户口头替代）；未覆盖/拒绝/范围不明继续 pending。
2. 给 147 条（或新版本）建立人工双标/仲裁记录：至少所有拟入正例需人工独立判断+分歧裁决，不能拿 first/second agent 票+Kimi 模型票充数；复核第二标盲态泄漏后的去留；补全 `adjudication_labels.csv`/`disagreement_report.csv`/`agreement_metrics.csv`。
3. 定案 0097；补全 0019/0041、0118、0012/0030/0144、0088/0033（及所有拟入正例）的类型与真实可见证据；确认 0011/0029/0107/0126/0138 采用“所选一审票证据”或改写为用户自己的可见描述；明确 0118 risk_type 是否保留。
4. 全量 QC：SHA/文件存在/重复与近重复（含与 blind_v1/curated/upc）/允许枚举/证据完整性/partial、no 排除；生成 `agreement_metrics.csv` + 冻结 manifest（含协议 §10 全部字段、`frozen_labels.csv` sha、双标/锁定/解盲/模型调用次数等）；冻结后只读一次，不覆盖，修订走新版本目录。
5. 此时才可谈“盲测指标”；即便冻结，也应诚实记录人工覆盖来源与选择偏差，不宣称独立双盲无偏。

## 7. 缺口清单（按阻塞级别）

| # | 缺口 | 数量/对象 | 阻塞什么 | 下一步/责任人 |
|---|---|---|---|---|
| G1 | 来源授权 pending、无书面回执；模板未发出；0/6 已授权 | 147/147；6 家 | 严格 frozen/gold、对外发布、再分发 | 用户自行确认渠道并发送授权函；书面回执归档；不得编造；当前只能内部快照 |
| G2 | 用户口头“可先冻结”未落盘为独立记录；无 scope/时间 | 1 条指令 | 冻结决定可审计性 | lead 写 `AUTHORIZATION_DECISION.md`（仅内部快照；非机构授权） |
| G3 | bv2_0097 跨表人工状态冲突 | hard25 no(02:28) vs no_label partial(02:36) | 快照合并/任何类别统计 | 用户一句话裁决；快照暂标 conflict_pending；修正 hard25 note 错记 |
| G4 | 人工 yes 中缺 type/evidence | 0012、0030、0144（3 条 status-only）；0118（待确认）；0019、0041（占位） | 严格正例；partial 可审性 | 用户补 type+可见证据/确认 0118；P2 partial 0088、0033 也补 |
| G5 | 正例候选证据为所选 AI 票文字 | 0011、0029、0107、0126、0138（+0118） | 严格 “final_evidence 人工可见证据” | 用户确认采用或改写；无确认不写入 frozen |
| G6 | 人工覆盖不足 | 104/147 未人审（provisional yes 87、partial 17）；42 agreed 未审；58 争议仅 Kimi | 金标/盲测指标 | 若需金标：扩大人审/双标仲裁；否则明确只作非金标内部快照 |
| G7 | 双标非人工、第二标盲态泄漏 | 147 first/second agent；`aggregate_first_pass_stats_received_before_lock=true` | 独立双盲口径 | 记录局限；严格 gold 需人工标注/复核；不得称“独立人工双标” |
| G8 | 协议冻结产物缺失/新快照未锚定 | schemas 仅模板；无 freeze manifest；12-18 快照不含 human 表 | 冻结可复现/可审计 | 按 §5.2 建版本目录、全量 hashes、QA；或后续按协议产物补齐 |
| G9 | 文档滞后/计数错误 | README 说 0 行已填；zip 01:57 空模板；L55 计数；“10/22”旧口径；POST_RELEASE L90 旧 | 归档/对外口径 | 新快照 README 说明旧件；修日志计数需 lead 权限（本任务不改）；对外只引用新快照+本报告 |

## 8. 风险提示

1. **把“临时标签/非金标快照”说成金标或盲测结果**：会重演“未授权/未双标即宣称验收”的合规与学术风险；必须保留 `is_gold=false`、`blind_metric_eligible=false`、`freeze_eligible=false`、pending 字段。
2. **把用户口头内部冻结当机构授权**：用户是项目内部权利人，但不是 6 家来源机构的授权主体；内部快照≠复制/发布/再分发许可；授权函模板未发出，无任何书面白纸，不能补造。
3. **0097 静默二选一**：两边原文都在 `human_reply_log.md`，任何擅自合并都会留下“篡改人类裁决”的审计污点；必须冲突标记/用户确认。
4. **把 AI 票描述充作人工独立证据**：0011 等 6 条若不经用户确认就写成“人工可见证据”，属来源伪记；快照需区分 `human_evidence_origin`。
5. **用 provisional yes 89 直接算召回/漏报**：87 未人审；仅 2 条被抽查且均 no；任何指标都不可靠、且授权未放行；不能作为验收/准确率。
6. **哈希漂移**：人工表/日志刚在 13:03 更新；若再更新而后沿用旧哈希，会破坏可复现性；落盘前必须重算并记录新版本（旧版不改）。
7. **人工选择偏差**：人审对象是硬分歧与临时 no 候选，不是随机样本；即使 43 条全对，也不能外推全 147 准确率。

## 9. 证据索引（本次只读核对的文件）

- 授权/冻结：`reports/real_ehs_blind_v2_candidates/manifest.json`（authorization、freeze_eligible_count、counts）；`first_pass_labels.csv`；`provisional_labels_third_pass.csv`；`provisional_labels_summary.json`；`agreement_report.json`；`pre_annotation_audit.json`；`reports/fusion/blind_v2_authorization_request.md`；`reports/fusion/blind_v2_authorization_contacts.md`（L84–100）；`reports/fusion/swarm_blindv2_integrity.md`/`_annex.md`；`reports/fusion/POST_RELEASE_1218NOON.md`（L90, L94）；`docs/real_ehs_blind_v2_protocol.md`（§3.3,§5,§8,§9,§10）。
- 人工表：`human_review_hard25.csv`、`no_label_human_review.csv`、`human_reply_log.md`、`README_人工复核说明.md`、`no_label_risk_scan.json`、`kimi_hard_disagreements.csv`、`second_pass_labels.csv`、`kimi_third_pass.jsonl`、`kimi_k31pro_hard25.jsonl`、`readonly_snapshot_20261218.json`、`schemas/*.csv`（仅空白表头）。
- 脚本口径：`scripts/blind_v2_provisional_labels.py`（provisional/hard 派生逻辑）；`scripts/blind_v2_no_label_scan.py`（no_label 22 行/readonly 列与 P1/P2 规则）。

---
*本报告只读审计，不构成冻结动作、不生成任何标签、不替代授权；所有计数以 2026-12-19 13:07:44 +08:00 磁盘哈希版本为准。*

# r824 端到端回放：风险 v3.1∪v3.2 并集 × r788 mainpath 编排器（r785 回溯调试，非验收）

> **结论（回溯调试，非验收）**：并集 CSV 原样喂给 `replay_holdout_r785(csv_path=..., debounce_frames=2)` → **auto_candidate 0 / human_review_required 42 / no_candidate_with_abstention 0 / no_candidate 29**，原因是生成时把 42 个有类型行**全部写成 `prediction_status=partial`**，r788 按规则把 partial 一律降为人审，**auto 被清零**。把 status 按 v3.1/v3.2 来源回填（任一模型为 `yes` 即 `yes`，否则 `partial`，否则 `no`）的**并集变体** → **auto 10 / human 32 / none 29**；**候选触达 28/31 = 90.3%**，**静默漏 2/31 = 6.5%**，**端到端保守漏 3/31 = 9.7%**，**auto 样本级精确率 10/10 = 100%**，**auto gold negative 0**。对照 v3.1：静默漏 3→2、保守漏 4→3、候选触达 27→28、auto 9→10（新增 `extkimi_001`，类型命中），auto 样本精度保持 100%；代价是人审 28→32（+4 个新阴性）、全部候选类型槽精度 64.3%→55.8%（auto 槽 64.3%→62.5%）。**原 status 变体在“召回优先”口径下略优于 v3.1；原样 CSV 在路由上不是升级（auto=0）；两者都是 r785 回溯，非独立验收；单帧回放 0 alert 是构造结果，不能测告警召回。**

## 1. 范围与产出

- 输入：`reports/fusion/resident_optimizer/risk_recall/v312_union_predictions_r785.csv`（71 行；v3.1 与 v3.2 各盲评 r785 一次后类型取并集，raw 保守漏 3/31、FP 13/40、gap 0、阳性 abstain 0）。
- 入口：原样复用 `src/mainpath_orchestrator_r788.py::replay_holdout_r785(csv_path=..., debounce_frames=2)`；零模型/零 API/零读图；回放不读 gold，gold 只用于回放后的探索性评分。
- 产出（本轮新增，仅这两个交付物）：`reports/fusion/resident_optimizer/flow_integration/e2e_union_r824.md`、`e2e_union_r824.json`。未改任何既有源码/测试/配置/报告，未 commit；生成器是 scratch 的 `tmp/e2e_union_r824_gen.py`（复用 r823 的回放/探针结构，临时变体 CSV 用完即删）。
- 两轮回放：
  - **A. union CSV 原样**（`union_csv_as_is`）：文件里 42 个有类型行全 `partial`、71 行 `auto_decision_allowed=true`。
  - **B. 原 status 变体**（`union_orig_status_variant`）：类型仍为并集，status 回填为 `yes`（任一来源为 yes）→ `partial`（否则任一为 partial）→ `no`；auto flag 不变。变体 status：yes 10 / partial 32 / no 29。

## 2. 输入血缘与 status 语义（本轮关键）

| 项 | 值 |
|---|---|
| union CSV | `reports/fusion/resident_optimizer/risk_recall/v312_union_predictions_r785.csv` |
| union sha256 | `41d9d35d67801d6399f19d303c34cbe4e9e072eb823e88229fbc8c26f26b0e45` |
| union 行数 / 列 | 71 / 4 列（sample_id, predicted_risk_types, auto_decision_allowed, prediction_status） |
| union status 分布 | yes 0 / partial 42 / no 29（有类型 42 行、空 29 行） |
| union auto_decision_allowed | 71/71 = true |
| v3.1 CSV（sha256 `b76b0cee…c46f0`） | yes 9 / partial 28 / no 34；有类型 37 行；sha256 全值见 JSON |
| v3.2 CSV（sha256 `797c9a17…794a`） | yes 6 / partial 34 / no 31；有类型 40 行；sha256 全值见 JSON |
| 并集类型一致性 | 71/71 行 `union_types == v31_types ∪ v32_types`，0 mismatch；类型槽总数 42→52 |
| gold manifest（仅评分） | `data/real_ehs_independent_holdout_r785/manifest.json`；71 项；sha256 `80d7139c8095741dbba01c42b0f4fd4f6c975a97615e619d244d952b26821afa`；yes 4 / partial 27 / no 40（31 阳性、40 阴性） |
| raw union score | `v312_union_score_r785.json`（sha256 `8c91a0e2…b8f4`）：hits 28、misses 3、miss_rate 0.0968、auto_false_positive_samples 13、abstain_positives 0 |

**status 覆盖对路由的影响（必须说明）**：

- `r788._candidate()` 的规则：`yes` → 可 AUTO（且需类型受支持、非 gap、auto flag true、confidence 合法）；`partial/uncertain/human` → **HUMAN**；`no` 且无类型 → suppressed；`abstain` → ABSTAIN。
- union CSV 生成时“有类型的统一写成 partial、auto=true”，导致 **42 个有类型行全部走 human_review_required**，`auto_candidate` 为 0。这不是并集策略本身的结论，而是 **status 批处理覆盖造成的路由语义变化**。
- 因此同时跑 B 变体，把 status 从 v3.1/v3.2 原预测回填。三种 status 规则下的路由投影（r788 规则，union 无 gap 类型、auto flag 全 true）：

| status 规则 | auto_candidate | human_review_required | no_candidate | auto 样本 / 精度 |
|---|---:|---:|---:|---|
| A. 原样全 partial | 0 | 42 | 29 | 0 / n/a |
| B. yes-any（任一 yes 即 yes） | **10** | 32 | 29 | **10 / 10/10 = 100%** |
| C. 更严的 both-yes（两模型都 yes） | 5 | 37 | 29 | 5 / 5/5 = 100% |

- 变体 B 的 10 个 yes：v3.1 原有 9 个 yes + v3.2 独有的 `extkimi_001`（v3.1 为 partial）。`both-yes` 只保留 `risk_022`、`commons_177`、`extkimi_009`、`epa_big_piney_mercury_spill`、`labshield_055_head` 5 个。
- 变体 CSV 是临时文件（sha256 `1642898a682656b1bb7110fe76142320c97aa9e3513dfa0818ffd63a8ec90968`），回放后已删除，生成器可确定性重建。

## 3. 回放方法与路由口径

- `replay_holdout_r785(csv_path=..., debounce_frames=2)` → `holdout_r785_frames()` → `MainpathOrchestrator(debounce_frames=2)`；每行预测映射到合成 1 秒 tick，**每个 sample 独立 `track_id`**（71 个 track、每 track 仅 1 帧），CSV 行序保留、71 个 `frame_id` 与 CSV `sample_id` 逐行一致。
- 帧优先级：`human_review_required > no_candidate_with_abstention > auto_candidate > no_candidate`；只有 `auto_candidate` 增加连击，连击 ≥2 才产生 alert candidate。所有记录 `confirmed=false`、`confirmed_findings=0`、`auto_confirm=false`。
- 每种输入连续回放 2 次做确定性核对；另用同一 71 帧做防抖/告警/回滚/篡改/`debounce_frames=1` 探针（合成或一次性内存实例，**非 holdout 表现**）。

## 4. 回放结果：路由、候选、队列

| 帧路由 | A. union 原样：帧 / 候选 | B. 原 status 变体：帧 / 候选 |
|---|---:|---:|
| `auto_candidate` | **0** / 0 | **10** / 16 |
| `human_review_required` | **42** / 52 | **32** / 36 |
| `no_candidate_with_abstention` | 0 / 0 | 0 / 0 |
| `no_candidate` | **29** / 0 | **29** / 0 |
| 合计 | **71** / 52 | **71** / 52 |

- 候选条目 52（A：全部人审；B：auto 16 + 人审 36）；人审队列 A=42（`mpq-0001..mpq-0042`）、B=32（`mpq-0001..mpq-0032`）；ABSTAIN 与 suppressed 均 0。
- A 人审候选类型：`reagent_management` 29、`spill_or_obstruction` 13、`packaging_damage` 7、`flammable_near_heat` 3；候选理由 `upstream_partial` 52。
- B auto 候选类型：`spill_or_obstruction` 7、`packaging_damage` 5、`flammable_near_heat` 2、`reagent_management` 2；B 人审候选类型：`reagent_management` 27、`spill_or_obstruction` 6、`packaging_damage` 2、`flammable_near_heat` 1。候选理由：auto `upstream_auto_allowed_candidate_only` 16、人审 `upstream_partial` 36。
- 守卫：auto 候选含 gap 类型（`food_or_drink`/`container_bulging`）**0 条**；`auto_decision_allowed=false` 的 auto 候选 **0 条**；所有 auto 候选 `status=yes`；帧/候选/路由自洽检查全部通过。
- 错误：**0 帧 error、0 fail-closed**；71 帧全部正常路由。

## 5. gold 路由核对（仅探索性评分，不是验收）

| 端到端路由 | A 原样：gold 阳性 / 阴性 | B 变体：gold 阳性 / 阴性 |
|---|---:|---:|
| `auto_candidate` | 0 / 0 | **10 / 0** |
| `human_review_required` | **29 / 13** | **19 / 13** |
| `no_candidate_with_abstention` | 0 / 0 | 0 / 0 |
| `no_candidate` | **2 / 27** | **2 / 27** |
| 合计 | 31 / 40 | 31 / 40 |

- **候选触达（auto 或人审，且预测类型 ∩ gold 类型非空）**：A = B = **28/31 = 90.3%**；未触达 3/31 = 9.7%。
- **静默漏（gold 阳性被路由 no_candidate）**：A = B = **2/31 = 6.5%** —— `labshield_082_head`、`epaextra_002`（两者的 union 预测类型均为空）。
- **端到端保守漏（预测类型与 gold 无交集）**：A = B = **3/31 = 9.7%** —— 2 个静默漏 + 1 个人审类型不匹配 `labshield_164_head`（预测 `reagent_management`，gold 为 `spill_or_obstruction`）。
- **auto 样本级精确率**：A = **n/a（auto 样本 0，无法计算）**；B = **10/10 = 100%**（10 个 auto 样本全为 gold 阳性且类型命中；0 个类型不匹配阳性、0 个 gold 阴性）。
  - B 的 10 个 auto 样本：`risk_022`、`commons_177`、`extkimi_001`、`extkimi_009`、`extkimi_010`、`epaextra_004`、`epaextra_007`、`epaextra_011`、`epa_big_piney_mercury_spill`、`labshield_055_head`。
  - **auto gold negative：A=0（无 auto）、B=0**。**auto 类型槽（探索性）**：A 无；B = 10/16 = **62.5%**（6 个多报槽：spill 2、packaging 2、reagent 2）；v3.1 为 9/14 = 64.3%。
- **人审队列**：A = 29 个 gold 阳性（28 类型命中 + 1 不匹配）+ 13 个阴性；B = 19 个阳性（18 命中 + 1 不匹配）+ 13 个阴性。13 个阴性：`risk_068`、`commons_109`、`commons_115`、`commons_356`、`risk_111`、`commons_095`、`extkimi_003`、`extkimi_004`、`extkimi_005`、`extheat_004`、`extheat_013`、`extheat_015`、`epa_chemicals_above_utensils`。人审只是待复核，不是确认命中。
- **全部候选类型槽（探索性）**：A = B = 29/52 = **55.8%**（52 槽 = auto+人审；v3.1 为 27/42 = 64.3%，并集比 v3.1 多 10 槽只多 2 个命中：`commons_317` 的 heat、`commons_141` 的 reagent）。
- 与 raw union score 对账：`hits_conservative=28`、`misses_conservative=3`、`miss_rate=0.0968`、`abstain_positives=0` 与 e2e 重算完全一致；raw `auto_false_positive_samples=13` = 13 个有非空类型的 gold 阴性，在 r788 下**全部进入人审**（A、B 均是），所以 **e2e auto gold negative 仍为 0**，二者不是同一口径。
- 并以 raw 口径看 v3.1→union 配对转移：阳性 hit→hit 27、hit→miss **0**、miss→hit **1**（`commons_141`）、miss→miss 3；阴性 fp→fp 9、fp→clean 0、clean→fp **4**（`risk_068`、`extkimi_004`、`extheat_013`、`epa_chemicals_above_utensils`）、clean→clean 27。**并集是类型超集：不会丢命中，只净捡回 `commons_141` 一个阳性，同时新增 4 个阴性多报样本。**

## 6. 对照 v3.1（r823）与 v2（r799）

同一 r788 编排器、同一 71 行 holdout、同一 `debounce_frames=2`、同一独立 track 口径；v2 数字取自 `reports/fusion/e2e_replay_dsv2_r799.json`，v3.1 取自 `e2e_v31_r823.json`。

| 指标 | v2（r799） | v3.1（r823） | union 原样（A） | union 原status（B） |
|---|---:|---:|---:|---:|
| 帧路由 auto / human / abstain / none | 12 / 29 / 0 / 30 | 9 / 28 / 0 / 34 | **0 / 42 / 0 / 29** | **10 / 32 / 0 / 29** |
| 候选条目 auto / 人审 / 合计 | 18 / 29 / 47 | 14 / 28 / 42 | 0 / 52 / 52 | **16 / 36 / 52** |
| 人审队列 | 29 | 28 | 42 | **32** |
| auto 样本 gold 阳性 / 阴性 | 9 / 3 | 9 / 0 | 0 / 0 | **10 / 0** |
| auto 样本级精确率（探索性） | 9/12 = 75.0% | 9/9 = 100% | n/a (n=0) | **10/10 = 100%** |
| auto 类型槽精确率（探索性） | 9/18 = 50.0% | 9/14 = 64.3% | n/a | **10/16 = 62.5%** |
| 全部候选类型槽精确率 | — | 27/42 = 64.3% | 29/52 = 55.8% | 29/52 = 55.8% |
| **候选触达（类型命中）/31** | 19/31 = 61.3% | 27/31 = 87.1% | **28/31 = 90.3%** | **28/31 = 90.3%** |
| **静默漏 /31** | 9/31 = 29.0% | 3/31 = 9.7% | **2/31 = 6.5%** | **2/31 = 6.5%** |
| **保守漏 /31** | 12/31 = 38.7% | 4/31 = 12.9% | **3/31 = 9.7%** | **3/31 = 9.7%** |
| 人审 gold 阳性（命中 / 不匹配） | 13（10 / 3） | 19（18 / 1） | 29（28 / 1） | 19（18 / 1） |
| 人审 gold 阴性 | 16 | 9 | 13 | **13** |
| no_candidate gold 阳性 / 阴性 | 9 / 21 | 3 / 31 | 2 / 27 | 2 / 27 |
| alerts / ledger / 审计 ok | 0 / 71 / True | 0 / 71 / True | 0 / 71 / True | 0 / 71 / True |

**相对 v3.1 的净变化（B 变体）**：auto +1（9→10，+`extkimi_001`）、人审 +4（28→32）、none −5（34→29）、候选触达 +1（27→28）、静默漏 −1（3→2）、保守漏 −1（4→3）；auto 阴性 0→0；人审阴性 9→13（+4）；auto 槽精度 −1.8pp、全部槽精度 −8.5pp。A 原样版只有“类型并集”的召回收益（触达 +1、静默 −1、保守 −1），但 auto 9→0、人审 28→42（+14），路由上明显变差。

## 7. 防抖与告警（0 alert 为构造结果）

| 项 | A. union 原样 | B. 原 status 变体 |
|---|---:|---:|
| `debounce_frames` | 2 | 2 |
| 最大连续 auto 帧数 | 0 | 1 |
| debounce 状态分布 | reset 71 | reset 61 / accumulating 10 |
| `alert_candidate_after_debounce=true` | 0 帧 | 0 帧 |
| `alert_triggered_this_frame=true` | 0 帧 | 0 帧 |
| alerts / alert ids / notifications | 0 / [] / 0 | 0 / [] / 0 |
| alert audit | ok=True (n=0) | ok=True (n=0) |

**解释**：每张图独立 track 且只出现一次，连击 ≤1 < 2，`alert_candidate_after_debounce` 全 false；A 因无 auto 连击恒 0。**本次回放不产生、也不检验告警召回率/精确率/持续时序稳定性**；这是单帧回放的设计结果，不是告警路径失败。

**探针（A、B 各跑一遍，全部通过；仅接线验证，非 holdout 表现）**：

1. **同 track 连续 3 帧 auto**：routes `[auto, auto, auto]`、streaks `[1,2,3]`、after_debounce `[false,true,true]`、triggered `[false,true,false]`；生成 1 个 `ALERT-0001`（pending_ack），`source_record_hash` 等于触发帧 hash，第 3 帧 `deduplicated=true`；`RecordingNotifier.sent=0`；`verify_ok=true`。
2. **人审抢占并重置连击**：4 帧 auto / auto+partial / auto / auto → routes `[auto, human, auto, auto]`、streaks `[1,0,1,2]`、triggered `[false,false,false,true]`、人审 1 项、alert 1 个、`verify_ok=true`。
3. **回滚 + 确定性重放**：见 §8（A、B 均通过）。
4. **篡改拒绝**：A、B 均 `ValueError: ledger prefix failed verification; rollback refused`；拒绝后 `_frames`/ledger 长度不变、`verify` 为 false（故意篡改的预期结果）。
5. **`debounce_frames=1` 灵敏度（非默认，非告警召回证据）**：A → routes 不变，**0 alert**（无 auto）；B → routes 不变，**10 个 auto 帧全部触发 alert**（alerts=10，触发帧即 10 个 auto 样本）；两者 `verify_ok=true`。这只说明默认 0 alert 是单帧构造结果。

## 8. 证据链、回滚、审计

| 项 | A. union 原样 | B. 原 status 变体 |
|---|---|---|
| ledger 记录数 | 71 / 71 | 71 / 71 |
| 哈希链 | 首条 prev_hash = 64 个 0；71 条前后链接全部连续；`chain_links_ok=true` | 同左，`true` |
| head hash | `6d398d366fbe283c2da7f66ce70fdabbb5b60c9506716af278c78aecb7ae7890` | `8be968c63b33d6e1e97ea65c5eda3d507f8ad6dd144bfef88a15b2b2b2ee0ff2` |
| evidence audit | `ok=True`，`n_records=71`，`errors=[]` | `ok=True`，`n_records=71`，`errors=[]` |
| alert audit | `ok=True`，n=0 | `ok=True`，n=0 |
| 每帧 trace | 固定 8 步（receive, normalize, route_candidates, resolve_priority, debounce, human_review, alert_candidate, evidence_commit）全部满足 | 同左 |
| 安全不变量 | 所有帧 `confirmed=false`、`confirmed_findings=0`、`auto_confirm=false`；run 级 `auto_confirm_allowed=false`、`wired_into_default_pipeline=false`、`mode=replay_candidate_only` | 同左 |
| 确定性 | 同输入连续 2 次：路由计数、71 个 record_hash、head、alert 计数全一致，审计均 ok | 同左 |
| 回滚（一次性实例） | `rollback_to(69)`：kept 70 / removed 1、`runtime_state_rewound=true`、`frame_count=70`、verify ok；重放第 70 帧 hash 与原一致。再 `rollback_to(0)`：kept 1 / removed 70；重放第 1..70 帧 70 个 hash 逐项一致；最终 ledger=71、head 与原 head 相同、verify ok | 同左（全部通过） |
| 篡改拒绝（一次性实例） | 第 0 帧 `frame_decision` AUTO→NONE：`rollback_to(0)` 被拒，状态未变 | 同左 |

## 9. 延迟估计（确定性编排估算，不是 FPS）

- A：71 帧估算合计 **24.02 ms**，均值 **0.3383 ms/帧**，min 0.30 / max 0.40 ms；按路由：human 42 帧 0.3648 ms 均、none 29 帧 0.30 ms 均、auto 0。
- B：71 帧估算合计 **23.62 ms**，均值 **0.3327 ms/帧**，min 0.30 / max 0.38 ms；按路由：auto 10 帧 0.3320 ms 均、human 32 帧 0.3625 ms 均、none 29 帧 0.30 ms 均。
- 每帧 `latency.estimated_ms` 等于 8 步 trace 之和（逐帧校验通过）；本地热态纯内存 `process_frames` 5 次中位数：A 16.067 ms、B 16.394 ms。**不含 CSV 解析、Python 启动、VLM、detector、图像 I/O、持久化、网络；`measured_fps=null`，不能当 FPS。**

## 10. 判读：union 的 E2E 是否比 v3.1 更好？

1. **按交付的 union CSV 原样（A）：路由上不是，甚至明显变差** —— auto 9→0，42 个有类型样本全进人审；原因是 status 全被覆盖成 partial，属于**输入编码问题**，不是并集策略的失败。它的触达/漏报改善（27→28、静默 3→2、保守 4→3）只来自“类型并集”，与路由无关；auto 精确率因 n=0 不可计算。
2. **按原 status 回填的并集变体（B）：在“少漏报”口径下略优于 v3.1，但代价明确** ——
   - 改善：候选触达 27→28（+1，`commons_141` 由静默变人审命中）、静默漏 3→2（−1）、保守漏 4→3（−1）、auto 9→10（+`extkimi_001`，2 个类型槽命中 gold 的 `spill_or_obstruction`）、auto 样本精度保持 10/10 = 100%、auto 阴性保持 0；
   - 代价：人审 28→32（+4，全是 union 新增的阴性多报：`risk_068`、`extkimi_004`、`extheat_013`、`epa_chemicals_above_utensils`）；人审阴性 9→13；auto 槽精度 64.3%→62.5%，全部候选槽精度 64.3%→55.8%（52 槽只有 29 个命中）。
3. **为什么只是“略优”**：并集是同一批 71 张图上的 OR 集成，类型是超集，按构造**不可能丢命中**，净收益只有 `commons_141` 一个阳性（`extkimi_001` 的 auto 是从 v3.2 的 yes 换来的路由变化）；同时必然带来类型多报（+10 槽，仅 +2 命中，4 个新阴性样本）。这是 r785 上的回溯组合，不是新的独立证据。
4. **口径敏感**：`yes-any` 规则（一模型 yes、另一模型 partial 也 auto）给出 10 个 auto；若要求两模型都 yes（`both-yes`）则只有 5 个 auto、人审 37 个（仍 5/5 = 100%）。选哪种是策略决定，报告同时给出两种投影。
5. **不能声称的**：告警召回（单帧 0 alert 是构造结果）、线上收益、盲测泛化、独立验收（r785 参与过 v3.1/v3.2 设计，gold 也是内部共识+用户裁定）。

## 11. 错误 / 异常 / 注意点

1. **0 帧 error、0 fail-closed**；无缺时间戳/回退/候选非列表；无 gap auto 违规；无 `auto_allowed=false` 的 auto 候选。
2. **status 覆盖是本轮最大陷阱**（见 §2）：直接读 union CSV 会得到 auto 0，不应据此说“并集把 auto 弄没了”；也不应把变体 B 的 auto 10 当作 CSV 原样的结果。
3. **raw union score 对账**：`hits_conservative=28 / misses_conservative=3 / miss_rate=0.0968 / abstain_positives=0` 与 e2e 重算一致；raw `auto_false_positive_samples=13` 等于 e2e 人审阴性 13，不是 e2e auto FP。
4. **既有入口元数据小缺陷（未改源码）**：`replay_holdout_r785(csv_path=...)` 的 `replay.source` 仍硬编码 r787 基线路径；实际输入以 union CSV 的 sha256、71 个 sample_id 顺序/逐行核对为准。
5. **输入被裁剪**：回放只用 4 列 CSV；part JSON 的 confidence/evidence/per_type_checks 未进入编排器（confidence=None 合法），没有 bbox/规则事实；auto 判定不依赖置信度阈值。
6. **既有测试回归**：`.\.venv\Scripts\python.exe -m pytest tests\test_mainpath_orchestrator_r788.py -q` → **12 passed**（既有测试，本次未修改）。
7. `git status` 中其他文件是既有/其他线的改动；本轮只新增 `e2e_union_r824.md/.json`（以及 scratch 生成器 `tmp/e2e_union_r824_gen.py`），未 commit。

## 12. 限制（不得越过）

- **回溯调试，非验收**：r785 已参与 v3.1 诊断/prompt 措辞与 v3.2 prompt 设计；gold 是内部 AI 共识 + 用户裁定，非独立双人双标；小样本（auto n=10，漏报 3 个，差异只有 1 个样本量级）下所有差异都可能受样本波动影响；独立结论需要 fresh blind holdout。
- **单帧回放**：71 张独立静态图，各自独立 track、合成 1 秒 tick、每 track 仅 1 帧；无真实视频时序/连续帧，无法测防抖后告警召回、告警精确率、持续时序稳定性；默认 0 alert 是构造结果，`debounce_frames=1` 的 10 alert 只是灵敏度探针。
- **分段/批量回放（staged）**：两套 prompt 各盲评 71 张后再做类型并集，一次性批量回放；不是流式/在线回放，不测到达时延、乱序、迟到结果、队列积压或并发。
- **延迟是估算**：确定性编排成本估计（常量累加 + 每候选 0.01），排除 VLM/detector/图像 I/O/持久化/网络；内存循环计时仅量级参考，均不是实测 FPS。
- **仅候选闭环**：`auto_candidate` 是待验证候选（`pending_human_confirmation`），不是确认发现；`confirmed_findings=0`、`auto_confirm=false`；未执行人工 ack/resolve，未真实通知（RecordingNotifier mock），未接 server/UI/默认 pipeline。
- **gold 仅探索性**：分类型支持小（flammable 3；ppe/food/container 0），不能作分类型强结论；类型槽精度是探索性辅助口径。
- **并集是回溯集成**：类型 OR 的超集收益只在 r785 上验证，且增益集中于 `commons_141` 一个样本；不能外推线上/盲测；`yes-any` 与 `both-yes` 的取舍属策略选择。
- **口径**：r788 把 partial 一律降人审，e2e auto 只有 `yes`；raw score 的“auto_false_positive_samples”是“非 abstain 且有类型”口径，二者不可混比。

## 13. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe tmp\e2e_union_r824_gen.py
.\.venv\Scripts\python.exe -m pytest tests\test_mainpath_orchestrator_r788.py -q
```

生成器 `tmp/e2e_union_r824_gen.py` 会重建并删除临时变体 CSV，写出 `e2e_union_r824.json` / `e2e_union_r824.md` 同目录的 JSON（`schema: e2e-replay-union-r824-v1`，`not_acceptance: true`，`retrospective_debug_only: true`）。完整机器可读结果（两轮回放的逐帧路由统计、候选类型、gold 路由矩阵、对比表、配对转移、探针、哈希、延迟分项、status 规则灵敏度、限制）见 `reports/fusion/resident_optimizer/flow_integration/e2e_union_r824.json`。

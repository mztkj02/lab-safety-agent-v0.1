# r799 端到端回放：DeepSeek VLM v2 盲评 × r788 mainpath 编排器

## 1. 范围与结论

- 输入：`reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv`（71 行，全 71 张 holdout r785 盲评），原样复用 `src/mainpath_orchestrator_r788.py::replay_holdout_r785(csv_path=..., debounce_frames=2)`；零模型/零 API/零读图；未改任何既有源码、测试、配置或既有报告；未 commit。
- 产出：`reports/fusion/e2e_replay_dsv2_r799.md`、`reports/fusion/e2e_replay_dsv2_r799.json`（临时脚本 `tmp/e2e_replay_r799.py`，不提交）。
- 端到端结果：**71 帧 → `auto_candidate` 12、`human_review_required` 29、`no_candidate_with_abstention` 0、`no_candidate` 30**；人审队列 29；**alert candidates 0、alert triggered 0、confirmed_findings 0**；证据审计与告警审计均 `ok=True`。
- **单帧回放（每图独立 track、仅 1 个合成 tick）在结构上无法满足 `debounce_frames=2`，所以本次 holdout 回放 0 alert 是预期结果，不是告警召回率/误报率证据。** 延迟是编排步骤的确定性估计，不是实测 FPS。全部结论仅为候选闭环接线验证，**不是精度/FPS/验收**。

## 2. 输入血缘

| 项 | 值 |
|---|---|
| CSV | `reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv` |
| CSV sha256 | `858cbb9ffa5663d74d01c5b12b01280b744c9235cd1264b6681cb4dcd31f71de` |
| CSV 行数 / 唯一 ID | 71 / 71（4 列：sample_id, predicted_risk_types, auto_decision_allowed, prediction_status） |
| 3 个原始部分 | `ds_part1/2/3_predictions_v2.json`，24/24/23=71，reviewer 均为 `DeepSeek-V4.1-Flash (account)`，role `vlm_mainpath_v2_ds_r792` |
| 部分↔CSV 一致性 | 71 个 ID、risk types、auto flag、status 全部一致（0 mismatch） |
| gold manifest（仅评分用，未喂给回放） | `data/real_ehs_independent_holdout_r785/manifest.json`，71 项，sha256 `80d7139c8095741dbba01c42b0f4fd4f6c975a97615e619d244d952b26821afa` |
| gold 分布 | yes 4 / partial 27 / no 40（共 31 阳性、40 阴性；内部 AI 共识 + 用户裁定口径，非独立双人标注） |

原始 3 个 part JSON 带 `confidence`/`evidence`/`per_type_checks`；回放 CSV 只有 4 列，`holdout_r785_frames()` 未读取这些字段（confidence 为 None，按合法处理；无 bbox/逐规则事实）。

## 3. 回放方法与路由口径

- 既有入口：`replay_holdout_r785` → `holdout_r785_frames` → `MainpathOrchestrator(debounce_frames=2)`；每行预测映射到合成的 1 秒 tick，**每个 sample 独立 `track_id`**（71 个 track）避免把无关静态图当成同一目标连续帧。
- 帧优先级：`human_review_required > no_candidate_with_abstention > auto_candidate > no_candidate`；仅 `auto_candidate` 增加连击；连击达到 2 才产生 alert candidate；所有记录 `confirmed=false`、`confirmed_findings=0`、`auto_confirm=false`。

### 3.1 帧级与候选级结果

| 帧路由 | 帧数 | 候选条数 | 口径 |
|---|---:|---:|---|
| `auto_candidate` | **12** | **18** | 上游 `yes`（12 条，含 6 条多标签）+ 非 gap + `auto_allowed=true` → 待验证 auto 候选 |
| `human_review_required` | **29** | **29** | 上游全部 `partial`（29 条，含 2 条 `food_or_drink`/`auto=false`）；入人审队列 `mpq-0001..mpq-0029` |
| `no_candidate_with_abstention` | **0** | 0 | CSV 中没有任何 `abstain` 状态 |
| `no_candidate` | **30** | 0 | 上游 `no` 且无候选 |
| 合计 | **71** | **47** | — |

- 候选理由：`upstream_partial` 29、`upstream_auto_allowed_candidate_only` 18。
- auto 候选类型：`spill_or_obstruction` 10、`packaging_damage` 5、`flammable_near_heat` 2、`reagent_management` 1。
- 人审候选类型：`reagent_management` 18、`flammable_near_heat` 6、`food_or_drink` 2、`spill_or_obstruction` 2、`packaging_damage` 1。
- 覆盖缺口守卫：auto 候选含 `food_or_drink`/`container_bulging` 0 条（2 条 `food_or_drink` partial 均进入人审）。

### 3.2 与 r792 ds_score 口径的差异（重要）

- `ds_score_r785` 的 "auto" = `auto_decision_allowed=true` 且非 abstain，因此该口径下 auto 样本为 30 阳性 + 18 阴性 = 48 条（auto-only 命中 19/30，阴性自动误报 18/40）。
- r788 编排器按更保守的优先级把 **全部 `partial` 降为 `human_review_required`**，只有 `yes` 才可能成为 `auto_candidate`。因此端到端 auto 候选仅 12 个样本，不能与 r792 的 "auto-only" 数字直接对比为精度变化。
- 端到端 "auto 或人审可触达候选"（预测类型 ∩ gold 类型非空）为 19/31，与 r792 conservative hits 19 同源同数；但其中仅 9 个走 auto candidate、10 个走人审（另 3 个人审阳性类型不匹配，9 个阳性完全静默）。
- 端到端 `abstain=0`：CSV 没有 `abstain` 状态；2 条 `auto=false` 的 `partial` 按照优先级成为 `human_review_required`（而非 `no_candidate_with_abstention`）。

## 4. gold 路由核对（仅探索性评分，不是验收）

`manifest.json` 只在回放完成后用于对照；回放本身不读取 gold。

| 端到端路由 | gold 阳性（31） | gold 阴性（40） | 样本数 |
|---|---:|---:|---:|
| `auto_candidate` | 9 | 3 | 12 |
| `human_review_required` | 13 | 16 | 29 |
| `no_candidate_with_abstention` | 0 | 0 | 0 |
| `no_candidate` | 9 | 21 | 30 |

- **候选可触达（auto 或人审，且预测类型∩gold 非空）**：19/31 = 61.3%，miss 12/31 = 38.7%（与 r792 conservative hit/miss 19/12 相同口径）。
- **auto-dispatched 阳性**：9 个 gold 阳性样本全部类型命中（0 个类型不匹配阳性）；auto 候选样本中另 3 个为 gold 阴性（`extkimi_004`、`extkimi_005`、`extheat_004`）。探索性样本级 precision 9/12 = 0.750，**不是验收精度**（n=12、单次内部 gold、样本级而非按类型）。
- **人审队列**：13 阳性（10 类型命中 + 3 类型不匹配：`commons_323`、`commons_357`、`labshield_164_head`） + 16 阴性。人审只是待复核，不是已确认命中。
- **静默漏报**：`no_candidate` 中有 9 个 gold 阳性（`commons_245`、`commons_092`、`commons_108`、`commons_311`、`commons_317`、`commons_321`、`commons_324`、`commons_141`、`epaextra_002`）；`no_candidate` 另有 21 个阴性。
- 结论仍是：**候选闭环不改变保守漏报 12/31**；auto 候选子集变小（12 vs 48），且没有 alert/确认产出，不能据此宣称端到端精度或召回提升。

## 5. 防抖与告警（本次 0 alert；单帧不能测告警召回）

回放实测（71 帧，每 track 仅 1 帧）：

| 指标 | 结果 |
|---|---:|
| `debounce_frames` | 2 |
| 最大连续 auto 帧数 | 1 |
| debounce 状态分布 | reset 59 / accumulating 12（达到 2 的帧 0） |
| `alert_candidate_after_debounce=true` 帧 | 0 |
| `alert_triggered_this_frame=true` 帧 | 0 |
| alerts / alert ids / notifications | 0 / [] / 0 |
| alert audit | ok=True（n=0） |

**解释**：每张图独立 track 且只出现一次，连击永远 ≤1 < 2，`alert_candidate_after_debounce` 在 71 帧上全为 false；所以本次回放**不产生也未检验告警召回率、告警精确率、持续时序稳定性**。这是单帧回放的设计结果，不是告警路径失败。

为确认接线仍可用，另做合成重复帧探针（仅接线验证，非 holdout 表现）：

1. **同 track 连续 3 帧 auto**：routes `[auto, auto, auto]`，streaks `[1,2,3]`，triggered `[false, true, false]`；生成 1 个 `ALERT-0001`（`pending_ack`），其 `source_record_hash` 等于触发帧 `record_hash`，第 3 帧 `deduplicated=true`；`RecordingNotifier.sent=0`（仅 mock 候选，不真实发送）；`verify_ok=true`，alert audit `ok=true, n=2`。
2. **人审抢占并重置连击**：同 track 4 帧为 `auto`、`auto+partial(human)`、`auto`、`auto` → routes `[auto, human, auto, auto]`，streaks `[1,0,1,2]`，triggered `[false,false,false,true]`，人审 1 项、alert 1 个、`verify_ok=true`。

## 6. 证据链、回滚、审计

| 项 | 结果 |
|---|---|
| ledger 记录数 | 71 / 71 |
| 哈希链 | `record_hash = sha256(prev_hash + canonical_json(record))`；首条 `prev_hash` = 64 个 0；71 条前后链接全部连续 |
| head hash | `0a096e44c379ee5800ba22add05e92db9acd0ad64d7a89ab494639f5cf4bfcc3` |
| evidence audit | `ok=True`，`n_records=71`，`errors=[]`，hash 算法/ledger schema 符合既有定义 |
| alert audit | `ok=True`，`n=0`，head 为 64 个 0（无告警事件） |
| 每帧 trace | 固定 8 步（receive, normalize, route_candidates, resolve_priority, debounce, human_review, alert_candidate, evidence_commit）全部满足 |
| 安全不变量 | 所有帧 `confirmed=false`、`confirmed_findings=0`、`auto_confirm=false`；run 级 `auto_confirm_allowed=false`、`wired_into_default_pipeline=false`、`mode=replay_candidate_only` |
| 确定性 | 相同输入连续回放 2 次：路由计数、71 个 `record_hash`、head hash、alert 计数全部一致，审计均 ok |
| 回滚（真实 71 帧，一次性实例） | `rollback_to(69)`：kept 70 / removed 1，`runtime_state_rewound=true`，`frame_count=70`，verify ok，回滚后重放第 70 帧得到与原第 70 帧相同的 hash；再 `rollback_to(0)`：kept 1 / removed 70，重放第 1..70 帧 70 个 hash 与原结果逐项一致，最终 ledger=71、head 与原 head 相同、verify ok |
| 篡改拒绝（一次性实例） | 故意把第 0 帧 `frame_decision` 从 AUTO 改为 NONE：verify 变 false；`rollback_to(0)` 抛 `ValueError: ledger prefix failed verification; rollback refused`；调用后 `_frames`/ledger 长度不变（3/3），状态未被回滚 |
| 临时 store 往返 | `ShadowEvidenceStore`（tmp 临时目录，已清理）：`append_run` ok、重复 append 幂等 ok、重载 `verify_ledger`/`verify_audit` 均 ok、人审队列导出 29 项 |

## 7. 延迟估计（确定性编排估算，不是 FPS）

- 71 帧估算合计 **23.40 ms**，均值 **0.3296 ms/帧**，min 0.30 / max 0.36 ms；每帧 `latency.estimated_ms` 等于其 8 步 trace 之和（已逐帧校验）。
- 按路由：human 29 帧 / 10.44 ms / 0.36 ms 均；auto 12 帧 / 3.96 ms / 0.33 ms 均；none 30 帧 / 9.00 ms / 0.30 ms 均；abstain 0。
- 按步骤合计：receive 1.42；normalize 4.02；route_candidates 2.60；resolve_priority 0.71；debounce 1.42；human_review 1.87；alert_candidate 0.71；evidence_commit 10.65 ms。
- 另测本地热态纯内存 `process_frames` 5 次：`[14.884, 16.037, 15.683, 15.87, 17.969]` ms，中位数 **15.87 ms**；不含 CSV 解析、Python 启动、VLM、detector、图像 I/O、持久化、网络，**不能当 FPS**。
- `measured_fps=null`。**估算明确排除 VLM、detector、image_io、persistence、network**，不能据此声称 ≥1 FPS。

## 8. 真实错误 / 异常 / 注意点

1. **0 帧错误、0 fail-closed**：71 帧全部正常路由；`error_frames=[]`；无缺时间戳/时间戳回退/候选非列表等异常；无 gap auto 违规；无 `auto_allowed=false` 的 auto 候选。
2. **既有入口的元数据小缺陷（未改源码）**：`replay_holdout_r785(csv_path=...)` 返回的 `replay.source` 仍硬编码为 r787 基线路径 `reports/fusion/vlm_mainpath_baseline_r787/predictions_r785.csv`，即使传入 v2 CSV 也不变。本次实际输入已用 v2 CSV 的 sha256、71 个 sample_id 逐行/顺序核对以及 3 个 part JSON 对账确认；报告不依赖该元数据字段。建议后续在 r788 入口把 `replay.source` 改为传入路径（本次按要求未改既有文件）。
3. **输入被裁剪**：回放只用 4 列 CSV；part JSON 的 confidence/evidence 未进入编排器（confidence=None 合法），也没有 bbox/规则事实；`auto` 判定不依赖置信度阈值。
4. **无告警**：0 alert candidate 是单帧独立 track 的必然结果；不能声称有任何告警召回；synthetic 探针只证明重复帧时防抖/去重/跨链有效。
5. **既有测试回归**：`.\.venv\Scripts\python.exe -m pytest tests/test_mainpath_orchestrator_r788.py -q` → **12 passed in 0.18s**（改动前已存在、本次未修改）。

## 9. 限制（不得越过）

- **单帧回放**：71 张独立静态图，各自独立 track、合成 1 秒 tick、每 track 仅 1 帧；无真实视频时序/连续帧，故无法测防抖后告警召回、告警精确率、持续时序稳定性；0 alert 是构造结果。
- **分段/批量回放（staged）**：盲评原本分 3 批（24/24/23）完成，再合并为单个 CSV 一次性回放；不是流式/在线回放，不测到达时延、乱序、迟到结果、队列积压或并发。
- **延迟是估算**：确定性编排成本估计（常量累加），排除 VLM/detector/图像 I/O/持久化/网络；热态内存循环计时也仅作量级参考，均不是实测 FPS。
- **仅候选闭环**：`auto_candidate` 只是待验证候选（`pending_human_confirmation` 之前的状态），不是确认发现；`confirmed_findings=0`、`auto_confirm=false`；未执行人工 ack/resolve，未真实通知（RecordingNotifier mock），未接 server/UI/默认 pipeline。
- **gold 仅探索性**：内部 AI 共识 + 用户裁定 manifest，非独立人工双标，支持度小；任何 precision/miss 数字都只是路由核对，不是验收。
- **口径差异**：r788 把 partial 降为人审，auto 候选由 r792"auto 允许"口径的 48 样本缩减为 12 样本；不能把两套 auto 数字当同一指标比较。

## 10. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe .\tmp\e2e_replay_r799.py
.\.venv\Scripts\python.exe -m pytest tests/test_mainpath_orchestrator_r788.py -q
```

完整机器可读结果（路由计数、候选类型、gold 路由矩阵、探针、哈希、延迟分项、限制）见 `reports/fusion/e2e_replay_dsv2_r799.json`（`schema: e2e-replay-dsv2-r799-v1`，`not_acceptance: true`）。

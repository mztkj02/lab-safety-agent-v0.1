# 端到端 Shadow 风险编排器 v2（orchestrator r750 / task-110）

- 模块：`src/autonomous_risk_orchestrator.py`；测试：`tests/test_autonomous_risk_orchestrator.py` **44 passed**（`pytest -q`，0.41s）；同批相关回归（orchestrator + risk_policy_gate + heat_activity_state + autonomous_risk_shadow + risk_policy_profile）**234 passed**（0.84s）。
- 配置：只读 `config/risk_policy_r746.json`（默认 `policy_hash=b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`，`window_s=15.0`/`window_source="policy"`）；零 API；不写默认/blind/旧数据；未 git commit。
- **Shadow 原型；未接默认 pipeline / runtime / 存储；不产生 confirmed finding，不自动确认；不是验收或真实视频准确率证明。** 本文件仅新增 r750 三份产物。

## 1. 定位与架构

把已有 shadow 组件接成端到端可回放的风险决策链，输入是**已结构化的逐帧候选记录**（不是原始像素）：

```
structured frame record
  {timestamp_s|ts_ms, frame_id, camera_id, track_id,
   candidates:[{risk_type + gate 字段 + evidence...}], heat_observation?}
        │
        ▼
[1] 输入校验 / 每轨时间线（非负、有限、非 bool、不回退；失败 → fail-closed）
        │
        ▼
[2] 每 (camera_id, track_id) HeatActivityState（src/heat_activity_state.py）
      heat_observation -> update()；无 observation 的候选帧按帧时间戳前向投影
        │
        ▼
[3] 候选评估
      flammable_near_heat：候选缺 heat 字段 → 用投影/状态补齐；候选显式字段 vs 状态冲突 → 保守 human
      其它 6 类：字段原样
      -> risk_policy_gate.evaluate_candidate(policy, merged_candidate)
        │
        ▼
[4] 帧级汇总：human_review > risk_candidate > suppressed > no_candidate
        │
        ├─▶ [5] 每轨防抖状态机：连续 risk_candidate>=debounce_frames -> alert_candidate_after_debounce
        │        （pending_human_confirmation，只是待人工确认的告警候选，不是 confirmed finding）
        ├─▶ [6] human_review -> human_review_queue（pending_human_review，持续累积）
        └─▶ [7] append-only 哈希链证据账本（每帧一条，含 policy_hash/window/候选原证据摘要/原因/heat state）
```

复用关系：`HeatActivityState` + `to_gate_fields`（r749，用户口径 3B：熄灭后 ≤15s 余热仍 active，可调 0–300）；`evaluate_candidate`（r747，用户 7 条口径）；`load_policy`/`validate_policy`/`effective_policy_hash`（r746 profile）。本模块只导入这三个 shadow 模块与标准库（测试用 AST 断言），不导入 pipeline/runtime/storage，不做任何文件写入。

## 2. 接口

### 2.1 `ShadowRiskOrchestrator(policy=None, window_s=None, debounce_frames=2)`

- `policy=None`：`load_policy()` 读取并校验仓库默认 profile；传入 mapping 则 `validate_policy` 后深拷贝为内部副本。非法 policy 在构造时抛 `PolicyValidationError`（配置错误，不是帧输入）。
- `window_s=None`：用 policy 的 `residual_heat_active_window_s`（默认 15）。显式传入 0..300 时，**同步写入内部 policy 副本**的该参数，使热状态机与 gate 用同一窗口；`policy_hash` 记录内部生效 profile 的 hash，**调用方 policy 对象不被修改**。非法值（<0、>300、NaN/inf、bool、字符串）抛 `ValueError`。
- `debounce_frames`：整数 ≥1（默认 2）；bool/0/负数/小数/字符串/None 抛 `ValueError`。
- 只读属性：`policy_hash`、`window_s`、`window_source`（`"policy"`/`"explicit_override"`）、`debounce_frames`、`ledger`、`human_review_queue`（深拷贝）、`track_states`（每轨快照）、`verify_ledger()`。
- 方法：`process_frame(record) -> dict`（**永不抛出**，异常一律 fail-closed）、`process_frames(records) -> list[dict]`、`rollback_to(record_index) -> dict`（可选，仅账本层，见 §6）。
- 顶层便捷函数 `orchestrate(frames, policy=None, window_s=None, debounce_frames=2) -> dict`：返回 `{frames, n_frames, ledger, ledger_verify, human_review_queue, track_states, policy_hash, window_s, window_source, debounce_frames, shadow_only, confirmed, confirmed_findings:0, auto_confirm_allowed:False, auto_confirm:False, wired_into_default_pipeline:False}`。

### 2.2 输入帧记录

```json
{
  "timestamp_s": 12.5,                       // 或 "ts_ms": 12500；有限、非负、非 bool；优先 timestamp_s
  "frame_id": "f-0012",
  "camera_id": "cam-a", "track_id": "t-1",  // 缺省归一为 unknown_camera / unknown_track
  "candidates": [
    {"risk_type": "flammable_near_heat", "distinct_flammable": true,
     "same_bench": true, "no_barrier": true, "distance_cm": 20,
     "evidence": {"bbox": [10,20,30,40], "...": "任一 JSON 值"}}
  ],
  "heat_observation": {"heat_observed": true} // 可选；热信号字段同 HeatActivityState
}
```

- 每帧记录只描述一个 `(camera_id, track_id)` 轨迹；多轨通过多帧/多 track 记录。（若需一帧多轨，外层按 track 拆记录即可。）
- 缺 `candidates` 或 `candidates: []` → 合法的 no_candidate 帧（可用于只更新热观测的帧）。
- `heat_observation` 可带 `heat_observed`/`active_indicator`/`heat_active` 任一字段（语义完全沿用 HeatActivityState：显式 True 优先、全 False 为负、缺/None/非 bool 为 unclear）；其时间戳统一取**帧时间戳**（帧时间线权威），`frame_id` 取帧的；它携带的 `ts_ms`/`timestamp_s` 被覆盖。
- 输入从不被修改：所有内部处理基于 `_json_safe` 深拷贝（非有限浮点转字符串、未知对象转 `<TypeName>`、集合确定性排序、环/超深安全标记）；输出也都是独立拷贝。

### 2.3 输出帧结果（节选）

`frame_decision`（=`decision`）：`no_candidate | risk_candidate | human_review | suppressed`。
每帧恒有：`confirmed_findings: 0`、`auto_confirm_allowed: False`、`auto_confirm: False`、`shadow_only: True`、`confirmed: False`、`wired_into_default_pipeline: False`。

| 字段 | 含义 |
| --- | --- |
| `candidate_results[]` | 每候选的 gate 结果（`decision`、`gate_decision`、`reasons`、`evidence_used`、`policy_hash`、`evidence_sha256` 等）+ `candidate_index` + `heat` 元信息 + `input_evidence_summary` + `input_evidence_sha256` |
| `heat_state` | 该轨最新 HeatActivityState 状态（尚无热观测则 `None`）；含 `active_state`、`reason`、`last_heat_seen_ts`、`age_since_last_heat_s`、`residual_heat`、`window_s`、`window_source`、`policy_hash` |
| `debounce` | `debounce_frames_required`、`consecutive_risk_frames`、`alert_candidate_after_debounce`、`debounce_state`、`previous_debounce_state`、`previous_alert_candidate_after_debounce`、`alert_triggered_this_frame` |
| `alert_candidate_after_debounce` / `alert_status` | 达到防抖阈值时为 `True` / `"pending_human_confirmation"`；否则 `False` / `None` |
| `human_review_enqueued` / `human_review_queue` | 本帧是否入队 / 当前队列深拷贝快照（元素见 §5） |
| `ledger_index`、`prev_hash`、`record_hash` | 本帧入账位置与链哈希 |
| `policy_hash`、`window_s`、`window_source` | 生效口径 |
| `error`、`fail_closed` | 正常帧 `None`/`False`；fail-closed 帧错误码/`True` |

候选 `heat` 元信息：`applicable`、`source`（`state_merged`/`state_unavailable`/`candidate_explicit`）、`candidate_explicit_heat`、`merged_fields_filled_from_state`、`state_active_state`、`state_active`（投影后的 active 判定 True/False/None）、`projected_heat_fields`、`conflict`、`conflict_reason`、`gate_heat_fields`（实际送 gate 的 `heat_active/residual_heat/last_heat_off_age_s`）、`heat_state_reason`。

## 3. 热状态合并 / 投影规则（flammable_near_heat）

每 `(camera_id, track_id)` 一个 `HeatActivityState`。**所有帧**的 `heat_observation` 都会先 `update()` 该轨状态（即使本帧没有候选）；候选帧无 `heat_observation` 时，状态**不前进**（`heat_state.timestamp_s` 保持上次观测时间），但在评估时按**帧时间戳**前向投影（`age_now = ts - last_heat_seen_ts`，窗口取生效 `window_s`）：

| 最新 state | 帧时投影出的 gate heat 字段 | 判定 |
| --- | --- | --- |
| 无状态（从未观测） | `heat_active=None, residual_heat=None` | gate → `human_review`（`heat_activity_unknown`） |
| `unclear`（信号缺/None/非 bool/状态机异常） | None/None（附已有 age） | gate → `human_review` |
| `active`（可见热活动），`age_now <= window` 且同帧观测（age=0） | `heat_active=True, residual_heat=False` | 可 `risk_candidate` |
| `active`（可见热活动或余热），`0 < age_now <= window` | `heat_active=False, residual_heat=True, last_heat_off_age_s=age_now` | 可 `risk_candidate`（余热 active） |
| `active` 且此前已显式熄灭（`residual_heat=True`），`age_now > window` | `False/False`, age=age_now（`projected_residual_heat_expired_after_15s`） | `suppressed`（无 active 热） |
| `active` 仅因旧可见热指示（`residual_heat=False`）且 `age_now > window`、之后无新观测 | None/None（`stale_visible_heat_beyond_window_without_observation`） | **保守 `human_review`**（既不能断定在燃也不能断定已熄） |
| `inactive`（显式负信号且超窗，或从未见热且显式负） | `False/False`, age=投影 age 或原 age | `suppressed`（`no_active_heat`） |

候选自身 heat 字段（`heat_active`、`residual_heat` 至少一个非 None 即视为显式）：

1. **候选缺 heat 字段**：从投影字段补齐（非 None 的才补；全部不可用 → 原样送 gate → human）。
2. **候选显式 heat 字段**：保留；仅把缺失（None）的 `heat_active`/`residual_heat`/`last_heat_off_age_s` 用投影字段补上。
3. **冲突 → 保守 human_review**：`heat_conflict=True`，`decision="human_review"`，`reasons` 追加 `heat_state_candidate_conflict:...` 与 `heat_conflict_conservative_human_review`；原 gate 判定保留在 `gate_decision` 供审计：
   - 投影状态 `active`（含余热 ≤ 窗口），候选显式 active 信号为假（如 `heat_active=False, residual_heat=False`）；
   - 投影状态 `inactive`（明确无热/余热超窗），候选显式 active（`heat_active=True` 或 `residual_heat=True`）；
   - 该轨已有 state 但为 `unclear`/stale，候选却显式声称热状态。
   - 该轨**从未有任何热状态**且候选自带显式字段 → 无冲突，按候选字段交 gate（`source="candidate_explicit"`，`state_active=None`）。
4. 非 `flammable_near_heat` 候选完全不做 heat 合并（`heat.applicable=False`，`evidence_used` 不含 heat 字段）。

说明：显式 `heat_active=True`（可见热）优先于余热；余热只按 `last_heat_seen_ts` 计时。`set_param(...,"residual_heat_active_window_s",30)` 或 `ShadowRiskOrchestrator(window_s=30)` 后同一序列在 off+20s 由 `suppressed` 变 `risk_candidate`（测试覆盖）。

## 4. 决策表

### 4.1 候选级（`risk_policy_gate` 原样，heat 冲突覆盖除外）

| 条件 | 候选 decision |
| --- | --- |
| ppe 等 7 类满足 gate 风险条件（如 hands_on + 缺 gloves；active 热 + 独立明确易燃物 + 同台 ≤50cm + 无隔挡） | `risk_candidate` |
| 字段缺失/不明/灰区（未知 risk_type、heat unknown、远距标签、旧渍、empty packaging、遮挡…） | `human_review` |
| 明确正常/豁免（006、visitor、三件套齐全、火源不 active、距离>50、有隔挡、未开封…） | `suppressed` |
| flammable 候选 heat 与轨道状态冲突 | **强制 `human_review`**（原 `gate_decision` 保留） |

### 4.2 帧级汇总（优先级从高到低）

| 条件 | frame_decision |
| --- | --- |
| 无候选（且非 fail-closed 异常） | `no_candidate` |
| 任一候选 `human_review`（含未知类型/heat 冲突） | `human_review`（整帧保守人审，不因其它 risk 候选升级为 risk） |
| 否则任一候选 `risk_candidate` | `risk_candidate` |
| 全部 `suppressed` | `suppressed` |

`reasons` 含 `candidate_counts:risk_candidate=a,human_review=b,suppressed=c`（no_candidate 时 `no_candidates_in_frame`）及对应规则名。

## 5. 防抖 / 告警候选 / 人审队列

每轨 `(camera_id, track_id)` 独立维护 `consecutive_risk_frames`、`debounce_state`、`alert_candidate_after_debounce`：

| 本帧 frame_decision | 计数 | `alert_candidate_after_debounce` | `debounce_state` |
| --- | --- | --- | --- |
| `risk_candidate` | +1 | `count >= debounce_frames` | `accumulating` 或 `alert_candidate_after_debounce` |
| `human_review` | 0 | False | `human_review` |
| `no_candidate` / `suppressed` | 0 | False | 之前非 idle → `reset`，否则 `idle` |
| fail-closed（human 或 no_candidate） | 0 | False | human 帧 `human_review`，否则 `reset`/`idle`（不推进风险连击） |

- 只有**连续** `risk_candidate` 帧才累计；中间任何非 `risk_candidate`（含 `human_review`、`suppressed`、`no_candidate`、fail-closed）都会打断并归零。风险消失后的首个非风险帧报告 `debounce_state="reset"`。
- `alert_triggered_this_frame=True` 只在从“未达阈值”跨到“达到阈值”的那一帧为真；之后连续 risk 帧保持 `alert_candidate_after_debounce=True` 但 `alert_triggered_this_frame=False`。
- 告警候选只是 `alert_status="pending_human_confirmation"` 的候选信号：**不入人审队列、不写 finding、不 auto-confirm、不改变 confirmed_findings=0**（`debounce_frames=1` 时首帧 risk 即 alert）。
- 人审队列 `human_review_queue`：每个 `frame_decision=="human_review"` 的帧追加一条（含 fail-closed 帧与 heat 冲突帧），`queue_id="hrq-0001"` 递增；`status="pending_human_review"`；含 `frame_id`、`timestamp_s`、`camera_id/track_id/track_key`、`reasons`、`error`、`ledger_index`、`record_hash`、`candidate_summaries`（risk_type/decision/gate_decision/reasons/heat_conflict）、`shadow_only:true`、`confirmed:false`、`confirmed_findings:0`、`auto_confirm:false`。队列不因风险消失/重置而被清空（待人工处理）；返回快照为深拷贝。

混合演示（默认 policy，debounce=2，同一轨 cam-a::t1；合成数据，实际运行输出）：

| ts | frame_id | 输入要点 | frame_decision | alert | debounce_state | heat_state | ledger |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.0 | ppe-0 | ppe 缺 gloves | risk_candidate | False | accumulating | None | 0 |
| 1.0 | ppe-1 | ppe 缺 gloves | risk_candidate | **True** | alert_candidate_after_debounce | None | 1 |
| 2.0 | heat-on | 明火+易燃物 20cm | risk_candidate | True | alert_candidate_after_debounce | active | 2 |
| 12.0 | heat-off-10s | 熄后 10s（obs false） | risk_candidate | True | alert_candidate_after_debounce | active（residual） | 3 |
| 28.0 | heat-off-26s | 熄后 26s | suppressed | False | reset | inactive | 4 |
| 29.0 | heat-no-obs-stale | 无新 heat obs、无候选热字段 | suppressed | False | idle | inactive | 5 |
| 30.0 | ppe-after | ppe 缺 gloves | risk_candidate | False | accumulating | inactive | 6 |

该演示 `ledger.verify() = {ok: true, n_records: 7, head_hash: fcdb64873ab1e088fd467ee158f79bb9d8df1e475d8c2f8b8a7a64b457a6fa86, errors: []}`。

## 6. 证据账本（哈希链）

- 内存 append-only 列表；每处理一帧（含 malformed fail-closed 帧）追加一条 `EvidenceLedger` entry：`{index, prev_hash, record, record_hash}`。
- **哈希定义**：`record_hash = sha256((prev_hash + canonical_json(record)).encode("utf-8")).hexdigest()`；`canonical_json` = `sort_keys=True, separators=(",",":"), ensure_ascii=False, allow_nan=False`；创世 `prev_hash = "0"*64`；`record.seq = entry.index` 参与校验。`record` 不含 `record_hash`。
- 每条 `record` 覆盖：`schema`、`policy_hash`、`window_s`、`window_source`、`timestamp_s`、`frame_id`、`camera_id/track_id/track_key`、`frame_decision`、`reasons`、`error`、`fail_closed`、`candidates[]`（`candidate_index`、`risk_type`、`routed_risk_type`、`decision`、`gate_decision`、`reasons`、`policy_hash`、`evidence_used`、`heat_conflict`、`heat` 元信息含 `gate_heat_fields`、`input_evidence_summary`（候选原始 `evidence` 的 JSON-safe 深拷贝）、`input_evidence_sha256`（`sha256(canonical_json(evidence))`））、`heat_state`、`debounce`、`alert_candidate_after_debounce`、`alert_triggered_this_frame`、`alert_status`、`human_review_enqueued`、`human_review_queue_id`、`human_review_queue_length`、`shadow_only`、`confirmed:false`、`confirmed_findings:0`、`auto_confirm_allowed:false`、`auto_confirm:false`、`wired_into_default_pipeline:false`、`seq`。
- `verify_ledger(entries)`（纯函数，支持导出/反序列化后的账本）与 `ledger.verify()` 返回 `{ok, n_records, head_hash, errors:[{index,error,detail?}], first_bad_index, hash_algorithm, ledger_schema}`；**不抛异常**。逐条校验：entry 结构、`index==i`、`record.seq==i`、`prev_hash` 链接（首条为创世）、重算 `record_hash`。可检测：改 record 任一字段、改 candidate 证据摘要、改 record_hash、改 prev_hash、改 seq、删中间条目、交换/reorder、追加伪造条目、非 mapping 条目、非列表输入。
- `ledger.entries` 暴露实时列表（约定只读；便于导出/篡改演练），`snapshot()` 返回深拷贝，`to_json()/from_json()/from_json` 类方法支持持久化校验（本模块不写文件/不落生产）。
- **可选 `rollback_to(record_index)`**：`ledger.rollback_to(i)`/`orchestrator.rollback_to(i)` 保留 `entries[0..i]`（含 i），先校验前缀未被篡改，否则 `ValueError` 拒绝；成功后 `kept`/`removed`/`head_hash`/`ledger_verify`，返回 `runtime_state_rewound:false`。**仅账本层截断**：不回滚 orchestrator 的热状态/防抖计数/人审队列（文档与返回值明示），之后追加从保留头哈希继续链接；`out-of-range`→`ValueError`，非 int→`TypeError`。默认不截断（append-only）。

## 7. 异常输入 fail-closed

`process_frame` 外层兜底 `try/except`；帧级校验失败时不抛异常、不更新热状态/不推进防抖连击/不产生 risk：

| 输入问题 | 错误码 | frame_decision | 是否入人审队列 |
| --- | --- | --- | --- |
| `timestamp_s<0` / `ts_ms` 换算后 <0 | `negative_timestamp` | 有候选/候选字段异常/整条记录不可解析 → `human_review`；可确认无候选（`candidates:[]` 或缺省）→ `no_candidate` | 前者入队 |
| 缺失时间戳 | `missing_timestamp` | 同上 | 同上 |
| 时间戳为字符串/bool | `invalid_timestamp_type` | 同上 | 同上 |
| NaN/inf | `non_finite_timestamp` | 同上 | 同上 |
| 记录非 mapping（如 `None`、列表） | `record_not_mapping` | `human_review`（无法排除风险） | 入队 |
| `candidates` 非 list/tuple | `candidates_not_list` | `human_review` | 入队 |
| 任一候选非 mapping | `candidate_not_mapping` | 整帧 `human_review`，候选编译为 human 占位（`gate_decision=None`，不调用 gate） | 入队 |
| `heat_observation` 非 mapping | `invalid_heat_observation` | 有候选 → `human_review`，无候选 → `no_candidate` | 前者入队 |
| 同轨时间倒退（`ts < last_frame_ts` 或 `< heat_state.last_ts`） | `timestamp_regression` | 有候选 → `human_review`（候选占位 human，不调用 gate，不推热状态）；无候选 → `no_candidate` | 前者入队 |
| 热状态机返回 `error` | `heat_state_error:<code>` | 按有/无候选 fail-closed | 有候选入队 |
| 其它未预期异常 | `orchestrator_exception:<Type>` | 同上（最后兜底） | 有候选入队 |

fail-closed 帧同样入账（`fail_closed:true`、`error`、`gate_decision:None` 占位；`heat_state` 保持原值，`timestamp_s` 非法时为 `None`），并计入 `consecutive_risk_frames=0`。正常 `no_candidate` 帧不视为异常、不计 fail_closed。

## 8. 测试（44 项，全合成数据）

命令：`.venv\Scripts\python.exe -m pytest tests/test_autonomous_risk_orchestrator.py -q` → **44 passed in 0.41s**。覆盖（≥task-110 要求 12 项）：

1. no candidate（`candidates:[]`/缺省/仅热观测）；
2. PPE 缺 gloves → `risk_candidate`，证据摘要/sha256/原因/policy_hash；
3. 防抖：连续 2 帧 risk → 第 2 帧 alert（`pending_human_confirmation`），第 3 帧不重复触发；`debounce_frames=1/2/3` 阈值；非法参数拒绝；
4. 可见热 active + 独立易燃物同台 ≤50cm 无隔挡 → risk；
5. 熄后余热 10s / 边界 15.0s → risk；15.1s → suppressed；
6. 无 heat_observation 候选帧的时间投影：显式熄后 12s 仍 risk、20s suppressed；旧可见热 15s 后 stale → human；
7. unknown/no heat state → human + 入队；unclear 热观测 + 候选显式 → 冲突 human；首次显式负信号 → 无热 suppressed；
8. 重激活（t=31 明火）重置余热窗口，随后 5s 余热 risk；
9. 多候选帧：risk+suppressed→risk；risk+human(未知类型)→human 并只入队 1 条；全 suppressed→suppressed；
10. 多轨独立（热/防抖各自计数）；同 track_id 不同 camera_id 独立；
11. 防抖 reset：risk,risk,none→reset；risk,suppressed→reset；risk,human→human_review；重新累计；
12. 人审队列：pending 条目字段、queue_id/ledger_index/record_hash 对账、队列不因风险消失清空、快照/返回值为深拷贝、入队仅 human 帧；
13. malformed/负时间戳/缺时间戳/字符串/NaN/inf/bool/ts_ms 负值/非 mapping 记录/candidates 非列表/候选非 mapping/坏 heat_observation → 全部 fail-closed 不崩溃，错误码与入队/不入队符合 §7，账本仍 verify ok；负时间戳无候选 → no_candidate + error；
14. 同轨时间倒退 → human/fail-closed、打断连击、不推进热状态；fail-closed 帧不改热状态，下一有效帧仍正确 residual；
15. 账本链：逐条独立重算 hash、创世/prev 链接、seq、record 覆盖字段（policy_hash/window/evidence 摘要/sha/heat/debounce/alert_status）；JSON 往返 verify；8 种篡改检测（改 record/改证据/改 hash/改 prev/删中间/交换/改 seq/追加伪造）分别在正确 index 报错；实时账本篡改→verify false 并可恢复；
16. policy override 15→30：default 在熄后 20s suppressed，policy30 risk（reason `residual_heat_within_30s`，heat_state.window_s=30，hash 改变，原 policy 不变）；显式 `window_s=30` 同步驱动热状态与 gate；`window_s=5` 时熄后 6s suppressed；非法 window 拒绝；
17. inputs/policy/evidence 不被修改；输出修改不污染输入/状态/账本；
18. 混合运行 + `orchestrate()`：递归遍历所有帧/候选/热状态/队列/账本/候选结果，`confirmed_findings==0`、`auto_confirm_allowed==false`、`auto_confirm==false`、`shadow_only==true`、`confirmed==false`；fail-closed 帧入队；
19. 确定性：同输入重放两次（orchestrate 与逐帧）结果/账本/哈希完全一致；`ts_ms` 与等价 `timestamp_s` 产出完全一致；
20. 候选显式 heat 与轨道状态冲突两个方向（state inactive + cand active → gate_decision=risk 被 override human；state active + cand inactive → gate_decision=suppressed 被 override human）；部分显式字段（仅 `residual_heat=True`）从投影补齐 heat_active/age → risk；无轨道状态时显式 heat 候选按自身字段评估且不冲突；非 flammable 候选不合并 heat；
21. 账本 `rollback_to` 前缀成功/越界/类型错误/篡改前缀拒绝/回滚后重追加链连续；
22. 模块仅导入 shadow 三组件 + 标准库、无文件写入、无 `wired_into_default_pipeline: True`；便捷别名 `ingest_frame`/`verify`、`verify_ledger(orch.ledger)`、`ledger[i]`/`len(ledger)`/迭代、帧结果 `candidates` 别名与 `candidate_results` 一致。

相关回归一并通过：`tests/test_risk_policy_gate.py`、`tests/test_heat_activity_state.py`、`tests/test_autonomous_risk_shadow.py`、`tests/test_risk_policy_profile.py` + 本测试 = **234 passed**（0.84s）。

## 9. 限制（明确边界）

- **输入是结构化候选，不是原始像素**：本模块不做检测、OCR、VLM、证据抽取；候选的 `risk_type`/gate 字段/`evidence`/`heat_observation` 均由上游给定（测试全部为手写合成值）。检测器/证据抽取器尚未接入本 orchestrator。Kimi 结构化 A4 字段（r750 task-113）目前是离线 JSON 资产，尚未接到此链路。
- **未接默认/未接流式运行时/未写生产存储**：只能通过显式构造 `ShadowRiskOrchestrator`/`orchestrate()` 调用；不改 default pipeline、blind_v2、旧数据、config；账本仅内存（`to_json()` 由调用方决定是否落盘，模块不写文件）。
- **合成测试不是真实视频回放、不是验收、不是准确率/安全指标**：15s 余热语义依赖带时间戳的观测序列；真实视频帧率、时间戳抖动、目标跟踪 ID 切换/丢失、漏检热源、候选字段噪声均未在此验证。
- **不自动确认**：`confirmed_findings` 恒 0、`auto_confirm_allowed`/`auto_confirm` 恒 False；`alert_candidate_after_debounce` 只是待人工确认告警候选；`human_review_queue` 条目全是 `pending_human_review`，无自动处置/关闭/确认逻辑。
- **语义边界**：① 每帧记录单轨（一帧多轨需上层拆帧）；② 热状态仅按 `(camera_id, track_id)` 单轨维护，不做跨轨/跨相机热度融合；③ 候选帧无 `heat_observation` 时采用时间投影（熄后余热超窗=suppressed；旧可见热超窗无新观测=unclear→human）；有显式候选 heat 且无轨道状态时信任候选字段——这是本 r750 的明确约定，可再由用户口径确认；④ 显式 `window_s` 覆盖写入内部 policy 副本并反映在 `policy_hash`，不等同于修改仓库 config；⑤ 账本 rollback 仅截断账本，不回滚运行时状态；⑥ unknown 风险类型/畸形字段交由 gate/our fail-closed 一律 human，不尝试猜测。
- **shadow_only**：所有输出带 `shadow_only:true`、`confirmed:false`、`wired_into_default_pipeline:false`；不得据此宣称自动确认、验收或真实部署。

## 10. 下一步

1. **接入上游结构化证据**：把 Kimi/A4 结构化字段（如 `kimi_a4_structured_fields_r750.json` 的每帧候选 gate 字段+证据引用+bbox/槽位）适配为 `ShadowRiskOrchestrator.process_frame` 的记录格式；同时接入星火/检测器（PPE、热源、易燃物、标签、鼓胀等）的候选输出，保留 `evidence` 原摘要与来源哈希；候选抽取/合并层不含确认逻辑。
2. **真实视频回放**：用带时间戳的逐帧轨迹（track_id/camera_id 稳定化后的记录）+ 真实 `heat_observation` 序列回放，先离线 shadow 评估防抖/人审队列命中与误报、15s 边界；需预注册评测与人工审计，结果只作 shadow 证据，不作为验收。
3. **人审与账本落盘**：为 `human_review_queue` 提供人工处理接口（仅记录人工结论，不自动确认）；账本导出/持久化 + 独立 `verify_ledger` 巡检；任何默认/生产接入需另行评审与用户授权。

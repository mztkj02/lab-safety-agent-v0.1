# code_audit_r896_review — 独立复核 / 状态机 / 证据链逐行审计

- 审计员：`audit-review`（独立代码审查，不参与这些文件的实现）
- 审计时间：2026-12-21T22:28:38+08:00
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 范围：`src/autonomous_risk_orchestrator.py`、`src/second_opinion_review.py`、`src/human_review_loop.py`
- 只读：未修改 app/src/ui/tests，未联网、未调模型、未 commit、未删数据；只写了本报告的两个文件和 `D:\XHHinfo\tmp` 下的只读复现脚本。
- 口径：只查 bug、反人性设计、应有而没有的功能、证据链/回滚/并发问题；**不评价准确率分数**。

## 0. 快照与覆盖

| 文件 | 当前行数 | sha256 | mtime | 已读行号 |
|---|---:|---|---|---|
| `src/autonomous_risk_orchestrator.py` | 1283 | `2cc3000459beb2ed06fb73e5c4a27fe155b61457d8b1c7abce3aad32cec69fc2` | 2026-12-21 21:43:03 | 1–1283（全） |
| `src/second_opinion_review.py` | 1495 | `c5963004ccfb66b8c213bd40a0b3ac973384dd663bbee6f18960a82edc29dfec` | 2026-12-19 02:49:51 | 1–1495（全） |
| `src/human_review_loop.py` | 822 | `66a1adb5df60d264f1f37a5576d946ca313a8c18f85766e33a231a971deb1c86` | 2026-12-21 08:57:15 | 1–822（全） |

- **逐行覆盖：3600 / 3600 行（100%）**，按 200–400 行顺序分段通读，不只 grep。
- 跨文件只读查证（非全量）：`src/heat_activity_state.py:104-204`；`src/post_arbitration_audit.py:1-129`；`src/models.py:1-112`；`src/events.py:210-289,340-436`；`src/shadow_evidence_store.py:160-389,390-689,700-830`；`app/server.py:3850-4019,4190-4359`；`tests/test_second_opinion_review.py:1-150`；`tests/test_reviewloop_fix_r841.py:1-100,360-529`；`tests/test_autonomous_risk_orchestrator.py`、`tests/test_orchestrator_cacheguard_r895.py` 用 grep 定位相关断言。
- 未覆盖：`shadow_evidence_store.py` 1–159、`events.py` 1–209/290–339、其余测试、`ui` 全部、`self_evolution.py`（另 lane 负责）。不声称审查过这些部分。
- 基线测试（只读）：`test_second_opinion_review.py` + `test_second_opinion_facts_bridge.py` + `test_autonomous_risk_orchestrator.py` + `test_orchestrator_cacheguard_r895.py` + `test_reviewloop_fix_r841.py` + `test_review_loop_r788.py` → **90 passed in 1.93s**。这些测试未覆盖下面 R896 的边界（复现脚本已单列）。

## 1. 总表

| ID | 严重度 | 类型 | 标题 | 位置 | 信心 | 旧账 |
|---|---|---|---|---|---|---|
| **ORCH-01** | P1 | DESIGN | `rollback_to` 只截断 ledger，heat/debounce/人审队列不回滚；队列锚点会被重写成错位/指向新记录 | `src/autonomous_risk_orchestrator.py:400-426,660-697,913-943,1169-1182` | 确认 | 新增 |
| **SO-01** | P1 | BUG | 第二意见把 `rejected`（已判误报）用 `downgrade/uncertain` 改回 `uncertain`，属于状态升级 | `src/second_opinion_review.py:12-21,1206-1246,1271-1282` | 确认 | 新增 |
| **ORCH-02** | P2 | BUG | `evidence_reused` 用 `bool(...)` 转真值：字符串 `"false"` 被当缓存复用，连续风险帧永远不累计、告警永不触发 | `src/autonomous_risk_orchestrator.py:664-669,695,1140-1141` | 确认 | 新增 |
| **ORCH-03** | P2 | BUG | 同一 `frame_id`/同一时间戳的重放被当两帧，单次观察即可凑满 debounce 出告警候选 | `src/autonomous_risk_orchestrator.py:1101-1106,670-674` | 确认 | 新增 |
| **ORCH-04** | P2 | BUG | `head_hash` 在 ledger 头损坏时返回全零 GENESIS，而 `verify()` 返回 `None`；外部锚点会得到“合法空账本” | `src/autonomous_risk_orchestrator.py:287-293,335-340` | 确认 | 新增 |
| **ORCH-05** | P2 | BUG | 轨道 key 用 `f"{camera_id}::{track_id}"` 裸拼，不同 camera/track 可碰撞共享 heat/debounce | `src/autonomous_risk_orchestrator.py:869-871,1096-1099` | 确认 | 新增 |
| **SO-02** | P2 | DESIGN | 顶部口径说独立性必须显式 dict 声明，`_normalize_independence` 却接受裸 `True` 并给 `second_opinion:independent` | `src/second_opinion_review.py:18-19,262-283,500-501` | 确认 | 新增 |
| **SO-03** | P2 | MISSING | 第二意见引擎没有任何生产调用方/开关入口；`should_trigger` 写了但只被测试导入 | `src/second_opinion_review.py:1-8,216-256`；`reports/fusion/second_opinion_review.md:30,37` | 确认 | 新增 |
| **HR-01** | P2 | DESIGN | 首次 undo 会在 `event_reviews` 留一条 `undo` 行；它成为 latest，之后先前仍生效的复核再也 undo 不了 | `src/human_review_loop.py:690-702,711-716` | 确认 | 新增 |
| **HR-02** | P2 | BUG | `auto_evolve=False` 时 submit/resolve 仍关闭 shadow queue，undo 却被 `if self.auto_evolve` 跳过关队列恢复 | `src/human_review_loop.py:579-586,734-739`（resolve 652 同理） | 确认 | 新增 |
| **R883-P2-6** | P2 | BUG | 「待复核」三套口径仍不一致（list_pending vs /api/events queue_count vs summary） | `src/human_review_loop.py:208-242`；`app/server.py:3858-3867`；`src/events.py:375-376` | 确认 | **r883 仍存在** |
| **R883-P3-11** | P2 | BUG | `_next_ledger_index()` 仍在锁外预测 review mirror 的 index 并写入 shadow queue，并发 review 会偏 | `src/human_review_loop.py:307-312,325-327`；`src/shadow_evidence_store.py:80,105-114` | 确认（代码仍在） | **r883 仍存在**（旧 P3，按本表尺缩为 P2） |
| **R883-P2-12** | P2 | BUG | 自动 case/草案写路径无锁非原子；复核自动建草案与 `/api/feedback` 并发会丢 case/版本 | `src/human_review_loop.py:386-392`；`src/self_evolution.py:153-158,679-684,783-784` | 确认（代码仍在） | **r883 仍存在** |

**统计（含 r883 仍存在）：** 总 13；P0=0、**P1=2**、P2=11；BUG 9 / DESIGN 3 / MISSING 1 / SECURITY 0；新增 10 条，r883 仍存在 3 条。
**最重三条：ORCH-01（P1，回滚不完整，已撤销证据仍驱动告警）、SO-01（P1，误报结论被“降级”动作重新激活为 uncertain）、ORCH-02（P2，`"false"` 被当真值，告警链静默失效）。**

---

## 2. 新发现详情

### ORCH-01 — `rollback_to` 只截 ledger，不回收状态；证据链锚点错位（P1 / DESIGN / 确认）

- 位置：`src/autonomous_risk_orchestrator.py:400-426`（EvidenceLedger）、`:660-697`（debounce）、`:913-943`（入队）、`:1169-1182`（orchestrator rollback）。
- 证据原文：
  > `400-406`: “Optional explicit truncation: keep entries[0..record_index] inclusive. … This is a ledger-level operation only: the orchestrator's heat/debounce/queue state is NOT rewound …”
  > `1176-1178`: `result = self._ledger.rollback_to(record_index)` / `result["runtime_state_rewound"] = False` / `result["runtime_state_note"] = "heat/debounce/human_review_queue state is not rewound by ledger rollback"`
  > `969-970`: `ledger_index: entry["index"]`, `record_hash: entry["record_hash"]`（人审队列条目保留了旧 index/hash）
- 触发条件：在已有 risk 帧、human_review 帧之后调用 `orch.rollback_to(i)`，然后继续 `process_frame()`。
- 复现（`D:\XHHinfo\tmp\audit_r896_review_probe2.py` / `probe3.py`，只读内存对象）：
  - `risk` 帧 index0、`risk` 帧 index1、非法候选帧 index2 → `human_review` 入队 `hrq-0001`（`ledger_index=2`, `record_hash=dc5fcc1f`）。`rollback_to(1)` 报 `ok=True, removed=1`，队列仍有 1 条。再处理新帧 `f4` 拿到 `ledger_index=2, record_hash=bff37e31` → **队列的 `record_hash` 与 `ledger[2]` 已不相等**，指向的却是另一帧 `f4`；`ledger.verify()` 仍 `ok=True`（不校验队列）。
  - 另一序列：human_review index0 入队 → risk index1（count1）→ risk index2（count2、`alert_candidate_after_debounce=True`）→ `rollback_to(0)` 删掉 2 条 risk 记录。`track_states['c::t']` 仍是 `consecutive_risk_frames=2, alert=True`；下一帧新的 risk 直接 `alert_candidate_after_debounce=True`、`alert_triggered_this_frame=False`——**ledger 里已没有任何支撑告警的连续两帧**。
- 影响：名为 rollback，实际只删审计日志：heat 状态、debounce 告警、人审队列全部保留旧轨迹；后续追加复用 index 后，队列的 `ledger_index/record_hash` 可指向无关记录，复核/追责会拿错证据；且 `verify_ledger()` 无法发现队列错位。属于证据链和回滚语义的核心缺口（模块 docstring 如实写了“不 rewind”，但不能让 API 在隔天继续产生不一致）。
- 修法：`rollback_to` 要么在锁内从截断后的 ledger 回放/重建 heat+debounce+queue（并返回 `runtime_state_rewound=True`），要么明确改名为 `truncate_ledger_only` 并进入 `requires_rebuild` 状态、禁止继续 `process_frame` 直到 `rebuild_from_ledger()`；队列条目不得保留指向已截断段的 `ledger_index`，应清除或保留 `record_hash` 可校验映射。另加 `verify_queue_anchors()` 并在 verify 中校验。
- 测试建议：rollback 后断言 `track_states`、`human_review_queue`、新帧的 `ledger_index` 三者一致；对 `record_hash` 做“队列条目 → ledger[index]”全量对账；覆盖 rollback 后继续 append 的场景。

### SO-01 — `rejected` 被 downgrade/uncertain 改回 `uncertain`：状态升级未被拦（P1 / BUG / 确认）

- 位置：`src/second_opinion_review.py:12-21`（“只能弱化”承诺）、`:1206-1246`（目标状态选择与 same_status 判断）、`:1271-1282`（写回）。
- 证据原文：
  > `12-13`: “第二意见只能弱化原结论（downgrade / reject / uncertain），不能确认或升级。”
  > `1206`: `target = UNCERTAIN if verdict in ("downgrade", "uncertain") else REJECTED`
  > `1207`: `# downgrade / reject / uncertain 永远不会提升 status；只检查属性是否被抬高。`
  > `1208`: `check_attribute_upgrades()` 只检查 `severity` / `confidence`，没有检查 `status` 的强弱顺序。
- 触发条件：对 `status="rejected"` 的 finding（已判误报）调用 `evaluate_second_opinion(... verdict="downgrade" 或 "uncertain")`。
- 复现（`D:\XHHinfo\tmp\audit_r896_review_probe.py`）：before `status=rejected, severity=uncertain, confidence=0.15, rule_status=uncertain` → after `status=uncertain, severity=uncertain, confidence=0.15, review_verdict=second_opinion_downgrade, needs_human_review=True`；`counts={"triggered":1,"applied":1,"upgrade_blocked":0,...}`，`evaluations[0].action="downgrade"`。模块自己的 cap 也表明 rejected 比 uncertain 更弱：`REJECT_CONFIDENCE_CAP=0.20 < DOWNGRADE_CONFIDENCE_CAP=0.49`。
- 影响：一条已判误报的 finding 被“只许降级”的第二意见重新激活为 `uncertain`（并 `needs_human_review=True`），下游状态机/报告会把它当再次待确认的风险，违反“只能弱化”的硬约束，属于误判口径错误。
- 修法：定义状态强弱顺序（例如 `rejected < uncertain < warning < confirmed`），对 `downgrade/reject/uncertain` 的目标先算 `_status_rank(target) > _status_rank(original_status)` 就加入 `blocked_reasons`（`status_upgrade:rejected->uncertain`）并走 `_finish_blocked`，不要只比 severity/confidence。`facts-only` 路径也应复用同一排序（`_evaluate_facts_only` 现在只拦 confirm->confirmed 与 warning，从 `rejected` 升到 `warning` 已会被拦，但 `rejected -> uncertain` 不会）。
- 测试建议：对 `{confirmed, warning, uncertain, rejected}` × `{downgrade, uncertain, reject}` 的 12 格状态转移做参数化表，断言“目标不比原状态更强”；特别加 `rejected + downgrade -> upgrade_blocked` 用例。

### ORCH-02 — `evidence_reused` 的 `bool()` 把字符串 `"false"` 当 `True`，告警链静默失效（P2 / BUG / 确认）

- 位置：`src/autonomous_risk_orchestrator.py:1140-1141`（`evidence_reused=bool(record.get("evidence_reused"))`）、`:664-669`（reused 分支不 +1）、`:695`（回显 `bool(evidence_reused)`）。
- 触发条件：上游 JSON 把布尔写成字符串 `"false"`（或 `"0"`、非空 list/dict），或误传 `1`。其余字段合法、两个连续 risk_candidate 帧。
- 复现（`pwsh` one-liner，只读内存）：`evidence_reused="false"` 两帧 → `[('risk_candidate',0,'idle',True,False), ('risk_candidate',0,'idle',True,False)]`（count 始终 0、alert False、回显 `evidence_reused=True`）；同样的两帧 `evidence_reused=False` → count 1→2、alert 第二帧 True。
- 影响：一个序列化类型错误会让所有风险帧被当“缓存/近重复复用”，`consecutive_risk_frames` 永远 0、`alert_candidate_after_debounce` 永远 False——这是静默漏告警，方向是 fail-open，而不是 fail-closed；审计记录却把 `evidence_reused` 写成 True，事后看不出输入原本是字符串。
- 修法：严格校验 `evidence_reused`：`v = record.get("evidence_reused", False); if not isinstance(v, bool): 走 fail_closed 或按 False 并记 `error="invalid_evidence_reused"`；evidence_reused=v`。在 `_transition_debounce` 里同样只接受 bool。
- 测试建议：参数化 `{"false":False?}`/`"0"`/`1`/`[]`/`{}`/`None` 看是否拒绝；断言非法类型不会让连续风险帧零计数；保留原 `False/True` 行为测试。

### ORCH-03 — 同一 `frame_id` 重放被计成连续两帧，单次观察可触发 debounce 告警（P2 / BUG / 确认）

- 位置：`src/autonomous_risk_orchestrator.py:1101-1106`（只拒绝 `ts < last_ts`，同 ts 允许）、`:670-674`（risk_candidate 无条件 `+= 1`）、`:869-871`（按 camera/track 取状态；不看 frame_id）。
- 触发条件：上游重试/重放同一帧（同 `frame_id`、同 timestamp、同 candidates），或同一帧被两个 worker 各提交一次。
- 复现：同一个 `fr` 连续 `process_frame(fr)` 两次 → 第 1 次 `risk_candidate, count=1, alert=False`；第 2 次 `risk_candidate, count=2, alert=True, alert_triggered_this_frame=True`。全流程无去重、无“同帧”报错。
- 影响：debounce 的语义是“连续两帧都有风险”，实际变成“只要收到同一条消息两次”，重试即可造出 `alert_candidate_after_debounce` 候选；人工复核队列/告警审计会被重复计数污染。
- 修法：按 `(camera_id, track_id, frame_id)` 保存最近已处理 frame_id（可设 TTL/滑窗），重复帧直接返回 `duplicate_frame` 的病态结果（写 ledger 但不改 streak）; 或要求 per-track timestamp 严格递增，至少拒绝完全相同的 `(frame_id, timestamp)`。不能只依赖时间回归（相同 ts 是合法的）。
- 测试建议：同帧提交两次应不增加 streak、不触发 alert；两个不同 frame_id 同 ts 应正常计数；旧 frame_id 在回放窗口内重复仍应 no-op。

### ORCH-04 — 损坏 ledger 头的 `head_hash` 变成 GENESIS，而 `verify()` 返回 `None`（P2 / BUG / 确认）

- 位置：`src/autonomous_risk_orchestrator.py:287-293`（`verify_ledger` 的 head）、`:335-340`（`EvidenceLedger.head_hash` property）。
- 证据原文：
  > `336-340`: `def head_hash(self) -> str:` … `head = self._entries[-1].get("record_hash") if isinstance(self._entries[-1], Mapping) else None` / `return head if isinstance(head, str) else GENESIS_HASH`
  > `288-293`: 非 Mapping 或 `record_hash` 不是 str 时 `head = None`。
- 复现（`audit_r896_review_probe2.py`）：把 `o.ledger.entries[-1]["record_hash"] = None` 后，`verify()['ok']` 为 `False`、`verify()['head_hash']` 为 `None`，而 `o.ledger.head_hash == "000…000"`（GENESIS）。
- 影响：任何拿 `ledger.head_hash` 做外部锚点/签名/“已同步到哪”的调用者，在链尾被篡改/写坏时得到的是与“空账本”同值的全零串，不是错误，会静默把损坏当成从头开始，也无法与 `verify()['head_hash']` 对账。
- 修法：`head_hash` 在尾条 `record_hash` 非 `str` 时应返回 `None`（或让 property 调 `verify()` 并传播错误）；类型标注改为 `str | None`。可另加 `head_hash_verified()`。测试覆盖尾条损坏、空 ledger、普通 ledger 三态并断言两 API 一致。
- 测试建议：同上；再加 `to_json()/from_json()` 后把末条 `record_hash` 置 null 重验。

### ORCH-05 — camera_id/track_id 用 `::` 裸拼 key，跨相机轨道碰撞（P2 / BUG / 确认）

- 位置：`src/autonomous_risk_orchestrator.py:869-871`（`key = f"{camera_id}::{track_id}"`），`:1096-1099`（同样拼 key 后 `_get_track`）。
- 触发条件：ID 来自配置/上游且可含 `::`，例如 `camera_id="a::b", track_id="c"` 与 `camera_id="a", track_id="b::c"`。
- 复现（只读内存）：两帧分别用上述两个组合 → `track_states` 只有 `['a::b::c']` 一个 key；第一帧 `consecutive_risk_frames=1`，第二帧同一 key 直接 `count=2, alert_candidate_after_debounce=True`。
- 影响：两路不同相机的风险帧被拼成同一连续轨迹，共享 heat state/debounce/queue；可以造成误告警，也可以让另一路帧重置本路已积累的 streak（漏告警）；队列条目的 camera_id/track_id 与 track_key 不一致，审计难定位。
- 修法：内部用 `tuple[str, str]` 做 `_tracks` 的 key；需要写入 ledger/queue 的 `track_key` 用无歧义编码（如 `json.dumps([camera_id, track_id])` 或 `f"{len(camera)}:{camera}{track}"`），并保留原 camera_id/track_id 字段。测试三种含分隔符 ID 的隔离。
- 测试建议：上述碰撞样例必须得到两个 track_states、两条独立 streak；含 `::` 的合法 ID 不应互相影响。

### SO-02 — 独立性口径冲突：裸 `True` 可当独立验证，与文件顶部声明相反（P2 / DESIGN / 确认）

- 位置：`src/second_opinion_review.py:18-19`（“独立验证必须显式声明 `independence={"independent": True, "reasons": [...]}`。非独立、未声明或格式不对一律视为非独立”）、`:262-283`（bool 分支）、`:500-501`（doc 又说“也接受裸 bool”）。
- 证据原文：`278-282`: `if isinstance(independence, bool): return {"independent": independence, "reasons": ["independent_declared"] if independence else ["independence_not_established"]}`。
- 复现（`audit_r896_review_probe.py`）：`evaluate_second_opinion([confirmed finding], {"R1":{"verdict":"confirm"}}, independence=True)` → `independent=True, outcome=confirm_maintained, source=second_opinion:independent`，无需任何 reasons。
- 影响：调用方从 JSON/config 传一个布尔就能把同源复核标成独立；审计里自动补出 `independent_declared` 假理由。对 “confirm 只能独立验证”的规则，这是一条绕过路径。即便接口 doc 说接受裸 bool，模块顶部的安全口径与下游消费者都会把它当独立证据。
- 修法：只接受 Mapping 且 `independent is True` 且有显式 non-empty reasons；删除 bool 分支，或至少把裸 `True` 映射为 `independent=False` 并记 `independence_not_declared_as_mapping`。统一一处 docstring。测试 `True`、`{"independent":True}` 无 reasons 均不应获得 `second_opinion:independent`。
- 测试建议：上述两例 + 正常 dict 例；断言 source 与 audit.independent。

### SO-03 — 第二意见引擎未接任何生产入口；默认关闭实际上“无处可开”（P2 / MISSING / 确认）

- 位置：`src/second_opinion_review.py:1-8`（说明由 `should_trigger` 决定并“由调用方显式调用”）、`:216-256`（should_trigger）；`reports/fusion/second_opinion_review.md:30,37` 明确“未接 pipeline…需后续由执行器…接`”。
- 证据：对 `app/`、`src/`、`tests/` 的全文 grep 只命中自身与 `tests/test_second_opinion_review.py`（`second_opinion_facts_bridge.py` 是另一个 facts 重入文件，不是这个 1495 行的 verdict 引擎，未 import 本模块）；`app/server.py` 没有 import；`configs/config` 没有 `second_opinion` 键。`selective_escalation.py:26` 只有报告文件名引用，不调用本模块。
- 触发条件：用户/运维打开任何配置想启用第二意见；或在 GUI/CLI 期望“默认关闭但可开”。
- 影响：整个引擎是死代码：`should_trigger` 永远没人调用、`evaluate_second_opinion` 永远拿不到模型意见；设计上的“第二意见”安全网实际不存在，但文件头“默认关闭”会让人以为存在开关。这是该有但缺失的接线，不是准确率问题。
- 修法：在 shadow runner/执行器加显式默认 off 的 config 开关与一次调用（不改变主报告、只写 shadow 结果）；若本迭代明确不做，改文件头/文档为“未接线的 prototype”，从产品功能清单移除，避免误导。加一条从 config 到 evaluate 的集成 smoke（stub answer），断言默认 off 不触发、开启后只写 shadow。
- 测试建议：配置默认关闭（无调用）；开启后 1 个 uncertain finding 进入评估；主 finding 不被修改。

### HR-01 — 一次 undo 写入的 `undo` 行成为 latest，阻止对仍生效的先前复核继续 undo（P2 / DESIGN / 确认）

- 位置：`src/human_review_loop.py:690-702`（`latest` 必须是 target，且 `target` 要能在 `human_review_actions` 找到）、`:711-716`（undo 也插一条 `event_reviews`，`action="undo"`，`review_id=undo_review_id`）。
- 证据原文：
  > `690-696`: `latest = conn.execute("SELECT review_id FROM event_reviews WHERE event_id=? ORDER BY reviewed_at DESC, rowid DESC LIMIT 1", ...)` / `target_id = requested_id or latest["review_id"]` / `if ... latest["review_id"] != target_id: raise ValueError("只能撤销最新一条复核记录")`
  > `711-716`: `INSERT INTO event_reviews (... action ... ) VALUES (undo_review_id, event_id, "undo", ...)`
  > `701-702`: undo 行在 `human_review_actions` 没有对应行 → `raise ValueError("找不到可撤销的复核记录")`
- 复现（`D:\XHHinfo\tmp\audit_r896_review_probe5.py`）：同一事件 `confirm`（r1）→ `change-types`（r2）→ `undo(r2)` 成功，事件回到 `confirmed`（r1 仍生效）。随后 `undo(r1)` 直接 `ValueError: 只能撤销最新一条复核记录`；不带 review_id 的自动 undo 也因 latest 是 undo 行而 `ValueError: 找不到可撤销的复核记录`。`verify_evidence().ok` 仍 True——这不会报错，但功能被锁死。
- 影响：复核/撤销是线性栈，一旦撤销一次就再也撤不回更早但仍生效的复核（除非再提交一条新的假复核再撤），用户只能重做；有“撤销”按钮却不可用，且事件历史中的 `undo` 行被当成审计行却没有 human_review_actions 本体，“只能撤销最新一条”的检查因此误伤。
- 修法：latest 查询排除 `action='undo'` 的行（或保存 `effective_review_id` 指针）；校验“target 之后没有另一个未 undo 的 review”；undo 后把“最新有效复核”设为 target 的前一条未撤销动作。另可以让 undo 行也写一行 human_review_actions（但更干净是查询修正）。
- 测试建议：confirm→change-types→undo→undo(confirm) 两步都应成功并各自 verify_evidence；在中间插入 note 也测试；undo 后再次提交新复核仍只能 undo 最新。

### HR-02 — `auto_evolve=False` 时 submit 仍关 shadow queue，undo 不恢复（P2 / BUG / 确认）

- 位置：`src/human_review_loop.py:579-586`（submit 无条件 `_mark_shadow_queue_closed`）、`:734-739`（undo 只有 `if self.auto_evolve:` 才 `_restore_shadow_queue`）；`:652` 的 resolve 也是无条件 close。
- 证据原文：`584`: `shadow_queue = self._mark_shadow_queue_closed(before, reviewer, note, normalized)`（没有 `if self.auto_evolve`）；`735`: `if self.auto_evolve:` / `737`: `shadow_queue = self._restore_shadow_queue(target_id, event_id, reviewer, note)`。
- 复现（`D:\XHHinfo\tmp\audit_r896_review_probe6.py`）：`HumanReviewLoop(..., auto_evolve=False)` + 预置 shadow queue q1(pending) + 事件 mainpath.queue_id=q1 → `submit confirm` 返回 `shadow_queue={'ok':True,'queue_id':'q1','before_status':'pending','after_status':'closed'}`，queue status 变 `closed`；随后 `undo` 返回 `shadow_queue={'ok':True,'skipped':True}`，事件恢复 uncertain 但 queue status 仍 `closed`。
- 影响：关闭自动进化（纯人审场景）后，undo 不会把影子队列放回 pending，队列状态与事件真实状态相反；若上游 UI/告警按 queue 读取，会以为该风险已被处理。这是 `auto_evolve` 两个分支不对称，与自动进化无关的 queue 联动被错误地一起关掉。
- 修法：把 `_restore_shadow_queue` 移出 `if self.auto_evolve`（queue 恢复不应依赖自进化开关），或干脆把 close 和 restore 统一受同一条件控制；`resolve`/`submit`/`undo` 三条路径加一致测试。注意 undo 的 `_evo.withdraw_review_feedback` 可以仍受 auto_evolve 控制。
- 测试建议：`auto_evolve=False`、`True` 两矩阵：submit→queue closed，undo→queue 回 before；resolve→undo 同理；同时断言 event status 与 queue status 同步。

---

## 3. 旧审计仍存在（r883，未重复计新）

以下均为通读当前代码后确认仍在；细节见 `reports/fusion/qa/AUDIT_CODE_r883.md` 对应行，不再展开新证据：

- **R883-P2-6（P2/BUG，r883 仍存在）** — `src/human_review_loop.py:208-242`：`list_pending` 在 Python 再过滤，`/api/events` 的 `queue_count` 用 SQL `reviewer='' AND status NOT IN (...)`，`summary.pending_review` 另一套；同库同屏两个“待复核”数字会不一致（`note` 后的 reviewer 语义/仅 confirmed 跳过亦有差异）。
- **R883-P3-11（旧 P3→P2/BUG，r883 仍存在）** — `src/human_review_loop.py:307-312,325-327`：`_next_ledger_index()` 在锁外读 len(ledger) 预测本次 mirror 的 index，并提前写给 shadow queue 状态事件；并发 review 时预测偏一位，`rollback_to` 会多删/少删 queue 事件。`ShadowEvidenceStore._lock` 只是实例级。
- **R883-P2-12（P2/BUG，r883 仍存在）** — `src/human_review_loop.py:386-392` 调 `self_evolution.record_review_case` / `propose_strategy_version`，两处读改写 cases/next_version 无锁非原子；并发复核/反馈会丢 case 或互相同版本号覆盖。

另外：`human_review_loop.py:219-221` 对 confirmed 用 `(reviewed_at or reviewer)` 跳过、list_pending 取全表后 Python 截断（SQL 无 LIMIT）等属同一旧口径/性能取舍，未另编新 ID。

---

## 4. 做对的地方（防误报）

- `EvidenceLedger.verify_ledger` 对 index、prev_hash、record_hash、record.seq 及非列表输入都做了异常安全处理；`rollback_to` 会先验证保留前缀且 refuse tampered prefix（`:412-417`），tamper 后验证 fail 正确。
- `_json_safe` 处理循环/极深/NaN/集合稳定排序，不修改调用方对象；`process_frame` 外层最后兜底不抛异常。
- `second_opinion` 的 `evaluate_second_opinion` 返回 deepcopy，原 finding 不被改；fallback/timeout/evaluator 异常都有审计；`rejected/uncertain` 的 severity/confidence 升级检查（除 SO-01 的 status 维度）逻辑是正确的。
- `human_review_loop.submit/undo` 的 SQLite 事务使用 `BEGIN IMMEDIATE`，undo 仅最新且全列快照恢复；evidence mirror 的 before/after digest 与 review bindings verify 在正常路径下 `verify_evidence().ok=True`（90 passed 覆盖）。
- 未发现需要 P0 的问题；没有联网/调模型调用；所有动态复现都在内存对象或 `D:\XHHinfo\tmp` 的临时 sqlite 上进行。

## 5. 复现脚本 / 覆盖边界

- `D:\XHHinfo\tmp\audit_r896_review_probe.py`：SO-01、SO-02、ORCH 基本回滚、head_hash、reused 状态。
- `D:\XHHinfo\tmp\audit_r896_review_probe2.py`：ORCH-01 队列锚点错位、ORCH-04 损坏头。
- `D:\XHHinfo\tmp\audit_r896_review_probe3.py`：ORCH-01 debounce/alert 在 rollback 后保留。
- `D:\XHHinfo\tmp\audit_r896_review_probe4.py`：resolve 的 shadow queue 失败回执（代码有 catch，**不是**新 bug；仅确认）。
- `D:\XHHinfo\tmp\audit_r896_review_probe5.py`：HR-01 连续 undo 被 undo 行阻断。
- `D:\XHHinfo\tmp\audit_r896_review_probe6.py`：HR-02 `auto_evolve=False` queue 不恢复。
- 临时 sqlite 目录：`D:\XHHinfo\tmp\audit_r896_hr_*`、`audit_r896_hu_*`、`audit_r896_hq_*`（每个只有测试库和 ledger，无真实数据）。
- 未审查/未覆盖：`src/shadow_evidence_store.py` 1-159 等非点名文件、`ui`、`self_evolution.py` 具体实现、准确率/模型分数（按用户 21:57 的改向不做）。

**结论：** 三个文件共 3600 行已逐行读完（无跳行）。本线新增 P1=2、P2=8（共 10）；另有 3 条 r883 仍存在。建议先修 ORCH-01（回滚后状态/队列/审计锚点）与 SO-01（rejected→uncertain 状态升级），再处理 ORCH-02 的类型校验与 HR-02 的 auto_evolve 分支不对称。

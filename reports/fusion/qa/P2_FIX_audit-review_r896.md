# P2_FIX_audit-review_r896 — audit-review 13 条 P2 逐条处置（原 11 + handoff 追加 2）

- owner：`audit-review`
- 时间：2026-12-22T01:53:39+08:00
- 来源：`reports/fusion/qa/P2_TRIAGE_r896.md#audit-review`（11 条）
- 写范围（唯一写者）：`src/human_review_loop.py`、`src/autonomous_risk_orchestrator.py`、`src/second_opinion_review.py` + `tests/`
- 未动：`events`、`self_evolution`、`shadow_evidence_store`、`server`、`ui`（跨 owner 的写路径标 handoff）
- 未 commit、未重启、未联网、未删数据；pytest 未设置 `PYTHONIOENCODING`
- 新增测试：`tests/test_p2_review_fixes_r896.py`（8 条）；原始输出：`reports/fusion/qa/p2_tests_audit-review.txt`
- 第二轮 handoff 追加：另加 `tests/test_p2_handoff_review_r896.py`（4 条）；新增 PIPE-08 fixed、PREFS-08 fixed；R883-P3-11 已续修跨进程；§7 收口结果：SO-03 由 audit-model MR-01 接线 fixed、R883-P2-6 由 audit-server-4 fixed、R883-P2-12 由 audit-feedback fixed。
- 结构化状态：`reports/fusion/qa/p2_status_audit-review.json`

## 1. 处置总表（13/13）

| ID | 状态 | 方法 | 摘要 | 本轮改动 |
|---|---|---|---|---|
| ORCH-02 | already_fixed | prior fix-review | `evidence_reused` 已严格 bool，`"false"`/`"0"`/1/list/dict → fail_closed `invalid_evidence_reused` | 前轮已改，本轮复核证据，不重复改 |
| ORCH-03 | fixed | 先红后修 | 同 `(camera,track,frame_id)` 重放返回缓存原结果（`duplicate_ignored=True`），不写 ledger、不动 debounce | `src/autonomous_risk_orchestrator.py` |
| ORCH-04 | fixed | 先红后修 | 损坏尾条 `record_hash` 时 `head_hash` 返回 `None`，不再伪装 GENESIS | `src/autonomous_risk_orchestrator.py` |
| ORCH-05 | fixed | 先红后修 | track key 对 `%`/`:` 转义，`a::b+c` 与 `a+b::c` 不再碰撞；普通 ID 仍显示 `cam-a::ta` | `src/autonomous_risk_orchestrator.py` |
| SO-02 | fixed | 先红后修 | 独立性只接受 `{"independent": True, "reasons": [非空]}`；裸 bool / 缺 reasons 一律非独立 | `src/second_opinion_review.py` |
| SO-03 | fixed（audit-model MR-01 已接线） | 跨 owner handoff 完成 | `strategy.agents.roles[review.secondary]` 显式默认 off；pipeline analyze 调 `SecondaryReviewRuntime.review` → `should_trigger` + `evaluate_second_opinion`，仅写 `report.config["model_roles"]`，不改 findings；异常由 pipeline try/except fail-open | 本轮仅供系测试（无重复接线） |
| HR-01 | fixed | 先红后修 | undo 选取“最新未撤销且非 undo 的 event_reviews 行”，连续 undo 不再被 undo 行阻断 | `src/human_review_loop.py` |
| HR-02 | fixed | 先红后修 | undo 恢复 shadow queue 不再受 `auto_evolve` 门控（submit 的关闭本来就不受门控） | `src/human_review_loop.py` |
| R883-P2-6 | fixed（audit-server-4 handoff 完成） | 跨 owner | server `summary.pending_review` 现走 `_pending_review_count(findings, review_loop=review_loop)` → `review_loop._reasons`；queue_count/review-queue 同源；record_only 过滤继承 | 本轮不改 server |
| R883-P3-11 | fixed（跨进程已续修） | 先红后修 | path RLock + store RLock + `_exclusive_store_lock(root)` 跨进程文件锁，覆盖 `_next_ledger_index` → mark → mirror append | `src/human_review_loop.py` |
| R883-P2-12 | fixed（audit-feedback handoff 完成） | 跨 owner | audit-feedback 的 p2-handoff-feedback12 已给 self_evolution 加线程 RLock+跨进程文件锁与 `_atomic_write_text`（mkstemp+fsync+os.replace）；本轮复跑其 3 条多进程测试 3 passed | `src/human_review_loop.py`（部分）+ `src/self_evolution.py`（audit-feedback） |
| PIPE-08 | fixed | 先红后修 | `_reasons` 遇 `record_only` 早退空；`list_pending` 显式跳过 `record_only=True` | `src/human_review_loop.py` |
| PREFS-08 | fixed | 先红后修 | `submit` 对尚为 `resolved` 的事件拒绝 confirm/reject/change-types（提示先 undo/重开）；note/undo 保留 | `src/human_review_loop.py` |

**统计：total 13；fixed 12；already_fixed 1；wontfix 0；handoff 0。** 原 11 条 + 第二轮 handoff 2 个新 ID 全部落账，无静默丢失；全部 handoff 已由对应 owner 完成（SO-03→audit-model MR-01；R883-P2-6→audit-server-4；R883-P2-12→audit-feedback），计入 fixed。`p2_status_audit-review.json` 逐条列出。

## 2. 已修详情与证据

### ORCH-02（already_fixed，前轮 fix-review-r896）

- 代码仍在：`src/autonomous_risk_orchestrator.py:1186-1194` `_process_frame` 中 `evidence_reused` 仅接受 bool；非 bool → `_fail_closed(..., "invalid_evidence_reused", ...)`，不再 `bool(record.get(...))`。
- 证据测试：`tests/test_review_fix_r896.py::test_orch02_evidence_reused_must_be_strict_bool`（5 个非法类型），并保留 bool True/False 的既有 r895 cacheguard 行为。
- 本轮未重复修改；`tests/test_review_fix_r896.py` 11 条随最终 10 文件 134 passed 一并通过。

### ORCH-03（fixed）— 同帧重放不再凑 debounce

- 新增 `_frame_cache_key`（`canonical_json(_json_safe(frame_id))`，None 不去重）、`ShadowRiskOrchestrator._recent_frames`（per track、dict 保序、上限 64）、`_remember_frame_result`。
- `_process_frame`：在取到 track 后、时间线回归检查之前查 `(camera,track,frame_id)` 缓存；命中即 `copy.deepcopy` 原结果，置 `duplicate_ignored=True`、`duplicate_of_ledger_index=原 ledger_index`、`alert_triggered_this_frame=False` 并直接返回——**不 append ledger、不调用 `_transition_debounce`、不改 heat**。
- 正常帧 emit 后记入缓存；`rollback_to` 成功时清空 `_recent_frames`，避免回滚后旧帧缓存带来陈旧结果。
- 测试（先红）：
  - `test_orch03_same_frame_replay_is_ignored`（原实现第 2 次同帧 count=2/alert=True → 修后 duplicate_ignored、count 保持 1、ledger 仅 1 条，下一新帧可正常凑满 2）
  - `test_orch03_replay_after_other_frame_is_still_ignored`（中间隔一帧仍识别同 frame_id）
- 关键行：`src/autonomous_risk_orchestrator.py:458-467,637-640,738-747,1198-1215,1255-1257,1303`。

### ORCH-04（fixed）— 损坏 headline 不再伪装 GENESIS

- `EvidenceLedger.head_hash` 返回类型改为 `str | None`；尾条 `record_hash` 不是 str 时返回 `None`（空账本仍返回 64 位 GENESIS）。与 `verify()["head_hash"]` 一致。
- 测试：`test_orch04_corrupt_head_does_not_look_like_genesis` 先红（原返回 `"0"*64`）→ 后绿（`ledger.head_hash is None` 且 `verify()["head_hash"] is None`）。
- 行：`src/autonomous_risk_orchestrator.py:335-340`。

### ORCH-05（fixed）— camera/track key 可碰撞

- 新增 `_track_key(camera_id, track_id)`：两部分分别把 `%`→`%25`、`:`→`%3A` 后以 `::` 连接（可逆、注入式）；`_emit_frame`/`_fail_closed`/`_process_frame` 三处统一使用。普通 ID（`cam-a`,`ta`）的 key 仍为 `cam-a::ta`，不破坏既有公开快照/测试。
- 测试：`test_orch05_camera_track_key_collision_is_escaped`：`cam="a::b",track="c"` 与 `cam="a",track="b::c"` → 两个 track_key、两个 track_states、各自 count=1、alert=False。
- 行：`src/autonomous_risk_orchestrator.py:447-455,957,1150,1198`。

### SO-02（fixed）— 独立性口径统一

- `_normalize_independence` 改为只接受 Mapping 且 `independent is True` 且 reasons 经归一后非空；裸 bool（`True`/`False`）→ `independent=False`、reason `independence_must_be_declared_as_mapping`；mapping 缺 reasons → `independent=False` + `independence_reasons_missing`。同步注释/docstring 删除“也接受裸 bool”。
- 测试：`test_so02_bare_true_and_missing_reasons_are_not_independent`：`True` 与 `{"independent":True}` 都 `ev["independent"] is False`、`source=="second_opinion:non_independent"`、`upgrade_blocked==1`；合法 `{"independent": True, "reasons":[...]}` 仍 `confirm_maintained`。
- 行：`src/second_opinion_review.py:136-166,284-310,532-534`。

### HR-01（fixed）— 连续 undo 不再被 undo 行挡住

- `undo` 的 latest 选取改为：按 `reviewed_at DESC,rowid DESC` 遍历 `event_reviews WHERE event_id=? AND action<>'undo'`；跳过 `human_review_actions.undone_at` 已置的行，取第一条仍未撤销的。遇到没有 action 快照的 legacy event_reviews 行则把它当 barrier（同旧行为，不跳过造成越界撤销）。
- 不 undo“已 supersede”的复核：只有 latest 未撤销复核可撤；例如 confirm→note 后撤 confirm 仍报“只能撤销最新一条复核记录”（既有测试保持）。
- 测试：`test_hr01_undo_allow_previous_effective_review_after_undo`：confirm→change-types→undo(change-types) 成功 → undo(confirm) 成功，event 回到 uncertain，verify_evidence ok。
- 行：`src/human_review_loop.py:726-755`。

### HR-02（fixed）— undo 恢复 shadow queue 与 auto_evolve 解耦

- 删除 `undo` 中恢复 shadow queue 的 `if self.auto_evolve:` 门控（`_restore_shadow_queue` 本身在 qid/skipped 条件下自会 skip）；自进化的 `withdraw_review_feedback` 仍保留 auto_evolve 门控。
- 结果：`auto_evolve=False` 时 submit/resolve 仍关闭 queue（原行为），但 undo 现在会把它恢复回 review mirror 记录的前态。
- 测试：`test_hr02_autoevolve_off_undo_restores_shadow_queue`：auto_evolve=False，submit 后 queue closed → undo 后队列回 pending，事件回 uncertain，`shadow_queue.skipped` 不再 True。
- 行：`src/human_review_loop.py:786-806`。

### R883-P3-11（fixed；跨进程已续修，见 §6）

- 新增模块级 `_review_ledger_lock(path)`（RLock 按 path 共享）+ `HumanReviewLoop._evidence_critical()`（path RLock 外层 + `evidence_store._lock` 内层，均 RLock 可重入）。
- 用该 critical 包住：submit 的（`_apply_review_feedback`→）`_mark_shadow_queue_closed` → record 构造 → `_append_mirror`；resolve 的 mark→append；undo 的 `_restore_shadow_queue`→append。这样预测的 `_next_ledger_index()` 与真正 `append_mirror_record` 之间不再有同进程/同 store 的插入。
- 测试：`test_p3_11_concurrent_review_queue_anchors_match_mirror_indexes`（两线程不同事件 submit；monkeypatch `_next_ledger_index` 让首线程读完 index 后等 2 秒才返回）。修前两线程拿同一个 index → queue q2 `_ledger_head_index=0` 而 mirror index=1（断言 L218 failed）；修后两 queue anchor 均等于各自 mirror index，`verify_evidence()` ok。
- 行：`src/human_review_loop.py:66-84,331-348,613-645,687-711,789-824`。
- 残余：真正跨进程、以及绕过 HumanReviewLoop 直接调用 `ShadowEvidenceStore.append_mirror_record` 的写者仍不取本路径锁；需 store owner 加文件锁/单写者模型。本轮写范围禁止修改 shadow_evidence_store。标 handoff residual。

## 3. 第一轮 handoff 记录（3 条；第二轮均已被对应 owner 完成，见 §7）

### SO-03 — 第二意见引擎未接生产入口（第二轮已由 audit-model MR-01 接线 fixed）

- 现状未变：`app/`、`src/`、`tests/` 中仅 `tests/test_second_opinion_review.py` 引用这个 1495 行 verdict 引擎；`app/server.py` 无 import，configs 无 `second_opinion` 键；`reports/fusion/second_opinion_review.md:30,37` 自认未接 pipeline。
- 第一轮判断：本线可改三个文件无法让 `pipeline.analyze()`/model_roles 真正调用它；需要显式默认 off 的 shadow 执行器接线与 config 开关。**第二轮已确认由 audit-model 的 MR-01 完成接线，见 §7**（`pipeline.py:239-301`、`dispatcher_llm_r884.py:983-1215`、`tests/test_fix_mr01_r896.py`、`tests/test_p2_so03_wiring_r896.py`）。
- 现状：`p2_status_audit-review.json` 将本项标 `fixed`（fixed_by audit-model）。

### R883-P2-6 — “待复核”三套口径（第二轮已由 audit-server-4 完成 fixed）

- 第一轮时的三套口径（原报告）：`list_pending` 在 Python 再过滤；`/api/events` queue_count 用 SQL；`summary.pending_review` 由 `app/server._pending_review_count(findings)` 从 report payload 算。
- 第二轮观察：server owner 已将 `/api/events` queue_count 改为 `review_loop.list_pending(limit=1000)` 的交集（`app/server.py:4114-4125`），前两套已同源并继承 PIPE-08 的 record_only 过滤。
- **第二轮末已收口（见 §7）**：audit-server-4 已把 `summary.pending_review` 的 `_pending_review_count` 改为接受 review_loop 并调用 `review_loop._reasons`（`app/server.py:1032-1075`，调用点 4217）；本轮复跑 `tests/test_p2_pagination_server_r896.py` **24 passed in 3.97s**；状态 JSON 标 `fixed`（fixed_by audit-server-4）。

### R883-P2-12 — 自动 case/草案写路径非原子（handoff，部分缓解）

- 根因在 `src/self_evolution.py`：`record_review_case` 的 cases 读改写、`next_version`→写草案、`_save_cases` 的 write_text 都没有锁。本轮写范围禁止改 self_evolution。
- 本轮在 `human_review_loop.py` 的 submit 中把 `_apply_review_feedback` 连同 mark/append 放进 `_evidence_critical`（第二轮已含 `_exclusive_store_lock` 跨进程锁），因此通过 submit 的复核自动桥接被串行化——但 `/api/feedback`（mirror_feedback 之前的手工反馈写路径）、`ensure_review_feedback` 及 self_evolution 内部其它写者仍可并发；不能声称 fully fixed。
- **handoff_to：audit-feedback（self_evolution owner）+ audit-server-4（/api/feedback 路径）**；需在 self_evolution 内部加模块级锁 + tmp/os.replace 原子写并做并发回归。状态为 handoff。

**第二轮更新（handoff 已由 audit-feedback 完成，2026-12-22）**：audit-feedback 的 `p2-handoff-feedback12` 已改 `src/self_evolution.py`：`@_locked` 改为线程 RLock + 跨进程文件锁（temp 下按 project_root hash 命名，Windows msvcrt / POSIX flock，重入），`_atomic_write_text` 改 mkstemp+flush/fsync+os.replace，覆盖 `record_feedback`、`record_review_case` / `ensure_review_feedback`、`propose_strategy_version` 的 next_version→草案写及所有 `@_locked` 写入口。本线复跑 `tests/test_p2_handoff_feedback12_r896.py` → **3 passed in 4.59s**；状态 JSON 中 R883-P2-12 更新为 `fixed`（fixed_by=audit-feedback），summary → fixed 10 / handoff 2。

## 4. 测试与原始输出

先红（修复前）：

```
python -m pytest -q tests/test_p2_review_fixes_r896.py
8 failed in 0.87s
```

8 条新测试覆盖：ORCH-03 ×2、ORCH-04、ORCH-05、SO-02、HR-01、HR-02、R883-P3-11。修后：

```
tests/test_p2_review_fixes_r896.py: 8 passed in 0.60s
```

最终相关回归（10 个测试文件：本新文件 + review_fix_r896 + autonomous_risk_orchestrator + orchestrator_cacheguard_r895 + second_opinion_review + second_opinion_facts_bridge + reviewloop_fix_r841 + review_loop_r788 + mainpath_orchestrator_r788 + shadow_evidence_store）：

**134 passed in 5.92s**，原始输出 `reports/fusion/qa/p2_tests_audit-review.txt`。
`py_compile` 与 `git diff --check` 均 exit 0。

未跑全仓 pytest（并行 owner 正在写其它文件）；本轮所有测试针对 review 线相关文件，未触碰其它 owner 的代码。

## 5. 变更文件

- `src/autonomous_risk_orchestrator.py`：ORCH-03（_recent_frames/_frame_cache_key/_remember_frame_result/duplicate return/rollback clear）、ORCH-04（head_hash）、ORCH-05（_track_key）；ORCH-02 保留前轮严格 bool。
- `src/second_opinion_review.py`：SO-02（独立性必须 mapping+reasons）。
- `src/human_review_loop.py`：HR-01（undo latest 选取）、HR-02（shadow queue restore 不受 auto_evolve）、R883-P3-11（path/store 临界区）；同时对 submit 的反馈桥接有部分 P2-12 缓解。
- `tests/test_p2_review_fixes_r896.py`：新增 8 条 P2 回归。
- 报告/输出：`P2_FIX_audit-review_r896.md`、`p2_status_audit-review.json`、`p2_tests_audit-review.txt`。
- 未改：`events.py`、`self_evolution.py`、`shadow_evidence_store.py`、`app/server.py`、`ui/index.html`。未 commit。

## 6. 第二轮 handoff（PIPE-08 / PREFS-08 / R883-P2-6 + P3-11 跨进程续修）

### PIPE-08 — fixed：record_only 不再回流待复核

- 代码（`src/human_review_loop.py:195-201,240-245`）：
  - `_reasons` 开头 `if _flag(finding.get("record_only")): return [], 0.0, ""`，不再让 record_only 的 `uncertain/low_confidence` 造出待复核理由；
  - `list_pending` 候选循环里 `finding = _finding(event)` 后若 `_flag(finding.get("record_only")): continue`，显式跳过。
- 说明：`record_only` 是关闭人审时 `mainpath_wiring.apply_human_review_gate` 写入 finding 的帧级标记（finding dict 内）；重新开人审（prefs）后历史 record_only 不会复活。`server /api/events` 的 queue_count 已被其它 owner 改为 `review_loop.list_pending(limit=1000)` 交集（当前 `app/server.py:4114-4125`），因此自动继承该过滤；`/api/events/review-queue` 同源。
- 先红：`test_pipe08_record_only_is_not_pending` 在修前 `_reasons` 返回 `['abstain','low_confidence']`、队列含 record_only → 修后 `_reasons == ([],0.0,"")`，`list_pending` 仅剩 normal，普通 uncertain 仍正常入队。
- 测试：`tests/test_p2_handoff_review_r896.py::test_pipe08_record_only_is_not_pending`。

### PREFS-08 — fixed：resolved 事件 submit 拒绝改判（undo 仍可用）

- 代码（`src/human_review_loop.py:583-592`）：`submit` 的 `BEGIN IMMEDIATE` 事务读取 `before = dict(row)` 之后：
  `if normalized != "note" and str(before.get("status") or "").strip().lower() == "resolved": raise ValueError("事件已处置（resolved），不能再 confirm/reject/change-types；请先撤销上次复核（undo）或重开后再操作")`
  - 因为 UI 的真实路径直接调用 `review_loop.submit`（自己 UPDATE events，绕过 `EventStore.review_event` 的 guard），所以这层必须在本文件做；与 events.py 的 PREFS-08 终态守卫同义。
  - `note` 仍允许；`undo` 不在 submit 路径，仍可将 resolved 恢复回 previous（测试验证）；undo 后可重新 submit。
- 先红：修前 resolved 事件提交 confirm 不抛 ValueError 且覆盖状态；修后 confirm/reject/change-types 三动作均抛 ValueError（匹配 resolved|已处置|撤销）、事件 status 仍 resolved、ledger 条数不变；再 `undo(resolved_review_id)` 回 confirmed，可再次 reject。
- 测试：`tests/test_p2_handoff_review_r896.py::test_prefs08_resolved_rejects_verdict_actions_but_undo_still_works`。

### R883-P2-6 — 本侧统一 + server 剩余 handoff

- 本侧现状：`HumanReviewLoop.list_pending` 是待复核 canonical（`_reasons` reasons+threshold，已含 PIPE-08 的 record_only 过滤）。本轮未改变其语义，也不去迎合旧 SQL 口径（避免破坏“有理由才进队列”的既有测试与契约）。
- 已观察到的其它 owner 进展：`app/server.py:4114-4125` 当前 `/api/events` 用 `_pending_ids = {e.event_id for e in review_loop.list_pending(limit=1000)}` 并做交集，因此 `queue_count` 与 `/api/events/review-queue` 已同源，且自动跳过 record_only。
- **剩余不一致（需 server owner）**：`summary.pending_review` 仍是 `app/server._pending_review_count(payload.get("findings"))`（`app/server.py:1004-1033`，调用点 `~4051`），只按 finding.status 排除 rejected/resolved、同 identity 去重；它不套 `_reasons` 的 low_confidence/abstain/needs_human_review/human_review_reason/record_only 条件，也不看 event.reviewer/reviewed_at。结果同一份报告 result card 的 `summary.pending_review` 仍可能高于 list_pending 队列条数（例如低 confidence/abstain/record_only 的 uncertain）。
- **handoff 已由 audit-server-4 完成**：`summary.pending_review` 现在调用 `_pending_review_count(findings, review_loop=review_loop)` 并以 `review_loop._reasons` 判空 + 同 identity 去重（见 §7）。本线未改 `app/server.py` / `src/events.py`（写范围禁止）。

### R883-P3-11 — 跨进程续修（W3-SH-13 handoff）

- `audit-w3-shadow` 已在 `src/shadow_evidence_store.py` 增加 `_exclusive_store_lock(root)`（root 级 RLock + `.shadow_evidence_store.lock` OS 文件锁；5 个写入口已接入）。
- 本轮在 `HumanReviewLoop._evidence_critical` 中：
  `from shadow_evidence_store import _exclusive_store_lock`；`store_os_lock = _exclusive_store_lock(self.evidence_store.root)`；嵌套 `with path_lock: with store_os_lock: with store_lock: yield`。
  覆盖 submit/resolve/undo 的 `_next_ledger_index() → mark → _append_mirror` 全段；与 store 内增量写锁同序（外部先 path → root OS → store RLock，RLock 可重入）。
- 测试：新增
  - `test_p3_11_evidence_critical_uses_shared_store_lock`：monkeypatch 断言 submit 临界区调用 `_exclusive_store_lock(root)`（修前 hrl 无此属性 → 先红）；
  - `test_p3_11_two_loop_instances_keep_queue_anchors_correct`：两个 `HumanReviewLoop` + 两个 `ShadowEvidenceStore` 实例共 ledger 并发 submit，两个 queue 锚点均等于 mirror index。
- 状态：JSON 保持 `status=fixed`，并加 `substatus=cross_process_fixed`；原 residual handoff 已清。

### 第二轮测试结果

- 先红：`tests/test_p2_handoff_review_r896.py` → **3 failed, 1 passed in 1.10s**（PIPE-08、PREFS-08、lock spy；两 loop 多实例在旧 path RLock 下已通过）。
- 修后该文件：**4 passed in 1.51s**。
- 最终相关 11 文件（上轮 10 文件 + 本 handoff 文件）：**138 passed in 3.64s**；原始输出已覆写 `reports/fusion/qa/p2_tests_audit-review.txt`。
- `py_compile`、`git diff --check` exit 0；未设 PYTHONIOENCODING；未 commit/未重启；仍只改 `src/human_review_loop.py` + tests（本轮），未改 server/events/store。

## 7. SO-03 / R883-P2-6 handoff 收口（第二轮末）

### SO-03 — 已由 audit-model 的 MR-01 实际接线（不再需要重复接线）

- 本轮先核实了当前代码：`src/dispatcher_llm_r884.py:983-1010` 的 `build_model_role_runtime(strategy)` 读取 `strategy.agents.roles`；只有 `review.secondary` 的 `enabled is True` 才建 `SecondaryReviewRuntime`。`configs/strategy_current.json` 的 `agents` 没有 `roles`，故默认 `pipeline.model_role_runtime is None`，一字节影响都没有。
- `src/pipeline.py:239-301`：若 runtime 存在，analyze 调 `role_runtime.review(sample_id, merged, image_paths)`；整个调用包在 `try/except Exception`，异常只写 `report.config["model_roles"]["error"]`，不阻断主链（fail-open）。结果只写 `report.config["model_roles"]`（wired=true, mode=shadow_only, applied=False），**不改 merged findings，不写 finding.arbitration["second_opinion"]**，不把任何结论提升 confirmed。
- `src/dispatcher_llm_r884.py:1161-1276`：`SecondaryReviewRuntime.review` 对 `should_trigger(finding, {"enabled": True})` 命中的 finding 发一次模型请求（fake/真 backend 经 CallBudget），把 answers 交给 `evaluate_second_opinion(...)`；`evaluation.applied_to_report is False`。
- 所以本线 **没有重复新增一套 second_opinion 开关/调用**（重复会两次计费/双调用），只补了独立 end-to-end 回归：
  - `tests/test_p2_so03_wiring_r896.py::test_so03_default_off_is_zero_impact`：默认 strategy（无 roles）→ runtime None；monkeypatch should_trigger/evaluate 的调用记录 == []；`report.config` 无 `model_roles`；finding 无 second_opinion arbitration。
  - `::test_so03_enabled_switch_evaluates_only_shadow`：填 `agents.roles[review.secondary]` + fake backend + 环境变量 → runtime 是 `SecondaryReviewRuntime`；真调 backend 1 次；`evaluation.counts.triggered==1`、`applied_to_report is False`；finding status/confidence 不变、arbitration 无 second_opinion。
  - `::test_so03_runtime_exception_does_not_break_main_pipeline`：monkeypatch `runtime.review` 抛 RuntimeError → `report.config.model_roles.error` 含 RuntimeError，主 finding 与 report JSON 仍产出。
- 证据：`tests/test_fix_mr01_r896.py` **11 passed in 2.06s**；`tests/test_p2_so03_wiring_r896.py` **3 passed in 0.39s**。状态 JSON：SO-03 → `fixed`，`fixed_by=["audit-model"]`，method=`handoff_completed_by_audit-model_MR-01`。
- 残余：GUI/API 没有专门的 second_opinion 配置入口（目前开启方式是策略文件 `agents.roles`），如需按钮/字段由 audit-server/audit-ui owner 后续；不影响 P2 的“有显式开关+有生产调用方”判定。

### R883-P2-6 — 已由 audit-server-4 完成统一

- 当前 `app/server.py:1032-1075`：`_pending_review_count(findings, review_loop)` 在调用时传入 `review_loop`，并对每个 finding 调 `review_loop._reasons({... "finding": finding, "status": ..., "confidence": ..., "needs_human_review": ...})`，空 reasons 不计；调用点 `app/server.py:4217`。`/api/events` queue_count 用 `review_loop.list_pending(limit=1000)` 交集（`app/server.py:4114-4125` 上一轮观察；本轮 pagination 之后仍同义）。三套口径现在都回到 `review_loop._reasons`（含 record_only/abstain/low_confidence 等）与 list_pending。
- 证据：本轮复跑 `tests/test_p2_pagination_server_r896.py` **24 passed in 3.97s**；状态 JSON：R883-P2-6 → `fixed`，`fixed_by=["audit-server-4"]`，method=`handoff_completed_by_audit-server-4`。本线未改 server/events。
- 残余：UI 分页接线（UI3-16/UI4-07）由 UI owner；不影响后端口径。

### 最终测试（本轮收口）

- 14 个相关文件（SO-03 新 e2e + test_fix_mr01 + pagination server + 上轮 11 文件）：**176 passed in 8.36s**；原始输出 `reports/fusion/qa/p2_tests_audit-review.txt`。
- 最终 13 条状态：**fixed 12 / already_fixed 1 / handoff 0 / wontfix 0**；handoff 全部由对应 owner 完成（SO-03 audit-model、R883-P2-6 audit-server-4、R883-P2-12 audit-feedback）。

# FIX_REVIEW_R896 — ORCH-01 / SO-01 / ORCH-02 修复报告

- 修复者：`audit-review`
- 时间：2026-12-21T22:40:28+08:00
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 范围：`src/autonomous_risk_orchestrator.py`、`src/second_opinion_review.py`、`tests/test_review_fix_r896.py`、`tests/test_autonomous_risk_orchestrator.py`
- 未修改：`src/human_review_loop.py`、`job_runtime`、`streaming`、`feedback`、`self_evolution`、`app`、`ui`；未 commit、未重启、未删数据、未打印 key。
- 原始测试输出：`reports/fusion/qa/fix_review_r896_pytest.txt`

## 1. 修改摘要

| 审计 ID | 严重度 | 修复 | 关键文件 |
|---|---|---|---|
| **ORCH-01** | P1 | `rollback_to` 现在同时恢复 ledger、heat、debounce、human_review_queue；新增按 ledger index 的 runtime checkpoint | `src/autonomous_risk_orchestrator.py` |
| **SO-01** | P1 | 增加状态强弱序与 `_status_upgrade_reason`；`rejected -> uncertain` 被标 `status_upgrade` 并 `upgrade_blocked`；verdict 与 facts-only 两条路径都生效 | `src/second_opinion_review.py` |
| **ORCH-02** | P2 | `evidence_reused` 只接受 bool；`"false"`/`"0"`/1/list/dict 走 fail-closed `invalid_evidence_reused`，不再被 `bool()` 当真 | `src/autonomous_risk_orchestrator.py` |

## 2. ORCH-01：rollback 现在完整回卷 runtime state

### 改法

- `ShadowRiskOrchestrator.__init__` 新增 `self._runtime_checkpoints: dict[int, dict]`。
- `_emit_frame` 在 ledger append + 人审队列 append 完成之后，按 `entry["index"]` 写入 checkpoint：
  - 所有轨道的 `last_frame_ts`、`consecutive_risk_frames`、`debounce_state`、`alert_candidate_after_debounce`；
  - heat state 的全部可变字段（`last_heat_seen_ts`、`last_ts`、`last_state` deep copy、`seen_any`）；
  - `human_review_queue` deep copy。
  - 不复制共享 policy，避免每个 checkpoint 复制整套 policy。
- `_restore_runtime_state` 从 checkpoint 重建 `HeatActivityState`（使用同一内部 policy 与 window override），恢复 tracks 与队列。
- `rollback_to(record_index)`：
  1. 先按原约定校验类型/范围（bool/str 仍 TypeError，越界仍 ValueError）；
  2. 要求存在对应 checkpoint（孤立 ledger 无法恢复时拒绝，不会先截断 ledger）；
  3. 调 `EvidenceLedger.rollback_to`（仍会验证前缀并拒绝篡改）；
  4. 恢复 runtime checkpoint，删除 > record_index 的旧 checkpoint；
  5. 返回 `runtime_state_rewound: True` 与新 note。
- 同步更新了 `_emit_frame` 文档和 `EvidenceLedger.rollback_to` 中“orchestrator state is NOT rewound”的过期说明。

### 修复效果（新回归 + 旧测试）

- 修复前：`risk` 连续两帧（count=2、alert=True）→ `rollback_to(0)` 后 `track_states` 仍 `count=2, alert=True`，下一帧立即 `alert=True`（ledger 已没有支撑证据）；旧队列条目保留被删除记录的 `ledger_index/record_hash`，append 复用 index 后指向新帧，`verify_ledger()` 却仍 ok。
- 修复后（`tests/test_review_fix_r896.py::test_orch01_rollback_restores_debounce_heat_and_queue`）：
  - `rollback_to(0)` 返回 `runtime_state_rewound is True`；
  - `track_states["cam-a::t1"]` 的 `consecutive_risk_frames=0`、`alert=False`、`debounce_state="human_review"`、`heat_state=None`；
  - 队列保留 index 0 的条目（该条仍在 ledger 中）；
  - 新 risk 帧从 `count=1, accumulating, alert=False` 重新开始，ledger_index=1、prev_hash=index0 hash，`verify_ledger()` ok。
- `test_orch01_rollback_drops_queue_from_removed_records`：rollback 到 index 1 后，原来 index 2 的 `hrq-0001` 从队列消失；新帧复用 index 2 时不再有旧队列条目的错位锚点。
- 旧测试 `tests/test_autonomous_risk_orchestrator.py:701` 的 `runtime_state_rewound is False` 断言随行为变为 `True`（唯一旧断言改动）。

## 3. SO-01：rejected 不再被第二意见改回 uncertain

### 改法

- 新增 `_STATUS_RANK = {REJECTED: 0, UNCERTAIN: 1, WARNING: 2, CONFIRMED: 3}`（rejected 最弱）。
- 新增 `_status_upgrade_reason(original_status, target_status)`：
  - 两者都在四级序内且 target rank > original rank → 返回 `status_upgrade:{original}->{target}`；
  - 对四级外的原状态保留原有对 `confirmed`/`warning` 的保守拦截规则，避免回归。
- `_evaluate_verdict` 在选定 `target` 后调用该 helper，若升级则 `_finish_blocked`（review_verdict=upgrade_blocked、needs_human_review=True、原 status/severity/confidence 不变、counts.upgrade_blocked=1）。
- `_evaluate_facts_only` 也改用同一 helper，堵上 facts-only 的 `rejected -> uncertain` 同款漏洞；原来只拦 `confirmed/warning` 目标。
- 保留正常弱化：confirmed -> uncertain、uncertain -> rejected 等仍 applied（有专门新回归守护）。

### 修复效果

- 修复前（新回归）：`status=rejected, severity=uncertain, confidence=0.15` + `verdict=downgrade/uncertain` → 变成 `uncertain`，`applied=1`、`upgrade_blocked=0`。
- 修复后：`status=rejected, severity=uncertain, confidence=0.15` 不变，`review_verdict="upgrade_blocked"`，`needs_human_review=True`，`counts.upgrade_blocked=1`；`blocked_reasons` 含 `status_upgrade:rejected->uncertain`。
- facts-only 返回 `{"status":"uncertain", ...}` 也被拦（`test_so01_rejected_cannot_be_upgraded_by_facts_only_candidate`）。

## 4. ORCH-02：evidence_reused 严格 bool

### 改法

- `_process_frame` 先取 `record.get("evidence_reused", False)`；`None` 归一为 False；
- 非 bool（`"false"`、`"0"`、1、list、dict 等）直接 `_fail_closed(record, "invalid_evidence_reused", timestamp_s=ts)`，不再 `bool(...)`；
- 合法 bool 原样传给 `_emit_frame`/`_transition_debounce`；
- 不改变 r895 cacheguard 的“缓存复用不 +1”语义（bool True 仍 neutral）。

### 修复效果

- 修复前：`evidence_reused="false"` 连续两帧 → 均 `evidence_reused=True`、count=0、alert=False（静默漏告警）；bool False 两帧 → count 1→2、alert=True。
- 修复后：非法类型两帧均 `fail_closed=True`、`error="invalid_evidence_reused"`、debounce 回显 `evidence_reused=False`、alert False；bool False/True 的旧行为由既有 r895 测试覆盖且通过。

## 5. 测试记录

### 先写失败回归（修复前）

```
python -m pytest -q tests/test_review_fix_r896.py
...
FAILED tests/test_review_fix_r896.py::test_orch01_rollback_restores_debounce_heat_and_queue
FAILED tests/test_review_fix_r896.py::test_orch01_rollback_drops_queue_from_removed_records
FAILED tests/test_review_fix_r896.py::test_orch02_evidence_reused_must_be_strict_bool[false|0|1|[]|{}] (5)
FAILED tests/test_review_fix_r896.py::test_so01_rejected_cannot_be_upgraded_to_uncertain_by_verdict[downgrade|uncertain] (2)
FAILED tests/test_review_fix_r896.py::test_so01_rejected_cannot_be_upgraded_by_facts_only_candidate
10 failed, 1 passed in 0.27s
```

（`test_so01_weaker_transitions_still_apply` 为回归守护，修复前也通过。）

### 修复后最终相关回归

命令（9 个测试文件）：

```
python -m pytest -q tests/test_review_fix_r896.py tests/test_autonomous_risk_orchestrator.py \
  tests/test_orchestrator_cacheguard_r895.py tests/test_second_opinion_review.py \
  tests/test_second_opinion_facts_bridge.py tests/test_reviewloop_fix_r841.py \
  tests/test_review_loop_r788.py tests/test_mainpath_orchestrator_r788.py tests/test_shadow_evidence_store.py
```

结果：**126 passed in 2.42s**；原始输出已保存 `reports/fusion/qa/fix_review_r896_pytest.txt`。

- 新增 `tests/test_review_fix_r896.py`：11 个 case（ORCH-01 ×2、ORCH-02 ×5、SO-01 ×3、弱化守护 ×1）。
- 既有测试：仅 `tests/test_autonomous_risk_orchestrator.py` 1 行断言从 `runtime_state_rewound is False` 改为 `is True`（与修复后语义一致）。
- 未跑全仓 pytest；本次验证范围为上述直接相关测试。

## 6. 未在本轮处理

本轮仅修分配的三条。审计报告中的 ORCH-03（同帧重放计数）、ORCH-04（损坏头 head_hash）、ORCH-05（track key 碰撞）、SO-02（独立性口径）、SO-03（未接线）、HR-01（连续 undo 被阻断）、HR-02（auto_evolve=False queue 不恢复）及 r883 仍存在项均**未改**，保持原报告记录。

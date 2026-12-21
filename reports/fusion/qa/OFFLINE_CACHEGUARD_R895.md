# OFFLINE_CACHEGUARD_R895 — 复用证据不再记成独立帧（主线落地）

- 时间：2026-12-21 22:00 CST 左右；执行：offline-cacheguard-r895。
- 结论：**r871 原型已落入 `src/mainpath_orchestrator_r788.py`，`src/autonomous_risk_orchestrator.py` 同款漏洞一并修复，新增 6 条回归测试。真实 r834 90 帧重放：alert_triggered 7→0、去重 alerts 6→0；非复用 63 帧 route/streak 全同。相关 pytest 62 passed in 1.56s（原始输出见本目录 `cacheguard_r895_pytest.txt`）。**
- 本轮只改：`src/mainpath_orchestrator_r788.py`、`src/autonomous_risk_orchestrator.py`、新增 `tests/test_orchestrator_cacheguard_r895.py`、`reports/fusion/qa/` 本报告与 pytest 原文、`reports/fusion/resident_optimizer/throughput/` 的 3 个新 r895 文件。未改 `app/server.py`、`src/mainpath_wiring_r884.py`、`ui/`、任何既有 diff/历史报告；未 commit、未删数据、未打印 key。

## 1. 根因

`neardup_coalesce` / 缓存帧复用的是上一帧（或更早）的同一份 VLM 结论，并不是一帧新的独立证据。r834/r835 的门控把这批帧照常送进离线 `MainpathOrchestrator`；`_emit` 只看 `route == AUTO` 就把 `state["streak"] += 1`，于是同一份 VLM 判定被算成“连续第 2 帧 AUTO”，提前跨过 `debounce_frames=2` 阈值并生成告警候选。

- r834 90 帧：`alert_triggered_this_frame` **7 次**，index `[29, 32, 35, 38, 47, 65, 68]`，**7/7 都在 `neardup_coalesce` 帧**；去重后候选 **6** 个（`summary.orchestrator.alert_candidates`）。
- r835：14 次 trigger 中 13 次在 coalesce、1 次在 audit（前帧同结果）——同机制（见 `METRICS_WEAK_r894.md` T4；本轮未重放 r835）。
- `src/autonomous_risk_orchestrator.py` 的 `ShadowRiskOrchestrator._transition_debounce` 在 `frame_decision == FRAME_RISK` 时**同样无条件 `consecutive_risk_frames += 1`**，没有复用帧语义 → **同款漏洞，已同样修复**。

## 2. 改法

### 2.1 `src/mainpath_orchestrator_r788.py`

与 r871 原型一致的契约：上游对“结论继承自别帧”的帧设 `frame["evidence_reused"] = True`，缺省为 `False`。

- `_emit`：`evidence_reused = bool(frame.get("evidence_reused"))`；
  - `evidence_reused and route == AUTO` → **neutral**：streak 不 +1、也不 reset；已有 alert_active 保持不变，不产生新的 trigger；
  - 其余 AUTO（非复用）→ 照旧 +1；
  - 非 AUTO → 照旧 reset（即使带 `evidence_reused=True`，HUMAN / ABSTAIN / NO_CANDIDATE 仍然重置）。
- 每帧 `debounce` 审计字段（进入 ledger record 与 result）：`evidence_reused: bool`、`streak_credit: "not_counted_evidence_reused" | "counted"`。只有“reused 且 AUTO”才是 `not_counted_evidence_reused`。
- 旧调用不传 `evidence_reused` 或显式 `False` → 完全走旧计数；新跑出的 record_hash 因 debounce 多了两个审计字段而与历史 r834 存盘不同（见 §5）。

### 2.2 `src/autonomous_risk_orchestrator.py`

- `_transition_debounce(..., evidence_reused: bool = False)`：`reused_risk = evidence_reused and frame_decision == FRAME_RISK`；
  - reused RISK：streak 原值不动（`count` 不增不减），`alert = count >= debounce_frames`；`count > 0` 时 state 按 count 落 accumulating/alert，`count == 0` 时保持先前 state；**不新增 trigger**；
  - 非 reused 的 RISK / 其他 decision：原逻辑不变；reused 的 HUMAN / NO_CANDIDATE / SUPPRESSED 仍 reset。
- `_emit_frame(..., evidence_reused=False)` 透传；`_process_frame` 从 `record.get("evidence_reused")` 取值，缺省 False；`debounce` 增同名审计字段。`_fail_closed` 不传该参数，默认旧行为。
- 范围：只改 debounce 的 streak 记账；heat-state 的 ingestion 语义未改（不在本次告警放大问题内）。

### 2.3 门控脚本与重放（`reports/fusion/resident_optimizer/throughput/`，均为新文件）

- **`paced_gated_r834_r895.py`**：`paced_gated_r834.py` 的新副本。仅新增 `neardup_coalesce` 帧 `frame["evidence_reused"] = True`，routes 输出补 `evidence_reused`/`streak_credit`；**默认 `--tag` 改成 `gated_r834_r895_paced90`**，防止误跑覆盖历史 r834 产物。历史 `paced_gated_r834.py` 与已有 `.json/.jsonl/.log` 未改。
- **`paced_gated_r834_r895_replay.py`**：只读历史 r834 90 帧决策 + 36 条真实 VLM 输出，重建与 r834 相同语义的 frames（`candidates_from_eval` 同义），跑两遍**现在的主线类**：
  - baseline：帧不带 `evidence_reused`（复现 r834 原始行为）；
  - guarded：27 个 `neardup_coalesce` 帧标 `evidence_reused=True`。
  不调用模型/API；写新文件 `paced_gated_r834_r895_replay.json`。

## 3. 真实 r834 90 帧重放数字

输入：`paced_gated_r834_gated_r834_paced90.json` + `raw_gated_r834_gated_r834_paced90.jsonl`；90 帧、36 次 VLM 输出；决策 `audit_vlm 6 / changed_vlm 30 / neardup_coalesce 27 / blank_skip 27`。

| 指标 | before（同流、无 flag，r834 原行为） | after（coalesce 标 `evidence_reused=True`） |
|---|---:|---:|
| `alert_triggered_this_frame` | **7** 次：`[29, 32, 35, 38, 47, 65, 68]` | **0** |
| 去重 alerts / alert_candidates | **6** | **0** |
| route 计数 | no_candidate_with_abstention 3 / human_review_required 37 / no_candidate 36 / auto_candidate 14 | 完全相同 |
| ledger / audit | 90 条 / ok=True | 90 条 / ok=True |

- **重放保真**：before 的 route、streak、trigger 与 r834 存盘 `orchestrator_routes` **各 90/90 一致**；`record_hash` 0/90 相等是预期的审计字段变化（见 §5），不是行为漂移。
- **非复用零回归**：非 coalesce 的 **63 帧** route 全同、streak 全同。
- **复用帧**：7 帧 reused-auto（就是上述 7 个 index）streak 全部不增不减；`streak_credit=not_counted_evidence_reused` 全标出；另 20 个 coalesce 帧不是 AUTO（route 本身为 human/no_candidate 等），照旧走非 AUTO 重置，`streak_credit=counted`。
- 差异只有 7 行，形态全同：`base_streak 2 → guard_streak 1`，`base_triggered True → guard_triggered False`（index 同上去重的 7 个）。
- 重放脚本 19/19 checks 通过（`all_checks_ok: true`），见 `throughput/paced_gated_r834_r895_replay.json`。这不是 FPS / 检测准确率 / 验收数字。

## 4. 测试证据

新增 `tests/test_orchestrator_cacheguard_r895.py`（6 条）：

1. `test_reused_auto_neither_extends_nor_resets_streak` — 独立 A / reused / reused / 独立 A：streak `[1,1,1,2,2,2,3]`，只在第 2 个**独立** AUTO 触发一次，alerts=1；credit 标注正确。
2. `test_reused_flag_does_not_stop_human_or_no_candidate_resets` — 带 `evidence_reused=True` 的 HUMAN 与 NO_CANDIDATE 仍 reset；reset 后的 reused AUTO 不启动 streak；之后两个独立 AUTO 的第 2 个触发。
3. `test_default_or_explicit_false_keeps_legacy_counting` — 不传 flag 与显式 False 的 record_hash 完全一致，streak `[1,2,3]`、trigger `[False,True,False]`、alerts=1（旧行为）。
4. `test_shadow_reused_risk_is_neutral_and_two_independent_risk_frames_trigger` — `ShadowRiskOrchestrator` 同款：streak `[1,1,1,2,2]`，只在第 2 个独立 RISK 触发。
5. `test_shadow_reused_flag_does_not_stop_human_or_no_candidate_resets` — Shadow 的 HUMAN / NO_CANDIDATE reused 仍 reset；reset 后 reused RISK 不启动；最后第 2 个独立帧触发。
6. `test_shadow_default_or_explicit_false_keeps_legacy_counting` — Shadow 缺省/显式 False 与旧计数 record_hash 全同。

原始 pytest 输出（`reports/fusion/qa/cacheguard_r895_pytest.txt`）：

```text
> .\.venv\Scripts\python.exe -m pytest tests\test_orchestrator_cacheguard_r895.py tests\test_mainpath_orchestrator_r788.py tests\test_autonomous_risk_orchestrator.py -q
..............................................................           [100%]
62 passed in 1.56s
```

- 退出码 0；新增 6 条 + 既有 mainpath 12 条 + 既有 autonomous 44 条 = 62 passed。
- 旁证（不算在 62 内，未写入 raw 文件）：`pytest tests\test_reviewloop_fix_r841.py tests\test_router_fallback_r839.py -q` → **20 passed in 2.71s**。
- `py_compile` 上述 2 个 src、新测试与 2 个 throughput 新脚本 → 退出码 0。

## 5. 边界与未做

- **契约上游负责**：只有标了 `frame["evidence_reused"]=True` 才 neutral；未标/缺省仍按旧行为计数。历史 `paced_gated_r834.py` 没标（未改），只有新副本 `paced_gated_r834_r895.py` 会标；任何其他调用方（缓存命中/近重复合并）需自行透传该标记。`paced_gated_r834_r895.py` 没有实跑 API（避免重跑 VLM），它的行为由同语义的离线重放脚本覆盖。
- **record_hash 不是旧 hash**：`debounce` 新增 `evidence_reused`/`streak_credit` 会改变新记录的 hash；本轮 by design 不再与 r834 存盘逐条 hash 相同（0/90）。因此保真用 route/streak/trigger 各 90/90 + ledger/audit ok 验证。旧 ledger 的既有 hash 记录未被改动/删除。
- **r835 未重放**：只引用 r894 T4 的既有统计（14 次 trigger 中 13 coalesce/1 audit）；本轮真实重放只有 r834。
- **neutral 定义的边界**：reused AUTO/RISK 只保证 streak 不增不减；它不会自己触发新 alert，也不会清掉已经 active 的 candidate；reused 的 HUMAN/NO_CANDIDATE 仍 reset。`ShadowRiskOrchestrator` 只修 debounce 记账，不改变 heat observation 更新与 heat 冲突保守转人审逻辑。
- 非验收：r834 是回溯流、门控阈值同集调优；重放无模型调用，不是检测准确率或 1FPS 吞吐声明，也不是在线服务已重启/已接线的声明。
- 本轮未动 `app/server.py`、`src/mainpath_wiring_r884.py`、`ui/`；未 commit、未删数据、未打印 key。

## 6. 产物与最终 sha256（前 16 位）

| 文件 | sha256 前 16 |
|---|---|
| `src/mainpath_orchestrator_r788.py` | `ae6e198237cad7e9` |
| `src/autonomous_risk_orchestrator.py` | `2cc3000459beb2ed` |
| `tests/test_orchestrator_cacheguard_r895.py` | `fd236eaa1e1304d5` |
| `reports/fusion/resident_optimizer/throughput/paced_gated_r834_r895_replay.py` | `e81b5f31a293d6f2` |
| `reports/fusion/resident_optimizer/throughput/paced_gated_r834_r895_replay.json` | `3b163b9a9967c905` |
| `reports/fusion/resident_optimizer/throughput/paced_gated_r834_r895.py` | `492456f6f8f9144e` |
| `reports/fusion/qa/cacheguard_r895_pytest.txt` | `55b57ac1b34e3895` |

改前行数/哈希（基线）：`src/mainpath_orchestrator_r788.py` `cb9e5a4821ccb26a`（与 r871 报告一致），`src/autonomous_risk_orchestrator.py` `8d0b75eaf3dccc9d`。diff 统计：mainpath `+6/-1`，autonomous `+14/-3`。

## 7. 后续并发变更后的复核（r896 addendum，22:40 CST 左右）

- 交接后其他 r896 线继续改过同一批 src：`audit-review-r896` 给 `ShadowRiskOrchestrator` 加 runtime checkpoint 且 `evidence_reused` 只认 bool（非法 fail_closed）；`audit-pipeline-r896` 的 PIPE-05 把 mainpath/autonomous 的 streak 与 risk_type 并集绑定。本轮 cacheguard 字段/neutral 语义未被移除。
- 在这些并发修改之后重新验证（未改它们）：本报告同一条 pytest 命令 **62 passed in 0.74s**，原文见 `reports/fusion/qa/cacheguard_r895_post_r896_recheck.txt`；重放脚本再次运行仍 **19/19 checks**、before `alert_triggered=7 / alerts=6`、after `0 / 0`、before 的 route/streak/trigger 与 r834 存盘各 90/90。重放 JSON 已按当时工作树重新生成。
- **§6 的 sha256 表是 r895 交接时点快照**，当前工作树因上述 r896 并发改动已不是这些值（当前实测：mainpath `df22b4097380395b`、autonomous `58c1674b83f7fef0`、replay JSON `e4dd048e1e88bef7`；仍可能继续变化）。diff 统计同样只描述 r895 交接时点，不覆盖后续 r896。cacheguard 侧未观察到回归。

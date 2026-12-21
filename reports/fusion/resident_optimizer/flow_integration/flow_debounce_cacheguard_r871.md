# r871 flow-integration：防抖不把“复用证据”记成独立确认（缓存/近重复合并被放大告警的修复原型）

- 生成：2026-12-21T14:10:14+08:00；**not acceptance**；总耗时 **112.64 ms**（读 throughput r834 真实输出，无模型调用，不是 FPS）
- 断点（throughput r834 自报，跨线建议）：CPU 门控的近重复合并帧复用上一独立 VLM 结论，但 r788 `MainpathOrchestrator` 把它当第二个连续 auto 帧 → **一个独立 AUTO 被放大成一个告警**（r834：`alert_triggered_this_frame` 7 次全部发生在 `neardup_coalesce` 帧；去重后 6 个 candidate，未门控同流只有 1 个）。
- 本轮最小补丁（只在本目录，**src 未改**）：给继承结论的帧约定 `frame['evidence_reused']=True`；`_emit` 里 **reused 的 AUTO 帧既不 +1 也不重置 streak**（neutral），其余帧行为不变；`debounce` 新增 `evidence_reused`、`streak_credit=not_counted_evidence_reused|counted` 供审计。产物：`mainpath_orchestrator_cacheguard_r871.py`（打补丁副本）+ `cacheguard_r871.diff`（对 `src/mainpath_orchestrator_r788.py`，未 apply）。

## 1. 真实 r834 90 帧流重放（same frames, two orchestrators）

- 输入：`throughput/raw_gated_r834_gated_r834_paced90.jsonl`（36 次 VLM 输出）+ `paced_gated_r834_gated_r834_paced90.json`（90 帧决策）；决策计数 `{"audit_vlm": 6, "changed_vlm": 30, "neardup_coalesce": 27, "blank_skip": 27}`。
- **重建保真**：baseline 重放 90 帧的 `record_hash` 与 r834 存盘 `orchestrator_routes` 逐条一致 **90/90**、route 一致 90 条。

| 指标 | baseline（未打补丁） | guarded（打补丁副本，coalesce 帧标 evidence_reused） |
|---|---:|---:|
| alert_triggered_this_frame | **7** 次（index [29, 32, 35, 38, 47, 65, 68]，全部 coalesce） | **0** 次 |
| alerts（去重后） | **6** | **0** |
| 路由计数 | `{"no_candidate_with_abstention": 3, "human_review_required": 37, "no_candidate": 36, "auto_candidate": 14}` | `{"no_candidate_with_abstention": 3, "human_review_required": 37, "no_candidate": 36, "auto_candidate": 14}` |
| ledger / audit | 90 条 / ok=True | 90 条 / ok=True |

- **非复用帧零回归**：非 coalesce 的 63 帧 route 全同=True、streak 全同=True。
- **复用帧**：7 帧 reused-auto 的 streak 都不增不减=True，`streak_credit=not_counted_evidence_reused` 全部标出=True。

差异明细（只列 streak/trigger 变化的帧）：

| i | decision | base route | guard route | base streak | guard streak | base triggered | guard triggered |
|---|---|---|---|---:|---:|---|---|
| 29 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 32 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 35 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 38 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 47 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 65 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |
| 68 | neardup_coalesce | auto_candidate | auto_candidate | 2 | 1 | True | False |

## 2. 合成契约探针：独立 auto / reused auto / 独立 auto / reused auto / human / 独立 auto

| i | baseline route | base streak | base triggered | guarded route | guard streak | guard triggered | credit |
|---|---|---:|---|---|---:|---|---|
| 0 | auto_candidate | 1 | False | auto_candidate | 1 | False | counted |
| 1 | auto_candidate | 2 | True | auto_candidate | 1 | False | not_counted_evidence_reused |
| 2 | auto_candidate | 3 | False | auto_candidate | 2 | True | counted |
| 3 | auto_candidate | 4 | False | auto_candidate | 2 | False | not_counted_evidence_reused |
| 4 | human_review_required | 0 | False | human_review_required | 0 | False | counted |
| 5 | auto_candidate | 1 | False | auto_candidate | 1 | False | counted |

- baseline 在第 2 帧（第一个 reused 帧）就触发；guarded 只在第 3 帧（第 2 个独立 auto 帧）触发一次，第 4 帧 reused 不再加 streak；human 帧仍重置 streak。baseline alerts=1 / guarded alerts=1。

## 3. 复现与边界

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\flow_debounce_cacheguard_r871.py
```

- not acceptance; no model call (reuses throughput r834 real outputs); not a detection accuracy claim
- the patch is a prototype copy in flow_integration/ + diff; src/mainpath_orchestrator_r788.py is UNCHANGED
- contract requires upstream (gate/caller) to set frame['evidence_reused']=True; throughput r834's own script did not set it
- neutral semantics chosen: reused AUTO frame neither extends nor resets streak; a human/none frame still resets
- r834 gate thresholds were tuned in-sample on that stream; this probe only checks debounce credit accounting
- 补丁校验：`git apply -p0 --check --ignore-whitespace cacheguard_r871.diff` 通过（源文件 CRLF）；`src/mainpath_orchestrator_r788.py` sha256 前后不变（前 16 位 `cb9e5a4821ccb26a`）。
- 仍需主线：评审 `cacheguard_r871.diff` 并在 gate→orchestrator 的组装处（throughput r834 的 `paced_gated_r834.py` 现在没设 flag）设置 `evidence_reused`；否则补丁对现有调用方不生效（baseline 行为）。

断言 checks：True（18/18）。机器可读结果见 `flow_debounce_cacheguard_r871.json`。

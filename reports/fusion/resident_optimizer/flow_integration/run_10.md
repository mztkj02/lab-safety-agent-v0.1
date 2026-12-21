# r806 flow bridge 小跑（10 张真实 VLM v2 + 真实 bbox 产物）

- 生成：2026-12-21T00:02:46+08:00；总耗时 **630.71 ms**；**not acceptance**
- 链：VLM v2 风险预测 (`ds_part*_predictions_v2.json`, 含 confidence/evidence) + bbox (`ensemble_boxes_pilot15.json` / `v3_part*.json`) → r788 `MainpathOrchestrator` → 人审队列 → **临时** EventStore → `HumanReviewLoop.list_pending` → Flask `/api/events/review-queue`
- 10 张路由：`{"human_review_required": 4, "no_candidate_with_abstention": 0, "auto_candidate": 3, "no_candidate": 3}`；单帧 0 alert（预期）；ledger 10 条 verify=True；head `501952a5e6eeb898…`
- 合成 3 帧探针（extheat_004 同 track 重复）：streaks=[1, 2, 3] triggered=[False, True, False] alerts=1 （`RecordingNotifier` mock，无真实发送）
- 回滚探针：{"ok": true, "n_before": 13, "rollback_to": 3, "kept": 4, "removed": 9, "runtime_state_rewound": true, "after_rollback_verify_ok": true, "replay_after_rollback_hashes_equal": true, "final_n": 13, "final_head_equal": true, "final_verify_ok": true}
- 持久化：ShadowEvidenceStore append_run ok=True records=13 queue=4
- 导出：4 findings → temp EventStore → list_pending=4；GUI `/api/events/review-queue` count=4；合成 confirm/undo smoke closed=True
- 全 71 对照：r788 vs 未接线 `judge_risks` 分歧 **29/71**（详见 flow_audit_r806.md）

## 10 张明细

| # | sample | VLM | 路由 | bbox 源/框数 | queue | record_hash |
|---|---|---|---|---|---|---|
| 0 | extheat_004 | yes | auto_candidate | pilot15_ensemble / 9 | — | `e2e21da62526de9b…` |
| 1 | commons_177 | yes | auto_candidate | expand56_v3_container_only / 6 | — | `4f12246e7122e734…` |
| 2 | labshield_055_head | yes | auto_candidate | expand56_v3_container_only / 23 | — | `d2f986f20b444d54…` |
| 3 | risk_022 | partial | human_review_required | pilot15_ensemble / 3 | mpq-0001 | `a460fe2662c3ec60…` |
| 4 | extheat_013 | partial | human_review_required | pilot15_ensemble / 7 | mpq-0002 | `8910dab30d1df5e9…` |
| 5 | risk_049 | partial | human_review_required | pilot15_ensemble / 2 | mpq-0003 | `f4380d2731f16cd5…` |
| 6 | commons_323 | partial | human_review_required | pilot15_ensemble / 9 | mpq-0004 | `211d3bd73369fe21…` |
| 7 | extheat_007 | no | no_candidate | pilot15_ensemble / 3 | — | `de0202888ed50f1f…` |
| 8 | commons_311 | no | no_candidate | pilot15_ensemble / 11 | — | `87962776649f2793…` |
| 9 | commons_245 | no | no_candidate | expand56_v3_container_only / 8 | — | `501952a5e6eeb898…` |

## 耗时 (ms)

- load_inputs: 58.71
- join_evidence: 25.31
- rule_crosswalk: 0.66
- orchestrator_10_stills: 10.6
- orchestrator_debounce_probe: 9.26
- rollback_probe: 31.77
- ledger_persist: 60.96
- export_eventstore_reviewloop: 60.73
- gui_api_test_client: 193.85
- overlays: 151.04

## 限制

- 10 stills from r785 holdout; NOT a test set, NOT acceptance, NOT accuracy/FPS proof
- bbox artifacts are exploratory AI boxes (pilot15 ensemble / expand56 v3 container-only), not gold
- routes are r788 conservative candidate-only routing; nothing is confirmed (confirmed_findings=0)
- single-frame stills cannot satisfy debounce_frames=2; the 3-frame probe is SYNTHETIC repetition
- alert delivery is RecordingNotifier mock only; no real notification
- GUI verification uses Flask test_client against a temp root, not the live server or browser
- the synthetic confirm/undo smoke is not a real human review

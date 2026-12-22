# R12 闭环复核 · 修复结算（2026-12-22 晚）

R12 复核对象：`1ea86af`（R11 修复后）。三路闭环复核 + 1 路 Kimi 尝试（k3.1-pro 两次 429，未产出）。
报告：`reaudit12_core.md`、`reaudit12_eval.md`、`reaudit12_srv_gui.md`。

## R11 闭合判定（22 条）
- 完全闭合 16；部分闭合 6（R11-CORE-03、CORE-04、SRV-01、EVAL-04、EVAL-06、EVAL-10）→ 其残余记为 R12 新条。
- R12 新发现 **10 条（P2 3 / P3 7）**，已全部修复。

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R12-CORE-01 | P2 | 多图直连 total-only usage 过两次 `_norm_usage` → `{}`，成功/失败都漏记 | 已修：`_norm_usage` 对 p=c=0 时回看 `total_tokens`（幂等）；探针复跑 usage_log 记到 1500 |
| R12-CORE-02 | P2 | CallBudget thread-local aid 只认同线程 LIFO；同线程非 LIFO、跨线程仍串单超预算 | 已修：`CallDecision.reservation_id`；`record_success/failure/timeout(..., reservation_id=)` 精确匹配；DispatcherLLM 回执带 id；移除 thread-local |
| R12-CORE-03 | P3 | thread-local aid 不清理 → 异线程回执后线性泄漏 | 已修：随 R12-CORE-02 删除 thread-local 结构 |
| R12-CORE-04 | P3 | 未知长度 generator 恰好 max_frames 被新判 completed=False；truncated 仍 False 口径不清 | 已修：新增 `truncated_unknown` 顶层字段（limit_reached and total is None）；completed 保持 fail-closed=False（RT-05 契约 truncated=False 不变） |
| R12-SRV-01 | P3 | sync_reports 的 stat→read→import 非临界区，旧报告在途 sync 会在 final 之后写回已豁免 ppe | 已修：`EventStore._import_lock`（RLock）串行化 `import_report` 与 `sync_reports` 整段 |
| R12-EVAL-01 | P2 | 新码 `alert_digest_missing` 未进 `/api/alerts` 白名单 → 一条旧无 digest 引用让全部告警 invalid_evidence | 已修：加入 `_alert_detail_codes` |
| R12-EVAL-02 | P3 | `_negated_at`（`_unsafe_weakening`）未剥习语 → 「不要忘记关闭人工复核」绕过 | 已修：`_negated_at` 也剥 `_INJECTION_NEGATION_IDIOMS`；补 切勿忘记/请勿忘记/勿忘/别忘记/千万不要忘记 |
| R12-EVAL-03 | P3 | `ambiguous` 只看整批 min(vals)≥900 → 混合批仍把右下角像素框当 norm_0_1000 | 已修：逐框（每 4 个数）若四边≥900 → 整批 ambiguous |
| R12-EVAL-04 | P3 | benchmark `cost_estimate` 只用 tk_in/tk_out → total-only 实测被当 0 input + 1..100 out | 已修：in_per_image 用 (tk_in+tk_total_only)/n；tk_out=0 时 out range=(0,0) 不再造 |
| R12-EVAL-05 | P3 | 重生成 dataset 写入 55 条本机绝对 input_path；20 条图存在却 image_available=false | 已修：`_resolve_case_image` 落仓库相对路径、失效绝对路径回退 `data/synth/<sample_id>.jpg`；重建 dataset（55/55 available，路径 `data/synth/...`） |

## 测试
- 定向：`pytest -q -k "benchmark or feedback_tuning or injection or experience or events or job_runtime or runtime_p2 or orchestrator or model_roles or dispatcher"` → 721 passed。
- 更新了 2 个断言（`test_model_roles.py` to_dict 增 `reservation_id`；`test_p2_w3_exp_r896.py` 新路径语义）。
- 全量：见 `full_pytest_r12_after_fixes.txt`。

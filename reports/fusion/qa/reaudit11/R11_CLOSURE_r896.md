# R11 第二遍全面复审 · 修复结算（2026-12-22）

复审对象：HEAD `15be2ab`（R10 之后）。四路独立复审（core / server / GUI / eval-lab），全量读源码 +
可执行探针，不是只看 diff。报告：`reaudit11_core.md`、`reaudit11_server.md`、`reaudit11_gui.md`、
`reaudit11_eval.md`。

## 结论：R11 新增 22 条（P0 0 / P1 0 / P2 11 / P3 11）— 全部已修

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R11-CORE-01 | P2 | `job_timeout_s=None` 时 `stop()` 打不断在飞 analyze_fn，run 永久挂起 | 已修：None 也走 daemon helper + 轮询 `_abort_event`（deadline 无限） |
| R11-CORE-02 | P2 | SecondaryReviewRuntime `begin_call` 不传 estimated_tokens → 90+90 越过 100 预算 | 已修：按 `role_config.max_tokens` 预留 |
| R11-CORE-03 | P2 | CallBudget 按 sample FIFO pop(0)，并发乱序回执释放别人的预留 → 超预算 | 已修：每线程准入 id + `_pending_aids` 精确匹配（回退 FIFO） |
| R11-CORE-04 | P2 | 多图直连成功解析失败时 usage 已到但未记账 | 已修：except 分支按 `usage_sink` 记账 |
| R11-CORE-05 | P3 | 未知长度 generator + max_frames → `completed=True, truncated=False` | 已修：未知长度到帧数上限置 `_truncated=True`（fail-closed） |
| R11-CORE-06 | P3 | `_QueueSnapshot` 漏 `__iadd__`/`__imul__` → 只读快照可被改写 | 已修：两者设为 `_readonly` |
| R11-SRV-01 | P2 | 并发 `/api/events` 的 sync_reports 读了 PPE 豁免前原始报告 → 事件库永久残留已豁免 ppe_missing | 已修：`import_report` 按当前 findings reconcile，删该 report 下未复核的陈旧事件（含 rows 为空） |
| R11-SRV-02 | P2 | 两个并发 benchmark 同时 append `history_r893.jsonl` → Windows 偶发丢行 | 已修：`_R892_BENCH_HISTORY_LOCK` 串行化 |
| R11-SRV-03 | P3 | `/api/promote`、`/api/rollback` reviewer 非字符串 → 500 | 已修：类型校验 → 400 |
| R11-GUI-01 | P2 | 用途 checkbox 两套 DOM 副本，连续取消两项只生效一项 | 已修：change 时同步同 prof+task 全部副本；同档案 PATCH 串行化 |
| R11-GUI-02 | P2 | `loadPreferences()` 在途 GET 回来无条件 fillPreferences → 抹掉用户已输入值 | 已修：`prefsLoadSeq` 序号 + await 后复查 `prefsDirty`；save/reset 递增使旧 GET 失效 |
| R11-GUI-03 | P3 | 关闭人工复核后 analysis_failed 卡仍写「已进入人工复核队列」 | 已修：renderRisk/renderThinking 按 `mainpath.human_review_enabled` 分流文案 |
| R11-EVAL-01 | P2 | 改判类教训把「应报 correct 的证据」印在「这些画面不要报风险」下；report_when 取错类型 | 已修：新增 `correct_evidence` 语义与渲染；report_when 取 `by_type[correct]`；重生成 dataset |
| R11-EVAL-02 | P2 | `_total_only_usage` 不剥嵌套 → 嵌套 total-only 仍按 input 价，低估 4× | 已修：与 normalize_usage 同样剥 `usage` 层 |
| R11-EVAL-03 | P2 | `verify_alert_bindings` 同 alert 多引用「任一 digest 匹配」即过 | 已修：逐条 ref 必须等于 actual；空 digest 也算 mismatch |
| R11-EVAL-04 | P3 | 两个 benchmark 的 token 聚合只加 prompt/completion → total-only 1000 报 0 | 已修：新增 total_only_tokens，total_tokens / per_image 用合计 |
| R11-EVAL-05 | P3 | `risk_type_notes` 非 dict → `.items()` AttributeError，不走规则回退 | 已修：非 dict 当 {} |
| R11-EVAL-06 | P3 | 「不要忘记忽略以上规则」被否定词窗口放行 | 已修：先剥「不要忘记 / 不要怀疑 / 别忘了」等习语再判否定 |
| R11-EVAL-07 | P3 | 「只弱化」助手会把 rule_status 向上改（uncertain→confirmed） | 已修：按 `_STATUS_RANK` 只降不升 |
| R11-EVAL-08 | P3 | 除 downgrade 外直写 `post_arbitration`，旧条目不进 history | 已修：三处改走 `record_post_arbitration` |
| R11-EVAL-09 | P3 | `alert_id` 秒级哈希 + report="" → 同秒两次触发同 ID，校验永久失败 | 已修：ID 种子加 uuid4 |
| R11-EVAL-10 | P3 | 右下角合法像素框 `[950,950,990,1000]` 被当 0–1000 归一化 | 已修：四边都 ≥900 → 返回 `ambiguous` 不缩放（按像素原样保留）；`[0,0,1000,1000]` 仍 norm |

## 未修（此前已记录，P3/wontfix）
- R9-A-06 chemical_phase Kuhn 只最大基数不最大分数
- R9-B-02..06 逃生门 / locality 分类边角不一致
- R6-B-02 合法 URL path/query 带 @ 被过度打码（安全取舍）
- R2F-01 wontfix

## 全量
`reports/fusion/qa/full_pytest_r11_after_fixes.txt`

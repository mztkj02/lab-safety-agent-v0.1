# R10 复审 · 修复结算（2026-12-22）

R10 复审对象：`ed95ed5..d8f29b2` 的 R9 修复。2 位独立复审员；报告
`reports/fusion/qa/reaudit10/reaudit10_a.md`、`reaudit10_b.md`。

## R10 新增 7 条（P0 0 / P1 0 / P2 3 / P3 4）— 全部已修

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R10-A-01 | P2 | `_QueueSnapshot(list(cache))` 每帧 O(n) 拷 list 头 → 仍 O(n²)（3200 帧 90.6MB） | 已修：`_QueueSnapshot(src, n)` 只存 (源列表, 当时长度)，构造 O(1)，读时 copy 前 n 项 |
| R10-A-02 | P3 | list 子类语义不完整（reversed/count/index/*/+ 读空基列表；append 改隐藏基列表） | 已修：显式实现 reversed/count/index/__mul__/__radd__；变更方法抛 TypeError；加 __deepcopy__/__reduce__ |
| R10-A-03 | P3 | 锁文件在 root/knowledge → root 只读时 ensure_built 抛 PermissionError（即使已最新） | 已修：`_is_fresh()` 无锁快速路径（已最新直接 return） |
| R10-B-01 | P2 | total-only 全按 input 价计 → 默认模型最坏低估 4× | 已修：`_total_only_usage` + `_compute_cost(total_only=True)` 用 max(input,output) 单价 |
| R10-B-02 | P2 | benchmark 的 `_bench_usage_from_raw` 仍丢 total-only → benchmark 预算绕过 | 已修：total-only → {0,0,total}；settle_reservation 带 total_tokens |
| R10-B-03 | P3 | R9-C-04 的 ValueError 兜底 report_id=path.parent.name → 不可回查（真实 id 是 legacy_hash） | 已修：用 record 的 id 兜底（detail 与 api_report 两处） |
| R10-B-04 | P3 | `total_records` 仍是切片后 len(records) | 已修：total_records=全量 _total_available，新增 evaluated_records；子集提示带两者 |

## 已核验闭合（R10 复审员）
R9-A-02（duplicate 污染）、R9-A-03、R9-A-04/05、快照「当时」状态与隔离、active_evidence 注释、
R9-C-04 的 500、subset 变 True、forecast 重试（0.95s 后抛、旧文件不变）、sample_id 校验无误杀。

## 全量
`reports/fusion/qa/full_pytest_r10_after_fixes.txt`。

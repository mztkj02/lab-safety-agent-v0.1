# R7 复审 · 修复结算（2026-12-22）

R7 复审对象：`4f1e39b..12819c5` 的 R6 修复 + R2 遗留 P2 修复。2 位独立复审员；报告
`reports/fusion/qa/reaudit7/reaudit7_a.md`、`reaudit7_b.md`。

## R7 新增 14 条（P0 0 / P1 0 / P2 6 / P3 8）

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R7-A-01 | P2 | streaming feeder 越过 max_frames/duration 预取；越限异常误报 source；feeder 残留 | 已修：`_iter_stop` 事件 + `_iter_limited` 不抛越限后异常 |
| R7-A-02 | P3 | close() 队列满 drain 把并发 flush_events barrier 丢掉 → flush 永久等 | 未修 |
| R7-A-03 | P3 | close() 2s 超时后 dispatcher 仍存活并继续回调 event_sink | 未修 |
| R7-A-04 | P2 | job feeder 越过 max_frames 预取 9 项；run 返回后 feeder 仍存活 | 已修：`_feeder_stop`，finally 置位 |
| R7-A-05 | P2 | 成本护栏 0.2s 轮询猜 EOF → 收尾慢的源被误报 cost_limit_hit | 已修：等 feeder 给下一项或 done（不再用超时猜） |
| R7-A-06 | P3 | 恰好花完预算后源抛异常被吞（旧版会传播） | 未修 |
| R7-A-07 | P2 | `_recent_frames` 每帧缓存整 human_review_queue 深拷贝 → O(n²) | 已修：缓存里 queue 置 []，duplicate 时用当前 queue 补 |
| R7-A-08 | P3 | chemical_phase 全局贪心不是最大匹配（非退化） | 未修 |
| R7-B-01 | P2 | CorrectionRecord 不存 sample_id/report_id/frame → 前端 mine 过滤恒真、跨报告串单 | 已修：三字段 + record() 参数 + server 传入 |
| R7-B-02 | P2 | storage 置信度门 NaN/Inf 比较为 False → 绕过 | 已修：math.isfinite 检查 |
| R7-B-03 | P3 | storage fallback 仍固定 0.85 置信度 | 未修 |
| R7-B-04 | P3 | 全隔离时 elif 仍输出 "n=0 条样本全部来自…" | 已修：`elif feedback and ...` |
| R7-B-05 | P3 | approve 后 pending 回填只校 bboxLoadToken，不校 bboxCorrection | 未修 |
| R7-B-06 | P3 | pending 重拉失败时已批准卡仍显示"还有 N 条…" | 未修 |

## 已核验闭合（R7 复审员）
- KB 锁：嵌套深度、异常/超时归零、8 进程混合 build()/ensure_built() 4 轮 32 进程 0 错误。
- storage prompt 要求逐项 confidence；0.9+evidence 正例通过。
- stream 原三条密码样本均打码（过度打码为 R6-B-02 已记录 P3）。
- R2-STREAM-01/03、R2-JOB-01/02 原复现均通过；rollback 400 步差分 0 mismatch。

## 全量
`reports/fusion/qa/full_pytest_r7_after_fixes.txt`。

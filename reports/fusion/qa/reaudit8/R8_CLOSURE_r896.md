# R8 复审 · 修复结算（2026-12-22）

R8 复审对象：`12819c5..cffb946` 的 R7 修复。2 位独立复审员；报告
`reports/fusion/qa/reaudit8/reaudit8_a.md`、`reaudit8_b.md`。

## R8 新增 8 条（P0 0 / P1 1 / P2 4 / P3 3）

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R8-A-01 | P1 | 成本护栏无上限等 feeder → 阻塞 iterator 挂死 run（R2-JOB-02 回归） | 已修：预算到点立即停；已知 total 按 total 判 hit，否则只在队列已有下一项才算 |
| R8-A-02 | P2 | streaming max_frames=1 仍预取 6 项 | 已修：credit 信号量按需拉取（零预取），实测 pulled=[0] |
| R8-A-03 | P2 | job max_frames=1 仍预取 10 项 | 已修：同上，实测 pulled=[0] |
| R8-A-04 | P2 | process_frames() 返回的 list 每帧仍带全量 human_review_queue 深拷贝 → O(n²) | 未修（需改返回结构） |
| R8-A-05 | P3 | streaming reader 异常路径不置 _iter_stop → feeder 残留预取 | 未修 |
| R8-A-06 | P3 | duplicate 的 human_review_queue 用当前队列 → 与首次结果不严格一致 | 未修 |
| R8-B-01 | P2 | `math.isfinite(float(confidence))` 对 10**400 大整数抛 OverflowError → 500 | 已修：try/except OverflowError |
| R8-B-02 | P3 | 旧报告无 report_id → /api/analysis_records detail 不补 → mine 过滤掉正确纠错 | 未修 |

## 已核验闭合（R8 复审员）
- R7-A-01 越限异常不再误报 source；R7-A-04 feeder 线程退出；R7-A-05 慢收尾 exact-budget 已修。
- R7-B-01 新报告三字段落盘正确（含 video frame）；旧记录 from_dict 缺字段→""；to_dict 13 键兼容。
- R7-B-02 NaN/Inf 已拒；R7-B-04 全隔离只剩隔离 warning。

## 全量
`reports/fusion/qa/full_pytest_r8_after_fixes.txt`。

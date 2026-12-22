# R6 复审 · 修复结算（2026-12-22）

R6 复审对象：R5 修复（058ddbc..4f1e39b）的 diff。2 位独立复审员；报告
`reports/fusion/qa/reaudit6/reaudit6_a.md`、`reaudit6_b.md`。

## R6 新增 7 条（P0 0 / P1 0 / P2 3 / P3 4）

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R6-A-01 | P2 | `_kb_process_lock` 在拿锁前写初始字节，8 进程同时首次 build 仍 PermissionError | 已修：删初始写入（msvcrt.locking 可锁 0 字节文件） |
| R6-A-02 | P2 | `kb --build` 直连 `build()` 不拿跨进程锁 | 已修：`build()` 自身拿锁（thread-local 重入，`_build_unlocked`） |
| R6-A-03 | P3 | 锁路径依赖 tempfile.gettempdir()（不同 TEMP 锁不同文件） | 未修 |
| R6-A-04 | P3 | POSIX flock 无超时 | 未修 |
| R6-A-05 | P3 | 全注入隔离后仍提示"尚无本地复核样本"、status=no_feedback | 已修：文案 + status=all_quarantined |
| R6-B-01 | P2 | `_sanitize_error` query/fragment 里 @ 前含 =/& 时仍漏打码 | 已修：netloc 无 @ 且 token 含 @ 一律走 scheme 兜底（宁可多打码） |
| R6-B-02 | P3 | 上述兜底把合法 URL 的 path/query 里 @ 改坏（如 /@alice） | 已知取舍，接受（不再误放行密码） |

## 同批修掉的 R2 遗留 P2（R2 复审时未完成）
- src-stream：STREAM-01 close() 队列满+sink 阻塞不再永久挂（put_nowait + 清队列 + 有上限 join）；
  STREAM-03 迭代源 stop() 可打断（daemon feeder + 有界队列）；JOB-01 JobRuntime.stop() 可打断
  next(iterator)（同 feeder）；JOB-02 成本护栏移到 next() 之前（恰好花完预算不算 hit）。
- src-lab：LAB-01 chemical_phase 全局贪心（可退到次优行）；LAB-05 focused_review storage 回退
  置信度/证据门；LAB-06 external_labels.csv 进 meta.sources；LAB-08 "reagent bottle" 识别为容器。
- src-aux：AUX-02 幂等缓存不再 64 条 FIFO 逐出；AUX-03 checkpoint 只存 queue 长度（O(n)）。
- ui：R2-UI3-04 pending YOLO 纠错多条：显示剩余条数、批准后重新拉 pending 自动显示下一条。

## 仍剩的 R2 P2
- R2-UI4-04：fusion run_artifacts 记录的 Markdown 下载走 `/api/report/<sample_id>` 只搜
  reports/sessions → 404（未修）。

## 全量
`reports/fusion/qa/full_pytest_r6_after_fixes.txt`。

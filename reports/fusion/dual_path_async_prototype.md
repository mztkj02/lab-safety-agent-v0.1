# 快慢双路异步原型实测（dual-path async prototype）

- 生成时间：2026-12-19T18:47:15+08:00；脚本：`scripts/dual_path_async_prototype.py`；原始数据：`reports/fusion/dual_path_async_prototype.json`。
- **定位：原型 / 影子基准，不是默认 streaming runtime，不是精度、验收或默认配置结论。** 检测器仅用 COCO-s（yolo11s）作 proxy；本脚本只测检测/调度时序与证据链，不改默认/benchmark/blind，不做 accuracy 声称。
- 真实数据：3 段 `data/web_video/*.mp4` 项目真实视频，各 12.0s / 120 帧 / 10 fps / 1024×768（原生时间戳节奏实时喂帧）；每段都跑 `fast_only` 基线与 `dual_async`，并在 `video_spill_persist.mp4` 上追加 burst 压力与 timeout 注入两个调度压力场景。
- 运行环境：CPU only（torch 2.15.0+cpu CPU build，CUDA available=False），24 逻辑核；默认调度隔离 = 全核 [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23] 时间共享，快路 10 torch 线程 + 进程优先级 `high`（class 128，HIGH），慢路 worker 8 torch 线程 + 优先级 `below_normal`（class 16384，低于快路，best-effort）。同机运行采样 CPU 35.7% → 13.1%。

## 0. 一眼结果（实测）

- **video_spill_persist**（12.0s/120帧）：fast-only 处理 120/120、drop 0、10.05 FPS；dual-async 快路处理 120/120、drop 0、10.04 FPS（Δ -0.01）；慢路提交 21 / 完成 21 / 超时 0 / 失败 0 / 被覆盖丢 0，源时间覆盖率 100.0%（union 窗口 100.0%），慢路 detect p50 318.79 ms。
- **video_ppe_persist**（12.0s/120帧）：fast-only 处理 120/120、drop 0、10.04 FPS；dual-async 快路处理 120/120、drop 0、10.04 FPS（Δ 0.00）；慢路提交 21 / 完成 21 / 超时 0 / 失败 0 / 被覆盖丢 0，源时间覆盖率 100.0%（union 窗口 100.0%），慢路 detect p50 335.42 ms。
- **video_food_transient**（12.0s/120帧）：fast-only 处理 120/120、drop 0、10.04 FPS；dual-async 快路处理 120/120、drop 0、10.04 FPS（Δ -0.01）；慢路提交 21 / 完成 21 / 超时 0 / 失败 0 / 被覆盖丢 0，源时间覆盖率 100.0%（union 窗口 100.0%），慢路 detect p50 328.52 ms。
- **video_spill_persist::dual_async_burst_stress**：快路 120 帧 / drop 0 / 10.03 FPS；慢路提交 60、完成 35、超时 0、被覆盖丢 25、回退 0、源时间覆盖率 58.3%；快路无实质退化判定=true。
- **video_spill_persist::dual_async_timeout_injection**：快路 120 帧 / drop 0 / 10.04 FPS；慢路提交 21、完成 0、超时 21、被覆盖丢 0、回退 21、源时间覆盖率 0.0%；快路无实质退化判定=true。
- 汇总：全部 8 个场景快路 FPS≥1 = **true**；`dual_async` 三视频快路无实质退化 = **true**。判定阈值是原型自定（见 §2），不是验收。

## 1. 配置与设计（原型）

- 检测器：`D:\XHHinfo\tmp\coco_yolo11s.pt`（sha256 `85a76fe86dd8afe3…`），COCO-s / yolo11s，`imgsz=640`，`conf=0.25`，device=cpu；快路每帧 1 次 predict；慢路每关键帧顺序 predict 5 次（full + 2×2 切块，切块重叠 10% of min(H,W)，切块框映射回原图坐标）。
- 读帧：reader 线程按源视频 FPS/PTS 实时释放帧（10fps/100ms），写入有界 fast inbox（容量 8，满则丢最旧，latest-wins）；快路主线程逐帧检测。该实时节奏模拟是为了得到有意义的 fast drop/FPS；不是直接读文件尽量快，也不是项目默认 runtime 的整条链。
- 慢路触发：关键帧 = 每 1.0s（按源 PTS tick）+ 场景变化（快路顺带算 64×48 灰度平均绝对差，阈值 6.0/255，最小间隔 0.5s 去抖）；两种条件可同时命中，记为 `interval+scene_change`。每段视频的慢路配置见各 run 的 `scenario_config`。
- 慢路调度：最新帧队列容量 1（共享内存槽 + 非阻塞锁 acquire(False)）；worker 正在算时新关键帧覆盖未取走的旧槽，旧任务记为 `dropped_superseded`。慢路带 `slow_timeout_s` 预算，在 tile 之间检查；超时/失败不产生 completed，回退用**同帧快路结果**（证据里带 `fallback`）。
- 隔离设计：快路 = 主进程主线程（+ reader 线程），10 torch 线程，进程优先级 `high`（HIGH，class=128）；慢路 = 独立 **spawn worker 进程**（PID 见各 run，8 torch 线程，优先级 `below_normal`，BELOW_NORMAL best-effort），进程内再起专用线程 `slow-accuracy-worker` 单线程循环持有独立 YOLO 实例。默认两者都可用全部 CPU 核（[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]），靠 **进程优先级 + 独立进程/线程池** 隔离：快路高优先级线程可抢占慢路，慢路只吃快路剩余算力；**不是**同进程线程共享模型/线程池。快路只做一次非阻塞共享内存 memcpy 发布关键帧（锁忙则跳过并计 `submit_rejected_busy`），从不等待慢路结果；`producer_done` + join 只在快路循环结束后发生，且不计入 fast FPS。
- 证据链：每个 worker 处理过的慢路 job 在 JSON `slow_evidence` 中有：`frame_idx` / `pts_s` / 触发原因与 scene_diff / 每 tile 检测数与耗时 / 全部框（原图坐标 + `source_tile` / tile origin / tile 大小 provenance）/ 并集 NMS50 框数 / worker 时间戳与 detect 耗时 / 排队等待 / **同帧快路结果（框、类别、数量、detect ms）**；非 completed 的 job 带回退记录。

视频：

| 视频 | fps | 帧数 | 时长 s | 分辨率 |
|---|---:|---:|---:|---|
| video_spill_persist.mp4 | 10.0 | 120 | 12.0 | 1024×768 |
| video_ppe_persist.mp4 | 10.0 | 120 | 12.0 | 1024×768 |
| video_food_transient.mp4 | 10.0 | 120 | 12.0 | 1024×768 |

## 2. 快路实测（fast path）

`fast_fps = fast_processed / (reader_start → 最后一帧快路检测结束)`；`fast_fps_active_span` 为第一帧快路开始→最后一帧结束；drop 由 reader 入队时被挤出的帧计数。

| 视频 | 场景 | 解码帧 | 快路处理 | 快路丢帧(丢率) | fast FPS | 活跃span FPS | detect p50/p95/max ms | 队列等待 p95 ms | ≥1FPS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| video_spill_persist | fast_only | 120 | 120 | 0 (0.0%) | 10.05 | 10.06 | 42.06 / 51.81 / 65.45 | 0.27 | true |
| video_spill_persist | dual_async | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 57.91 / 67.21 / 75.22 | 0.09 | true |
| video_spill_persist | dual_async_burst_stress | 120 | 120 | 0 (0.0%) | 10.03 | 10.04 | 60.83 / 71.34 / 85.91 | 0.12 | true |
| video_spill_persist | dual_async_timeout_injection | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 53.67 / 64.79 / 68.74 | 0.17 | true |
| video_ppe_persist | fast_only | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 48.76 / 55.55 / 62.26 | 0.19 | true |
| video_ppe_persist | dual_async | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 57.09 / 64.95 / 73.46 | 0.09 | true |
| video_food_transient | fast_only | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 48.88 / 59.50 / 68.44 | 0.42 | true |
| video_food_transient | dual_async | 120 | 120 | 0 (0.0%) | 10.04 | 10.05 | 59.34 / 67.81 / 74.28 | 0.10 | true |

- 说明：本原型的快路只含解码/读帧 + COCO-s@640 检测（不含 tracker、rules、gateway、sensor/VLM、输出等整链开销）；本机 fast-only detect p50 约 42.1–48.9 ms，dual_async 下约 57.1–59.3 ms（增加 8.3–15.8 ms；慢路并发占用剩余算力/内存带宽的代价），都低于 10fps 到达间隔 100ms，因此实测 120/120 帧、drop 0、快路 FPS 约 10.0（见上表）。之前 r724 整链影子 benchmark 的 COCO-s@640 `~9.3 FPS / drop ~6–7%`（90 帧）包含整条 streaming 链与别的负载/设置，这里不是同一个测量口径，不能直接对比或声称复现了那个数字；这里更快的快路正是本原型真实测到的结果。

## 3. 同视频对比：fast-only 基线 vs 双路异步（以及压力场景）

| 视频 | 对照场景 | FPS 基线→对照 (Δ) | 处理帧 基线→对照 | 丢帧 基线→对照 | detect p50 基线→对照 (ms) | 处理全帧 | ≥1FPS | FPS≥90%基线 | 丢帧不差于基线+1pp | 判定 |
|---|---|---:|---:|---:|---:|---|---|---|---|---|
| video_spill_persist | dual_async（vs fast_only） | 10.05→10.04 (-0.01) | 120→120 | 0→0 | 42.06→57.91 (+15.85) | true | true | true | true | **true** |
| video_spill_persist | dual_async_burst_stress（vs fast_only） | 10.05→10.03 (-0.02) | 120→120 | 0→0 | 42.06→60.83 (+18.77) | true | true | true | true | **true** |
| video_spill_persist | dual_async_timeout_injection（vs fast_only） | 10.05→10.04 (-0.01) | 120→120 | 0→0 | 42.06→53.67 (+11.61) | true | true | true | true | **true** |
| video_ppe_persist | dual_async（vs fast_only） | 10.04→10.04 (+0.00) | 120→120 | 0→0 | 48.76→57.09 (+8.33) | true | true | true | true | **true** |
| video_food_transient | dual_async（vs fast_only） | 10.04→10.04 (-0.01) | 120→120 | 0→0 | 48.88→59.34 (+10.46) | true | true | true | true | **true** |

- 判定是原型预算阈值：处理全部源帧、FPS≥1、FPS≥90% 同视频 fast-only、处理帧数不低于基线、丢率不高于基线+1pp。它只说明本机本原型在实时 10fps 喂帧下双路没有拖慢快路；**不是**验收、也不是跨机器/跨负载的 SLA 承诺。
- **判定不含 detect p50**：dual_async 的逐帧 detect p50 实测由基线约 42–49 ms 升到约 57–59 ms（+8–16 ms，约 +17–38%，见上表）；即快路吞吐/FPS/丢帧/处理帧数未退化，但单帧检测延迟有约 8–16ms 的并发代价，仍远低于 100ms 帧预算、不导致丢帧。如实列出，不把 p50 退步隐藏。

## 4. 慢路异步实测（slow worker）

| 视频 | 场景 | 触发 | 提交 | 完成 | 超时 | 失败 | 被覆盖丢 | 槽忙拒 | 完成/提交 | 源时间覆盖率(±半间隔取点) | union窗口覆盖率 | 最大间隔 s | 慢路 detect p50/p95 ms (completed) | 排队等待 p50/p95 ms (all) | 回退 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| video_spill_persist | dual_async | 21 | 21 | 21 | 0 | 0 | 0 | 0 | 1.000 | 100.0% | 100.0% | 1.00 | 318.79 / 366.05 | 1.58 / 8.82 | 0 |
| video_spill_persist | dual_async_burst_stress | 60 | 60 | 35 | 0 | 0 | 25 | 0 | 0.583 | 58.3% | 58.3% | 0.40 | 347.15 / 412.95 | 93.61 / 182.86 | 0 |
| video_spill_persist | dual_async_timeout_injection | 21 | 21 | 0 | 21 | 0 | 0 | 0 | 0.000 | 0.0% | 0.0% | 12.00 | n/a / n/a | 2.50 / 3.51 | 21 |
| video_ppe_persist | dual_async | 21 | 21 | 21 | 0 | 0 | 0 | 0 | 1.000 | 100.0% | 100.0% | 1.00 | 335.42 / 366.23 | 2.01 / 51.77 | 0 |
| video_food_transient | dual_async | 21 | 21 | 21 | 0 | 0 | 0 | 0 | 1.000 | 100.0% | 100.0% | 1.00 | 328.52 / 365.08 | 2.19 / 114.96 | 0 |

口径（避免把 coverage 读成 accuracy）：
- `提交` = 快路成功写入 latest-only 槽的关键帧数；`触发` = 命中 interval/scene 的次数；槽被 worker 短暂占用导致非阻塞 acquire 失败时记 `槽忙拒`，不阻塞快路。`提交 = worker 处理数 + 被覆盖丢`（JSON 有 invariant 布尔）；`worker 处理数 = 完成 + 超时 + 失败`。被覆盖丢的 job 明细在 JSON `slow.dropped_jobs`（seq/frame/pts/reason）。
- `源时间覆盖率`：在源时长内按 `slow_interval_s` 取期望 tick（正常 0,1,…,11 共 12 个；burst 0.2s 共 60 个），若存在 completed 慢路 job 的 pts 在 ±interval/2 内则覆盖；覆盖率 = 覆盖 tick/总 tick。
- `union窗口覆盖率`：把每个 completed 慢路 job 视为覆盖 `[pts, pts+interval)`（截到源时长）后取并集 / 源时长。`最大间隔` = completed pts 排序后连同 0、duration 边界的最大 gap。
- `慢路 detect p50/p95` 只统计 completed job 的 5 tile 顺序检测总耗时（含切块拷贝/ultralytics 预处理，不含排队等待）；`排队等待` = worker 开始检测 − 快路提交时间，统计所有 worker 处理过的 job（含 timeout）。慢路只做检测、不做规则/精度评估；框数只是调度/证据，不是准确率。

## 5. 证据链（快路同帧 + 慢路每 job + 时间/帧）

### video_spill_persist — dual_async 慢路 21 个 worker 处理 job（completed 21）

| job seq | frame_idx | pts s | 触发 | 快路同帧框数 | 慢路各 tile 框数 full/TL/TR/BL/BR | raw 框 | union NMS50 | 慢路 detect ms | worker 完成晚于快路结束 | 状态 |
|---:|---:|---:|---|---:|---|---:|---:|---:|---|---|
| 1 | 0 | 0.00 | interval | 0 | 0/0/0/0/0 | 0 | 0 | 279.58 | no | completed |
| 2 | 1 | 0.10 | scene_change | 3 | 3/1/0/0/0 | 4 | 2 | 249.44 | no | completed |
| 3 | 6 | 0.60 | scene_change | 3 | 3/4/0/1/1 | 9 | 4 | 348.52 | no | completed |
| 4 | 10 | 1.00 | interval | 3 | 3/4/0/1/2 | 10 | 3 | 335.70 | no | completed |
| 5 | 20 | 2.00 | interval | 3 | 3/5/2/1/1 | 12 | 4 | 309.96 | no | completed |
| 6 | 25 | 2.50 | scene_change | 2 | 2/3/0/1/1 | 7 | 4 | 308.79 | no | completed |
| 7 | 30 | 3.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 306.09 | no | completed |
| 8 | 35 | 3.50 | scene_change | 2 | 2/1/2/1/1 | 7 | 6 | 328.86 | no | completed |
| 9 | 40 | 4.00 | interval | 3 | 3/1/2/1/0 | 7 | 6 | 381.53 | no | completed |
| 10 | 50 | 5.00 | interval | 2 | 2/1/3/1/1 | 8 | 6 | 330.25 | no | completed |
| 11 | 55 | 5.50 | scene_change | 1 | 1/1/4/1/1 | 8 | 6 | 351.72 | no | completed |
| 12 | 60 | 6.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 319.59 | no | completed |
| 13 | 65 | 6.50 | scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 318.79 | no | completed |
| 14 | 70 | 7.00 | interval | 0 | 0/0/0/0/0 | 0 | 0 | 366.05 | no | completed |
| 15 | 80 | 8.00 | interval | 0 | 0/0/0/0/0 | 0 | 0 | 320.14 | no | completed |
| 16 | 85 | 8.50 | scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 316.62 | no | completed |
| 17 | 90 | 9.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 314.16 | no | completed |
| 18 | 95 | 9.50 | scene_change | 2 | 2/1/1/0/1 | 5 | 5 | 313.83 | no | completed |
| 19 | 100 | 10.00 | interval | 2 | 2/3/0/1/1 | 7 | 5 | 358.39 | no | completed |
| 20 | 110 | 11.00 | interval | 2 | 2/1/0/0/1 | 4 | 3 | 303.82 | no | completed |
| 21 | 115 | 11.50 | scene_change | 2 | 2/2/2/0/0 | 6 | 4 | 317.94 | no | completed |

（完整 worker 起止 wall time、per-tile ms、框 provenance、fast 同帧框都在 JSON；表格只做一览。`worker 完成晚于快路结束` 逐 job 比较 worker finished_wall 与快路最后一帧检测结束 wall；该 run 的汇总数见 `slow.slow_jobs_finished_after_fast_end`。）

### video_ppe_persist — dual_async 慢路 21 个 worker 处理 job（completed 21）

| job seq | frame_idx | pts s | 触发 | 快路同帧框数 | 慢路各 tile 框数 full/TL/TR/BL/BR | raw 框 | union NMS50 | 慢路 detect ms | worker 完成晚于快路结束 | 状态 |
|---:|---:|---:|---|---:|---|---:|---:|---:|---|---|
| 1 | 0 | 0.00 | interval | 0 | 0/0/0/0/0 | 0 | 0 | 305.56 | no | completed |
| 2 | 1 | 0.10 | scene_change | 3 | 3/1/0/0/0 | 4 | 2 | 348.53 | no | completed |
| 3 | 6 | 0.60 | scene_change | 3 | 3/4/0/1/1 | 9 | 4 | 351.74 | no | completed |
| 4 | 10 | 1.00 | interval | 3 | 3/4/0/1/2 | 10 | 3 | 335.26 | no | completed |
| 5 | 20 | 2.00 | interval | 3 | 3/5/2/1/1 | 12 | 4 | 380.07 | no | completed |
| 6 | 25 | 2.50 | scene_change | 2 | 2/3/0/1/1 | 7 | 4 | 349.15 | no | completed |
| 7 | 30 | 3.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 327.74 | no | completed |
| 8 | 35 | 3.50 | scene_change | 15 | 15/11/1/11/9 | 47 | 31 | 360.39 | no | completed |
| 9 | 40 | 4.00 | interval | 16 | 16/11/1/11/9 | 48 | 31 | 326.59 | no | completed |
| 10 | 50 | 5.00 | interval | 16 | 16/12/1/11/9 | 49 | 32 | 326.96 | no | completed |
| 11 | 55 | 5.50 | scene_change | 16 | 16/11/1/11/8 | 47 | 30 | 337.73 | no | completed |
| 12 | 60 | 6.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 344.31 | no | completed |
| 13 | 65 | 6.50 | scene_change | 9 | 9/1/4/2/3 | 19 | 14 | 366.23 | no | completed |
| 14 | 70 | 7.00 | interval | 7 | 7/1/4/4/3 | 19 | 15 | 334.10 | no | completed |
| 15 | 80 | 8.00 | interval | 7 | 7/1/4/3/3 | 18 | 14 | 332.70 | no | completed |
| 16 | 85 | 8.50 | scene_change | 7 | 7/1/4/3/3 | 18 | 14 | 334.62 | no | completed |
| 17 | 90 | 9.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 340.78 | no | completed |
| 18 | 95 | 9.50 | scene_change | 3 | 3/3/2/3/2 | 13 | 9 | 335.42 | no | completed |
| 19 | 100 | 10.00 | interval | 4 | 4/4/2/3/2 | 15 | 10 | 317.34 | no | completed |
| 20 | 110 | 11.00 | interval | 4 | 4/4/2/4/2 | 16 | 10 | 351.19 | no | completed |
| 21 | 115 | 11.50 | scene_change | 4 | 4/4/2/3/2 | 15 | 10 | 324.17 | no | completed |

（完整 worker 起止 wall time、per-tile ms、框 provenance、fast 同帧框都在 JSON；表格只做一览。`worker 完成晚于快路结束` 逐 job 比较 worker finished_wall 与快路最后一帧检测结束 wall；该 run 的汇总数见 `slow.slow_jobs_finished_after_fast_end`。）

### video_food_transient — dual_async 慢路 21 个 worker 处理 job（completed 21）

| job seq | frame_idx | pts s | 触发 | 快路同帧框数 | 慢路各 tile 框数 full/TL/TR/BL/BR | raw 框 | union NMS50 | 慢路 detect ms | worker 完成晚于快路结束 | 状态 |
|---:|---:|---:|---|---:|---|---:|---:|---:|---|---|
| 1 | 0 | 0.00 | interval | 0 | 0/0/0/0/0 | 0 | 0 | 365.08 | no | completed |
| 2 | 1 | 0.10 | scene_change | 1 | 1/1/0/1/3 | 6 | 4 | 354.10 | no | completed |
| 3 | 6 | 0.60 | scene_change | 2 | 2/0/1/3/2 | 8 | 5 | 357.71 | no | completed |
| 4 | 10 | 1.00 | interval | 2 | 2/0/1/2/2 | 7 | 5 | 356.34 | no | completed |
| 5 | 20 | 2.00 | interval | 2 | 2/0/1/2/3 | 8 | 5 | 333.34 | no | completed |
| 6 | 25 | 2.50 | scene_change | 3 | 3/0/1/2/3 | 9 | 5 | 320.62 | no | completed |
| 7 | 30 | 3.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 328.28 | no | completed |
| 8 | 35 | 3.50 | scene_change | 2 | 2/1/2/1/3 | 9 | 6 | 325.66 | no | completed |
| 9 | 40 | 4.00 | interval | 2 | 2/1/2/1/2 | 8 | 6 | 321.13 | no | completed |
| 10 | 50 | 5.00 | interval | 2 | 2/1/2/2/3 | 10 | 7 | 318.81 | no | completed |
| 11 | 55 | 5.50 | scene_change | 2 | 2/1/1/1/3 | 8 | 5 | 318.21 | no | completed |
| 12 | 60 | 6.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 401.65 | no | completed |
| 13 | 65 | 6.50 | scene_change | 2 | 2/2/1/1/1 | 7 | 6 | 339.35 | no | completed |
| 14 | 70 | 7.00 | interval | 2 | 2/2/1/1/1 | 7 | 6 | 328.14 | no | completed |
| 15 | 80 | 8.00 | interval | 3 | 3/2/1/1/1 | 8 | 7 | 321.22 | no | completed |
| 16 | 85 | 8.50 | scene_change | 2 | 2/2/1/2/1 | 8 | 6 | 327.40 | no | completed |
| 17 | 90 | 9.00 | interval+scene_change | 0 | 0/0/0/0/0 | 0 | 0 | 331.74 | no | completed |
| 18 | 95 | 9.50 | scene_change | 1 | 1/0/1/1/2 | 5 | 4 | 342.26 | no | completed |
| 19 | 100 | 10.00 | interval | 1 | 1/0/0/1/2 | 4 | 3 | 328.52 | no | completed |
| 20 | 110 | 11.00 | interval | 1 | 1/0/0/1/3 | 5 | 4 | 330.01 | no | completed |
| 21 | 115 | 11.50 | scene_change | 1 | 1/0/1/1/0 | 3 | 2 | 319.70 | no | completed |

（完整 worker 起止 wall time、per-tile ms、框 provenance、fast 同帧框都在 JSON；表格只做一览。`worker 完成晚于快路结束` 逐 job 比较 worker finished_wall 与快路最后一帧检测结束 wall；该 run 的汇总数见 `slow.slow_jobs_finished_after_fast_end`。）

**证据链样例（video_spill_persist dual_async 的 job seq 2；完整 25+ 字段与全部框见 JSON `slow_evidence`）：**

```json
{
 "job_seq": 2,
 "trigger": {
  "frame_idx": 1,
  "pts_s": 0.1,
  "reason": "scene_change",
  "scene_change_diff": 18.07,
  "submitted_wall": 1797677134.418
 },
 "frame": {
  "frame_idx": 1,
  "pts_s": 0.1,
  "shape_hwc": [
   768,
   1024,
   3
  ],
  "tile_layout": "full + 2x2 crops; overlap=10% of min(H,W); sequential"
 },
 "status": "completed",
 "worker": {
  "pid": 103012,
  "thread_name": "slow-accuracy-worker",
  "slow_detect_ms": 249.44,
  "per_tile_ms": {
   "full": 44.27,
   "tile_r0c0": 55.73,
   "tile_r0c1": 49.75,
   "tile_r1c0": 53.23,
   "tile_r1c1": 46.41
  },
  "tile_status": {
   "full": "done",
   "tile_r0c0": "done",
   "tile_r0c1": "done",
   "tile_r1c0": "done",
   "tile_r1c1": "done"
  }
 },
 "queue": {
  "submitted_seq": 2,
  "superseded_gap_before_this_job": 0,
  "queue_wait_ms": 181.73,
  "worker_frame_copy_ms": 0.26
 },
 "tile_detections": {
  "full": 3,
  "tile_r0c0": 1,
  "tile_r0c1": 0,
  "tile_r1c0": 0,
  "tile_r1c1": 0
 },
 "detections_count_raw": 4,
 "union_nms50_count": 2,
 "boxes_first_3": [
  {
   "class_name": "bottle",
   "confidence": 0.7806,
   "bbox": [
    106.2,
    1.1,
    567.4,
    766.1
   ],
   "provenance": {
    "source_tile": "full",
    "tile_index": 0,
    "tile_origin_xy": [
     0,
     0
    ],
    "tile_size_wh": [
     1024,
     768
    ]
   }
  },
  {
   "class_name": "cup",
   "confidence": 0.5869,
   "bbox": [
    504.5,
    85.5,
    1022.9,
    766.4
   ],
   "provenance": {
    "source_tile": "full",
    "tile_index": 0,
    "tile_origin_xy": [
     0,
     0
    ],
    "tile_size_wh": [
     1024,
     768
    ]
   }
  },
  {
   "class_name": "cup",
   "confidence": 0.2531,
   "bbox": [
    102.5,
    0.0,
    566.9,
    765.8
   ],
   "provenance": {
    "source_tile": "full",
    "tile_index": 0,
    "tile_origin_xy": [
     0,
     0
    ],
    "tile_size_wh": [
     1024,
     768
    ]
   }
  }
 ],
 "fast_same_frame": {
  "frame_idx": 1,
  "pts_s": 0.1,
  "box_count": 3,
  "classes": {
   "cup": 2,
   "bottle": 1
  },
  "boxes_first_3": [
   {
    "class_name": "bottle",
    "confidence": 0.7806,
    "bbox": [
     106.2,
     1.1,
     567.4,
     766.1
    ]
   },
   {
    "class_name": "cup",
    "confidence": 0.5869,
    "bbox": [
     504.5,
     85.5,
     1022.9,
     766.4
    ]
   },
   {
    "class_name": "cup",
    "confidence": 0.2531,
    "bbox": [
     102.5,
     0.0,
     566.9,
     765.8
    ]
   }
  ]
 },
 "fallback": null
}
```

## 6. 隔离/非阻塞证据（实测）

| 视频 | 场景 | slow worker PID | worker 就绪 ms | 快路结束时 worker 仍存活 | 快路结束后完成的慢 job | 快路结束后 join ms | 慢路 shutdown 超时 | 快路提交 memcpy max ms | 槽忙拒 |
|---|---|---:|---:|---|---:|---:|---|---:|---:|
| video_spill_persist | dual_async | 103012 | 2262.8 | true | 0 | 730.4 | false | 0.83 | 0 |
| video_spill_persist | dual_async_burst_stress | 107888 | 2403.4 | true | 1 | 1067.0 | false | 0.98 | 0 |
| video_spill_persist | dual_async_timeout_injection | 109644 | 2540.4 | true | 0 | 802.1 | false | 0.66 | 0 |
| video_ppe_persist | dual_async | 109688 | 2511.9 | true | 0 | 824.0 | false | 0.68 | 0 |
| video_food_transient | dual_async | 104084 | 2608.5 | true | 0 | 739.7 | false | 1.01 | 0 |

- 读法：所有场景 `快路结束时 worker 仍存活`=true，且 `join ms` 是**快路循环结束后**为收尾等待的时间（**未计入** fast FPS）；burst 压力场景有 1 个慢 job 在快路结束后完成，直接说明快路没有等它。普通场景慢 job 因关键帧节奏 1s 且慢路 ~0.32s 在快路结束前已做完，但 worker 仍存活等待 producer_done，fast 循环期间从未 join/wait 慢路（`fast_waits_on_slow=false`）。`快路提交 memcpy max ms` 是快路发布关键帧到共享槽的一次 memcpy+元数据写入耗时（实测 ≤1.01ms）；锁忙时直接跳过不等待（submit_rejected_busy=0）。
- 说明：慢路用的是独立进程（内含专用 worker 线程）+ 低优先级，比“同进程慢线程”更强地避免 GIL 与 torch/OpenMP 线程池共享；调度上让快路 HIGH priority、慢路 BELOW_NORMAL，快路线程就绪时 OS 优先调度快路（同一时刻快路约 10 线程忙 ~45–55ms/100ms，慢路 8 线程在其余核心/时段运行）。本原型也支持 `--fast-cores/--slow-cores` 硬切核，但默认的共享全核+优先级在本次共享负载机器上实测更稳（硬切 16/8 核时慢路易被其它负载饿死，反而拖累快路）。

## 7. 压力/降级验证（burst latest-wins；timeout 注入回退）

### video_spill_persist — dual_async_burst_stress（配置：{"interval_s": 0.2, "scene_threshold": null, "scene_min_gap_s": null, "slow_timeout_s": 2.0}）

- 慢路：触发 60，提交 60，worker 处理 35，completed 35，timeout 0，failed 0，被覆盖丢 25，槽忙拒 0，完成/提交 0.583，源时间覆盖率 58.3%，union 覆盖率 58.3%，最大间隔 0.40s，回退事件 0。
- 快路：处理 120/120、drop 0、10.03 FPS、detect p50 60.83 ms；相对同视频 fast-only 无实质退化判定 = true。
- 被覆盖丢弃明细（seq/frame/pts/reason，前 8 条）：`[{"seq": 4, "frame_idx": 6, "pts_s": 0.6, "reason": "interval", "scene_diff": 20.94}, {"seq": 6, "frame_idx": 10, "pts_s": 1.0, "reason": "interval", "scene_diff": 0.02}, {"seq": 8, "frame_idx": 14, "pts_s": 1.4, "reason": "interval", "scene_diff": 0.19}, {"seq": 10, "frame_idx": 18, "pts_s": 1.8, "reason": "interval", "scene_diff": 0.01}, {"seq": 12, "frame_idx": 22, "pts_s": 2.2, "reason": "interval", "scene_diff": 0.0}, {"seq": 14, "frame_idx": 26, "pts_s": 2.6, "reason": "interval", "scene_diff": 20.51}, {"seq": 17, "frame_idx": 32, "pts_s": 3.2, "reason": "interval", "scene_diff": 13.24}, {"seq": 19, "frame_idx": 36, "pts_s": 3.6, "reason": "interval", "scene_diff": 13.87}]`；全部 25 条见 JSON `slow.dropped_jobs`。

### video_spill_persist — dual_async_timeout_injection（配置：{"interval_s": 1.0, "scene_threshold": 6.0, "scene_min_gap_s": 0.5, "slow_timeout_s": 0.08}）

- 慢路：触发 21，提交 21，worker 处理 21，completed 0，timeout 21，failed 0，被覆盖丢 0，槽忙拒 0，完成/提交 0.000，源时间覆盖率 0.0%，union 覆盖率 0.0%，最大间隔 12.00s，回退事件 21。
- 快路：处理 120/120、drop 0、10.04 FPS、detect p50 53.67 ms；相对同视频 fast-only 无实质退化判定 = true。
- 回退样例：job seq 2，frame 1 / pts 0.1，慢路状态 `timeout`（budget 80.00 ms，实际 133.23 ms，只尝试 2 个 tile）；`fallback.policy=fast_only_same_frame`，回退到快路同帧框数 3。

## 8. 边界与限制

- 原型，不是默认 streaming runtime，也未改默认/benchmark/blind；快路只含真实视频读帧 + COCO-s@640 检测，不含跟踪/规则/gateway/传感器/慢 VLM 等整链，因此其 FPS 不能和此前 r724/r728 整链影子 benchmark 直接对齐；此处不声称复现 9.3FPS/drop~6%。
- 检测器是 COCO-s proxy；本报告不测也不声称 accuracy / recall / precision / 验收；慢路全图+2×2 的框只是调度证据与相对框数，不是检测精度结论。
- 真实视频仅 3 段各 12s/120帧/10fps/1024×768 的项目素材，原生实时节奏由脚本按 PTS 睡眠模拟（不是真实摄像头/网络流，不覆盖 jitter、丢包、backpressure、重连）；单次 run 无重复、无置信区间，同机 24 核共享可能有其他负载（记录了前后 CPU 采样）。
- 快路本机 detect p50 约 40–65ms < 100ms 帧间隔，因此实测 drop 0%、FPS≈10；若换更慢机器/更高帧率/加整链开销，drop 会上升，快路仍由队列 drop-oldest 保实时，但本报告不能保证那种情况下仍≥1FPS。
- 慢路隔离用的是独立 worker 进程（内含专用线程）+ 低优先级（BELOW_NORMAL）；默认与快路共享全部 CPU 核，靠 OS 优先级调度隔离（快路 HIGH），不是硬切核。没有测同进程线程共享 torch 线程池的弱隔离对比，不能从本报告推断线程共享模式也不拖慢快路；高优先级保护只在本机共享负载下实测，不保证跨机器或面对更高优先级外部负载时同样成立。
- 场景变化是 64×48 灰度平均绝对差阈值 6.0（0–255）+ 0.5s 去抖的启发式；在这些视频的大运动段会触发较密关键帧；阈值/去抖是原型参数，未调优、不通用。
- slow timeout 只在 tile 之间检查，不能抢占单个 predict（最坏超预算约一个 tile 的时间）；0.08s 注入场景故意让大多数关键帧回退到快路同帧结果，只验证预算/降级路径，不代表生产配置。
- 慢路 coverage 是调度时间覆盖（tick ±interval/2 / 并集窗口），不是风险事件召回或安全覆盖；未完成/被丢弃关键帧只回退快路，没有 slow 高精度结果。
- fast_only 基线与 dual_async 是同一脚本顺序单次 run；10/8 线程、HIGH/BELOW_NORMAL 优先级、全核共享是本机原型选择，做过少量 30 帧试跑选型（见 limits：16/8、12/8、10/8 等，未做完整跨配置扫描）；共享负载下慢路 detect 明显高于空闲微基准（~250ms），CPU 抖动会带来噪声，判定阈值（FPS≥1、≥90% 基线、丢率 +1pp 内）仅用于原型比较，不是 SLA 或验收。

## 9. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv/Scripts/python.exe scripts/dual_path_async_prototype.py
```

脚本默认只写 `reports/fusion/dual_path_async_prototype.json` 与 `.md`；不改默认/benchmark/blind，不 git commit。

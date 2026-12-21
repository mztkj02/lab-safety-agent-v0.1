# JOB_RUNTIME_r882 · 调度运行层（乱序重排 + 自适应并发 + 实时进度/滞后）

- 日期：2026-12-21（Asia/Shanghai）；作者：`runtime-sched-r882`
- 交付：`src/job_runtime_r882.py`（1677 行）+ `tests/test_job_runtime_r882.py`（38 个测试，1025 行）+ 本报告
- 证据：`reports/fusion/qa/job_runtime_r882_demo.json`、`reports/fusion/qa/job_runtime_r882_integration.json`
- 未 commit；**未改 `app/server.py`、`ui/index.html`**（ux-frontdoor 在改）；未改 r876/r880 任何文件。
- 验证：`.venv\Scripts\python.exe -m pytest tests\test_job_runtime_r882.py -q` → **38 passed in 2.96–3.93s**（最终版连续 6 次复跑 3.05–3.33s；加开发中复跑共 22+ 次 pytest 全绿）。

## 0. 一页结论

1. **任务契约**已落地：`FrameJob{job_id,camera_id,frame_no,t_seconds,image_path}` → worker → `FrameResult{frame_no,ok,risk_types,...}`；序号是唯一排序依据，`t_seconds` 只用于人看的进度/滞后。
2. **重排**：`ReorderBuffer` 只按连续前缀发射；完成顺序 `3,1,2` → 发射 `1,2,3`；重复先到为准；缺口/超时标 `skip` 占位（`missing_at_flush` / `stale_timeout` / 显式 `skip()`）；`window` 超限强制前进并记 `gap_skips/dropped`；`stats() = {emitted, pending, dropped, ...}`。
3. **自适应并发**：`workers_from_bench(p95, target_fps=1.0, safety=1.5, cap=16) = clamp(ceil(p95*target_fps*safety), 1, cap)`；`p95=9.9 → 15`、`p95=1 → 2`。`AdaptivePool` 起始 W0，运行中每隔 `scale_interval_s`（默认 5s）复评：滞后持续涨 / 积压 ≥ 2×workers / 延迟换算的 desired > workers → **+1**（≤cap）；连续 2 轮空闲 → **−1**（≥1）。`max_frames` / `max_cost_usd` 到即停。
4. **进度**：`progress()` 返回任务书要求的 12 个字段 + 扩展观测；`on_progress(snapshot)` 每帧完成回调（可 `progress_interval_s` 节流；回调异常被吞，不影响分析）。
5. **`run_stream_jobs(reader, analyze_fn, workers, ...)`**：reader 可为 `list[FrameJob]` 或 iterator（视频/监控流）；`analyze_fn(job)` 可注入 mock；产出按序 `frames` + `summary` + 最终 `progress`；`JobRuntime.stop()` 可中断（不再收新帧、清未开始队列，已在飞的最多等当前调用返回）。
6. **Demo（fake 0.3s 延迟，零成本）**：40 帧、W=4→8（峰值 8、终值 8）、按序 `0..39`、墙钟 **2.125s**、**18.82 FPS**、40 发射 / 37 ok / 3 mock 失败 / 0 skip / 0 drop；4 次加并发决策（`backlog` → `lag_rising+backlog` → `backlog` → `backlog`）。
7. **零 API 真链路兼容**：`video_analyzer_r876.sample_frames`（真视频 8 帧）→ `jobs_from_frames` → `build_dispatcher_analyze_fn(r880 Dispatcher + _ScriptedBackend)` → `run_stream_jobs`：8/8 ok、3 帧 `spill_or_obstruction`、顺序 `0..7`、`workers_start=4`。**没有发网络请求、没有烧 token**；真实 8 帧模型调用（可选）未做。
8. **未接线上**：与 r881 只读审计一致（`FLOW_GAP_AUDIT_r881.md`：线上单模型直连、`model_dispatcher_r880` 仅被 tests 导入），本模块也不在线上主链；§7 给出不改 `server.py` 的接线草案（GET progress / SSE / stop），由 server owner 落地。

---

## 1. 定位与问题

r876 解决「帧从视频/流里怎么抽、单帧怎么调模型、离线时间线怎么合并」；r880 解决「一帧走哪个后端、失败怎么降级」；r881 审计指出线上仍是单模型直连、`调度=虚`。缺的是**运行层**：

- 并发分析**结果乱序**回来，展示必须按 `frame_no` 有序；一个慢帧不能把后面所有结论卡住（否则用户看到的是「卡住」而不是「落后几秒」）。
- 用户要能看到**实时进度**：处理到哪、队列多深、在飞几个、重试/失败多少、现在展示的是几秒前的画面（`lag_seconds`）、还剩多久（`eta_s`）、当前并发多少（`workers`）。
- 并发数不该拍脑袋：用实测 p95 延迟算起点，运行中按滞后/积压/空闲自适应增减，并用 `max_frames` / `max_cost_usd` 做硬预算。
- 停得下来：`stop()` 中断后返回**已按序发射**的部分结果，不伪造未开始的帧。

本模块只做调度运行时：**不发网络请求、不写报告、不改默认配置**；模型调用、抽帧、报告落盘仍由调用方注入。

## 2. 接口（`src/job_runtime_r882.py`）

### 2.1 `FrameJob`

```python
@dataclass
class FrameJob:
    job_id: str
    camera_id: str
    frame_no: int          # 唯一排序依据；同一路相机内单调递增，非负整数
    t_seconds: float       # 源时间（秒）；只用于进度/滞后/展示
    image_path: Optional[str] = None   # 可为 None / mock://（单测/demo）
    meta: Dict[str, Any] = field(default_factory=dict)
```

- `__post_init__` 校验：`frame_no` 必须是非负 `int`（拒绝 bool）；`t_seconds` 必须有限非负。
- `FrameJob.from_any(raw)`：兼容 mapping（`frame_no/index/frame_index`、`t_seconds/t/timestamp`、`image_path/frame_path/path`）与 `(t,path)` / `(frame_no,t,path)` 元组。
- `jobs_from_frames(frames, camera_id=..., frame_no_offset=0, job_id_prefix=None)`：把 r876 `sample_frames`（`index,t,frame_path`）或 `stream_ingest_r876.grab_frames`（`frame_index,timestamp,path`）的 dict 直接转成 `list[FrameJob]`；`frame_no_offset` 用于接续上一段流。

### 2.2 `FrameResult`

```python
@dataclass
class FrameResult:
    frame_no: int
    ok: bool = True                 # False = 没看清/失败（未知），≠「无风险」
    risk_types: Tuple[str, ...] = ()
    status: str = "ok"              # 可放 yes/partial/no/abstain 等原协议状态
    confidence: float = 0.0
    error: Optional[str] = None
    skipped: bool = False           # True = 缓冲生成的占位（超时/缺帧），未经过模型
    skip_reason: Optional[str] = None
    job_id / camera_id / t_seconds / latency_s / attempts
    extras: Dict[str, Any] = field(default_factory=dict)   # 协议里的其他字段/路由摘要
```

- `FrameResult.from_any(mapping)`：已知字段入 dataclass，未知字段保留在 `extras`。
- `analyze_fn(job)` 的返回值归一化（`_coerce_result`，pool 内统一做）：
  - `FrameResult`；或 mapping（**可不带 `frame_no`**，自动用 job 的；`frame_no` 不一致时以 job 为准并留 `extras.reported_frame_no`）；或 `list/tuple[str]`（直接当 risk_types）；或 `None` → `ok=False, error="analyze_fn 返回 None"`；其他类型 → `ok=False` 并写明。
  - 结果缺 `job_id/camera_id/t_seconds` 时用 job 补齐；`attempts` 取两者较大值。

### 2.3 `ReorderBuffer`

```python
buf = ReorderBuffer(start_frame_no=1, window=64, stale_after_s=5.0, clock=time.monotonic)
buf.push(result) -> list[FrameResult]      # 收结果，返回本次可发射的连续前缀
buf.skip(frame_no, reason="skipped") -> list[FrameResult]
buf.tick(now=None) -> list[FrameResult]    # 等太久的 pending → skip 占位
buf.flush() -> list[FrameResult]           # 流结束：剩余 pending + 缺口一次发射完（幂等）
buf.stats() -> dict
```

`stats()` 键（`emitted/pending/dropped` 是任务书要求的三项，其余是明细）：

| 键 | 含义 |
| --- | --- |
| `emitted` | 真正发射的**非 skip** 结果数（含 `ok=False` 的失败帧） |
| `pending` | 还在缓冲里等缺口的帧数 |
| `dropped` | 被丢弃/跳过的帧数 = `duplicates + stale_skips + gap_skips` |
| `emitted_skips` | 发射的 skip 占位数（超时/缺口占位） |
| `duplicates` | 重复序号（含已发射后迟到的旧序号）——**先到为准** |
| `stale_skips` | `tick()` 超时转 skip 的 pending 数 |
| `gap_skips` | 窗口强制前进 / `flush()` 补的缺口数 |
| `received / next_frame_no / window` | 收到 push 的总次数 / 下一个期望序号 / 窗口大小 |

### 2.4 `workers_from_bench`

```python
workers_from_bench(latency_p95_s, target_fps=1.0, safety=1.5, cap=16, min_workers=1) -> int
# = clamp(ceil(latency_p95_s * target_fps * safety), min_workers, cap)
```

| 输入 | 结果 |
| --- | --- |
| p95=9.9s, 1 FPS, safety=1.5, cap=16 | `ceil(14.85)=15` |
| p95=1.0s, 1 FPS, safety=1.5, cap=16 | `ceil(1.5)=2` |
| p95=0.9s, 2 FPS, safety=1.5 | `ceil(2.7)=3` |
| p95=2.1s, 1 FPS, safety=1.0 | 3 |
| p95=9.9s, cap=12 | 12（cap 夹取） |
| p95=100s, cap=16 | 16 |

非法输入（latency≤0/NaN、target_fps≤0、safety<1、cap<1）抛 `ValueError`（测过 6 种）。

### 2.5 `AdaptivePolicy` 与 `AdaptivePool`

`AdaptivePolicy` 是纯决策（可脱离线程喂数据单测），`AdaptivePool` 是可增删线程的执行池。

```python
policy = AdaptivePolicy(min_workers=1, cap=16, target_fps=1.0, safety=1.5,
                        scale_interval_s=5.0, lag_growth_ratio=1.15,
                        lag_growth_floor_s=0.5, backlog_factor=2.0,
                        idle_rounds=2, latency_alpha=0.3)
policy.observe(now=..., queue_len=..., in_flight=..., workers=...,
               lag_s=..., latency_s=...) -> dict
# {"action": "increase"|"decrease"|"hold", "workers", "target_workers",
#  "reason": "lag_rising+backlog"|"backlog"|"latency_short"|"idle"|"idle_pending"|"steady"|"cap"|"interval",
#  "lag_s", "queue_len", "in_flight", "latency_ema", "desired_workers"}
```

```python
pool = AdaptivePool(analyze_fn, workers=4, min_workers=1, cap=16,
                    target_fps=1.0, safety=1.5, scale_interval_s=5.0,
                    max_retries=1, on_result=None, lag_provider=None,
                    policy=None, clock=time.monotonic, name="r882-pool")
pool.start(); pool.submit(job); pool.drain(timeout=None); pool.stop()  # = close(drain=False)
pool.workers / pool.running_workers / pool.queue_len / pool.in_flight
pool.set_workers(n); pool.stats(); pool.latency_stats(); pool.decisions  # 最近 256 条 scale 决策
```

- `analyze_fn` 抛 `Exception` → 同一帧重试 `max_retries` 次（默认 1，即最多尝试 2 次）；仍失败产出 `ok=False, error="Type: msg", attempts=N`，**不中断**整条流。`KeyboardInterrupt/SystemExit` 不吞。
- `pool.stop()`：清空未开始队列（计入 `dropped`），已在飞的调用跑完即返回；watcher 与 worker 线程都会被 join。
- 缩放节奏：提交 / 每帧完成 / watcher tick（间隔 `scale_interval_s/2`）都会复评，但策略内部按 `scale_interval_s` 限频；每次只 ±1；加到的 `workers` 记入 `decisions` 供 demo/报告/UI 展示。

### 2.6 `JobRuntime` 与 `progress()`

```python
rt = JobRuntime(analyze_fn, workers=4, cap=16, target_fps=1.0, safety=1.5,
                window=64, stale_after_s=5.0, scale_interval_s=5.0, max_retries=1,
                max_frames=None, max_cost_usd=None, cost_per_frame_usd=0.0,
                on_progress=None, progress_interval_s=0.0,
                job_id=None, camera_id="cam-0", clock=time.monotonic)
rt.run(reader, total=None) -> dict
rt.progress() -> dict
rt.stop(reason="stopped")
rt.stopped
```

`run()` 返回：

```text
{engine:"job_runtime_r882", job_id, camera_id,
 frames:[FrameResult.to_dict...]  # 按 frame_no 有序，含 skip 占位；不伪造未开始帧
 summary:{frames,ok,failed,skipped,with_risk,risk_type_counts,
          first/last_frame_no, first/last_t, submitted, processed, retries,
          failed_processing, duplicates, gap_skips, stale_skips, dropped, pending,
          truncated, cost_limit_hit, stopped},
 progress:{...最终快照...}, pool:{...}, buffer:{...},
 workers_start, workers_peak, workers_final, elapsed_s, measured_fps, total,
 stopped, stop_reason, truncated, cost_limit_hit, completed,
 scaling_decisions:[{action,workers,target_workers,reason,...}]}
```

`progress()` 快照字段（**前 12 个是任务书要求**；其余是扩展）：

| 字段 | 口径 |
| --- | --- |
| `job_id` | 本次运行 ID（`run_stream_jobs(job_id=...)` 可指定） |
| `total` | 已知总帧数；iterator reader 且无 `total=` 时为 `None` |
| `processed` | worker 已返回的结果数（`ok` + `failed`；不含缓冲侧生成的 skip 占位） |
| `in_flight` | 正在调用 `analyze_fn` 的帧数 |
| `queue` | 已提交、还没被 worker 取走的帧数 |
| `retries` | 累计重试次数（`sum(attempts-1)`） |
| `failed` | 已返回且 `ok=False` 且非 skip 的帧数 |
| `fps_1min` | **发射**吞吐：最近 `lag_window_s`（60s）内发射的非 skip 帧数 ÷ 窗口长度；窗口最少 1s（防极短运行出现 1e9 天文数） |
| `latest_emitted_t` | 最新发射结果对应的源时间（skip 占位不更新；全 skip 时保持上一个真实值；无则 `None`） |
| `lag_seconds` | **源时间口径**：`max(0, newest_ingested_t − latest_emitted_t)`；无已发射/未摄入时为 0 |
| `eta_s` | `total` 已知时：`(total − processed) ÷ (processed ÷ elapsed)`；`total=None` → `None`；已处理完 → 0.0 |
| `workers` | 当前目标并发（池的 `workers`） |
| `camera_id / emitted / emitted_frame_no / pending / dropped / duplicates` | 观测用 |
| `newest_ingested_t` | 已进入调度器（已 `submit`）的最新帧源时间 |
| `submitted / lag_wall_seconds / workers_peak / elapsed_s / processed_rate` | 观测用 |
| `cost_usd / max_frames / max_cost_usd` | 预算护栏观测；`cost_usd = processed × cost_per_frame_usd`（估算，不是真实账单） |
| `stopped / stop_reason / truncated / cost_limit_hit / buffer` | 结束状态与缓冲明细 |

- `on_progress(snapshot)`：**每个 worker 结果完成时**调用（默认 `progress_interval_s=0`；>0 时按间隔节流）；回调在 worker 线程执行，**必须快**（SSE 请写「latest-wins 槽 + notify/队列」，不要同步写 socket）；异常被 `try/except` 吞掉，不影响分析。
- `progress()` 可在任意线程随时调用（内部只读计数 + 锁快照），不会触发缩放或发射。
- `run()` 只能跑一次；每个 runtime 绑定单路 reader（多相机 = 多个 runtime 实例）。

### 2.7 `run_stream_jobs`

```python
run_stream_jobs(reader, analyze_fn, workers=None, *,
                latency_p95_s=None, target_fps=1.0, safety=1.5,
                cap=16, min_workers=1, window=64, stale_after_s=5.0,
                scale_interval_s=5.0, max_retries=1,
                max_frames=None, max_cost_usd=None, cost_per_frame_usd=0.0,
                on_progress=None, progress_interval_s=0.0,
                job_id=None, camera_id="cam-0", total=None,
                runtime=None) -> dict
```

- `workers=None` 且给了 `latency_p95_s` → 起点用 `workers_from_bench(...)`；否则默认 4。
- reader：`list` → `total=len`；iterator/generator → `total=None`，`eta_s=None`（消费过程中不知道还剩多少）。
- `runtime=` 传已有 `JobRuntime`（调用方留 `stop()` 句柄），此时忽略 `analyze_fn/workers`。
- 逐帧执行时检查 `max_frames` / `max_cost_usd`（成本在下一次提交前判断，最多超发不到 1 帧）；背压：队列深度 > `max(8, cap*4)` 时 feed 循环等待（iterator 不会被一次性抽干）。

### 2.8 适配器

```python
build_dispatcher_analyze_fn(dispatcher, prompt, *, task="vision", extra_risk_types=()) -> analyze_fn
```

- 调 `dispatcher.dispatch_vision(task, image, prompt, expect_json=True)`（r880 `Dispatcher` 的公开方法，返回 `{ok,text,data,model_used,fallback_used,latency_s,...}`）。
- 失败（`ok=False`）→ `FrameResult(ok=False, error=reason)`，**不猜风险**；成功读 `data.predicted_risk_types` 或 `data.risk_types`（`data` 为 None 时尝试 `json.loads(text)`）；`status/confidence` 原样带出；`extras` 保留 `model_used/fallback_used/dispatch_latency_s`。
- 任务没有 `image_path` → 直接 `ok=False`，不调用 dispatcher（测过）。
- 说明：这是「`Dispatcher` → `analyze_fn`」适配；r881 §5 说的 `DispatcherLLM(BaseLLM)` 是给现有 pipeline/LLM 接口用的另一条线，本模块不依赖它。

## 3. 关键语义

### 3.1 重排（`ReorderBuffer._drain`）

- 只发射 `next_frame_no` 开始的**连续前缀**：`pending` 里没有 `next` 就停（`3,1,2`：收 3 不发 → 收 1 发 1 → 收 2 连发 2,3）。
- **重复先到为准**：`frame_no < next_frame_no`、已在 `pending`、已发射过 → `duplicates++ / dropped++`，不替换、不重发。已发射的旧序号迟到同样算 duplicate。
- **缺口不阻塞**：
  - 窗口：`len(pending) > window` → 跳到 `min(pending)`，中间缺的序号计入 `gap_skips/dropped`，然后继续发射连续前缀（例：window=2 时收 5,6,7 → 丢 0..4 五个缺口 → 发 5,6,7）。
  - 超时：`tick(now)` 把在 `pending` 里等待 ≥ `stale_after_s` 的结果换成 `skipped=True, skip_reason="stale_timeout"` 占位；等缺口补上/前缀到达时按序发 skip。`JobRuntime._on_result` 每次有结果到达都会顺带 `tick(now)`（另有 `AdaptivePool` 不感知 tick；无新增独立定时器——见局限）。
  - 显式：`buf.skip(frame_no, reason)` 由上游告知丢帧时用。
  - 流结束：`flush()` 把剩余 pending 及缺口一次发完，缺口 `skip_reason="missing_at_flush"`、`t_seconds=None`（**不编造源时间**）。`stop()` 中断时 **不 flush**（不伪造未开始帧）。
- `emitted` 只数非 skip；时间线总条目 = `emitted + emitted_skips`。`ok=False` 的真实失败帧算 `emitted`（它有 `error`，不是占位）。消费方必须把 `skipped` / `ok=False` 视为「未知」，**不能当无风险**参与时间线延续。
- 迟到结果不会破坏有序性（被当 duplicate 丢弃）；skip 占位保留原 `job_id/camera_id/t_seconds`（`stale_timeout` 来自 pending 原结果）。

### 3.2 lag / eta / fps 口径（最容易被误读的三项）

**lag_seconds = `newest_ingested_t − latest_emitted_t`（源时间，秒）**。

- 例（单 worker，10 帧 t=0..9，1 帧/秒输入）：帧 5 在飞时，已发射到 t=4，已进入调度器最新 t≥8 → `lag_seconds = 8−4 = 4s`（测试断言 `latest_emitted_t==4.0`、`lag_seconds == newest_ingested_t−4`、≥4.0）。
- 1 FPS 输入时它正好是「用户看到的最新结果对应几秒前的画面」。**不含**模型单次延迟（0.3s 时用户看到的仍是 0.3s 前的画面，但 lag 按上面口径算的是排队/乱序落后）；模型延迟的影响体现在 `fps_1min` / `eta_s` / `workers` 上。
- 与 r878 的 `alert_lag` 区别：r878 是「单次延迟 + Erlang-C 排队等待」的**预测**；本模块是**运行时实测**的发射落后。两者都叫 lag，但口径不同，不要混用。
- 辅助：`lag_wall_seconds = now − 上次发射结果时刻`（秒，看是否卡死）；`newest_ingested_t`、`latest_emitted_t` 都给出，便于 UI 自算。
- 没有已发射结果时 `lag_seconds=0`、`latest_emitted_t=None`；没有摄入时同理。

**eta_s**：`(total − processed) / (processed / elapsed)`；`total=None`（iterator）→ `None`；`processed=0` → `None`；`processed==total` → 0.0。用平均处理速率而非近似瞬时速率（避免刚启动抖动）；demo 结束为 0.0；中途 >0（测过）。

**fps_1min**：最近 `lag_window_s=60s` 内**发射**的非 skip 帧数 ÷ `max(1.0, min(60, elapsed))`。是「用户可见时间线推进速度」而非模型调用速度；1 FPS 输入稳定时收敛到 ~1。demo 的 18.82 FPS 是 fake 0.3s 延迟下的 8 并发，不代表真实模型。

### 3.3 自适应策略（`AdaptivePolicy.observe`）

每次 observe 先更新延迟 EMA（`latency_alpha=0.3`，仅用于算 `desired_workers = workers_from_bench(ema, ...)`），然后：

1. **限频**：距上次复评 < `scale_interval_s` → `hold(interval)`（第一轮不受限）。
2. **加**（`workers < cap` 且 `queue_len > 0`），任一成立：
   - `lag_rising`：`lag_s ≥ prev_lag × 1.15` 且 `lag_s ≥ 0.5s`；
   - `backlog`：`queue_len ≥ ceil(2.0 × workers)`；
   - `latency_short`：`desired_workers > workers`（p95/均值? 用 EMA 均值延迟；见下）。
   → `increase`，目标 `min(cap, workers+1)`。
3. **减**（`workers > min_workers`）：`queue_len == 0 且 in_flight < workers` 连续 `idle_rounds=2` 轮 → `decrease`，`max(1, workers−1)`。忙/积压会清零 idle 计数。
4. 其他 → `hold(steady|cap|idle_pending)`。

说明：
- 延迟 EMA 用的是**已完成帧的实测耗时中位数**（pool 传入最近 256 个样本的 p50；`AdaptivePool` 单独用时 `latency_s=median`）。`workers_from_bench` 要求 p95；起点用评测 p95（保守），运行中 `desired_workers` 用在线 p50 更贴近当前工况，避免只因为一次长尾就永久加人。
- **不会因「lag 高」单独减人**，只在完全空闲时减；加人每次 +1、间隔 ≥5s，避免抖动。
- 测试用 `FakeClock`/直接 `now=` 驱动纯策略：lag 0.4→1.0→2.2 连涨 → 2→3→4；空闲 2 轮 → 4→3→…→1 且不再降；cap 时 hold；interval 内 hold。

### 3.4 预算与中断

- `max_frames=4`（reader 10 帧）：`submitted=4, processed=4, frames=[0..3], truncated=True, completed=False`，`total` 仍是 10。
- `max_cost_usd=0.03, cost_per_frame_usd=0.01`（10 帧）：提交到第 3 帧后 `cost_limit_hit=True`，`submitted=3`，`cost_usd=0.03`，`completed=False`。
- `stop("user-clicked-stop")`：`stopped=True, stop_reason="user-clicked-stop", completed=False`；返回 0<len(frames)<20 的有序部分结果，`elapsed_s<3.0`（20 帧 × 0.05s、2 并发；实际等当前在飞调用返回约 0.05s）；`len(frames) == progress.emitted`；已完成但被 gap 卡在 pending 的帧不发射、不伪造。stop 后再次 stop 幂等。
- 失败帧计入 `failed` 并进入时间线（`ok=False`），不计 skip；重试次数进 `retries`。

## 4. 公式与实测依据

`workers_from_bench` 的直觉：稳态吞吐 ≈ `workers / mean_latency`；按 p95 留安全系数 `safety`，要跑到 `target_fps`：

```text
W0 = clamp( ceil( p95_latency_s × target_fps × safety ), 1, cap )
```

**实测输入（只读引用，未重跑）：**

| 来源 | 模型/场景 | 数字 | 对公式的含义 |
| --- | --- | --- | --- |
| r876（`VIDEO_ANALYSIS_r876.md`） | CommandCode DeepSeek V4.1 Flash，24 帧 | **8 并发 → 1.042 FPS**；12 并发 → 1.247 FPS | 8 并发只是刚过 1 FPS → 1 FPS 需要 ≥8 路；长尾余量必须 >1 |
| 同上 | 12 并发，60 帧 | 1.674 FPS（35.8s） | 并发拉高能吃到更高吞吐 |
| 同上 | glm-4v-flash 8 并发 24 帧 | 0.605 FPS | 免费模型不适合做视频主引擎（真实耗时更长） |
| r878（`MODEL_BENCHMARK_r878.md`） | glm-4v-flash 56 帧 | mean 3.507s、p50 2.59s、**p95 7.329s**、max 24.85s；建议并发 6（均值×1×1.5=5.26→6）；1FPS 最低 4；**w=4 实测 1.104 FPS**（54.0s，0 失败） | 均值口径下 4 路可过 1 FPS；但 p95 长尾存在，w=4 的 p95 lag 已饱和 |
| 同上 | w=4 预警滞后 | 中位 3.96s（2.85s 延迟 + 1.11s 排队） | 「延迟本身」与「排队/落后」是两个量；本模块 `lag_seconds` 测的是后者（发射落后） |
| r878 公式对照 | 均值×1.5 取整到常用档位 | 7.33×1.5=11.0 → 11（p95 口径） | 本模块按任务书用 **p95**，比 r878 的均值口径更保守；空闲时自适应会降回来 |

数值例子（与测试一致）：`p95=9.9, 1 FPS, safety=1.5, cap=16 → 15`；`p95=1 → 2`；`p95=7.329 → ceil(10.99)=11`；`p95=2.1, safety=1.0 → 3`。

**为什么不是 `cap=16` 起步**：起点只是「按评测够跑 1 FPS 的最小保守值」，避免一上来 16 路打爆免费配额/成本；积压/滞后上升会 +1 直到 cap（demo 从 4 涨到 8；集成测试 2→4+）。`cap` 默认 16（评测 UI 上限 MAX_WORKERS_UI=16；本机 24 逻辑核）。

## 5. 测试覆盖（38 个，全部 fake、不联网）

命令：`.venv\Scripts\python.exe -m pytest tests\test_job_runtime_r882.py -q` → **38 passed in ~3.1s**（稳定复跑 6 次：3.05 / 3.14 / 3.06 / 3.33 / 3.22 / 3.19s）。

| 分组 | 数量 | 覆盖点（测试名关键词） |
| --- | --- | --- |
| `ReorderBuffer` | 7 | `3,1,2 → 1,2,3`；重复先到为准/已发射旧序号迟到；显式 skip；stale timeout → skip；window 强制前进计数；flush 缺口占位；`stats` 必备键 |
| `workers_from_bench` | 2 | 9.9→15、1→2、cap、safety=1、2FPS 线性；6 种非法输入 |
| `AdaptivePolicy` | 5 | lag 连涨加人；interval 限频；backlog / latency_short；steady/cap 不加；连续空闲减到 1 不再减 |
| `AdaptivePool` | 5 | 12 帧全跑完 + p95；36 帧/0.03s 积压 → peak ≥4；空闲后 6→…下降；抛异常重试 1 次成功/永远失败；stop 丢队列 |
| `JobRuntime` | 15 | 乱序完成仍按序发射（先断言完成顺序确实乱）；window 强制跳过卡帧；`progress()` 12 字段 + lag 口径/eta/每帧回调；stale timeout（runtime 内 `tick`）；run 前 progress 安全；重试/failed 顺序；max_frames；max_cost_usd；stop 中断+幂等；iterator reader/eta=None；analyze_fn 返回 dict/list/None/失败；回调抛异常被吞；progress_interval 节流；W0 由 bench 推导（2 与 15）；端到端 2→≥4 自动涨 |
| 适配器 | 2 | `jobs_from_frames`（sample_frames / grab_frames / 序号偏移 / 不连续序号补 skip）；`build_dispatcher_analyze_fn`（成功/失败/JSON 文本回退/无图不调用） |
| demo | 1 | 12 帧 fake 0.3s：顺序、W 增长、失败计数 |
| 可选真链路 | 1 | r876 真视频抽 8 帧 + r880 `Dispatcher` + `_ScriptedBackend` → 8/8 ok、3 spill、顺序、t、extras |

测试里的时间都是 fake 小延迟（0.005–0.09s；stale 测试 0.03/0.40s），整体 ~3s；`pytest -q --tb=short` 可复跑。

## 6. Demo 与接口兼容

### 6.1 零成本 demo（`demo_job_runtime` / `python -m job_runtime_r882`）

配置：40 帧（`frame_no=0..39, t=0..39`）、fake analyze 延迟 `0.3s × U(0.7,1.3)`（seed=0，乱序完成）、起始 W=4、cap=8、`scale_interval_s=0.25`、`max_retries=0`。
产物：`reports/fusion/qa/job_runtime_r882_demo.json`。

| 指标 | 值 |
| --- | --- |
| 发射顺序 | `0,1,2,…,39`（严格有序） |
| emitted / ok / failed / skipped / dropped | 40 / 37 / 3 / 0 / 0 |
| 失败帧 | 帧 5,22,39（fake 规则 `frame_no % 17 == 5` 模拟超时）；帧 22 失败 → `with_risk=3`（0,11,33，`spill_or_obstruction`） |
| workers | start 4 → peak 8 → final 8 |
| 加并发决策（4 次） | 4→5 `backlog`；5→6 `lag_rising+backlog`；6→7 `backlog`；7→8 `backlog` |
| 墙钟 / measured_fps | 2.125s / **18.8235 FPS**（多轮 2.08–2.13s、18.8–19.3 FPS） |
| `fps_1min` / `lag_seconds` / `eta_s`（终） | 18.8235 / 0.0 / 0.0 |
| 实测延迟 | mean 0.319s、p50 0.329s、p95 0.375s、max 0.39s（= fake 0.3s 抖动） |

> 该 FPS 只证明 fake 0.3s 延迟下 40 帧 8 并发能跑多快；**不是真实模型吞吐**。真实数字看 r876/r878（如 w=8 → 1.04 FPS、w=12 → 1.25–1.67 FPS、glm p95 7.33s → 建议 6 路）。

### 6.2 与 r876/r880 的真链路（零 API）

脚本：`tmp/r882_integration_run.py`（临时脚本）；产物 `reports/fusion/qa/job_runtime_r882_integration.json`；单测 `test_integration_r876_sample_frames_with_r880_dispatcher_adapter`。

- `video_analyzer_r876.sample_frames(data/web_video/video_spill_persist.mp4, fps=1.0, max_frames=8)` → 8 帧（t=0..7，真抽帧写 jpg，约 0.5s）。
- `jobs_from_frames(...)` → 8 个 `FrameJob`（`frame_no 0..7`，`image_path` 为真实抽帧路径）。
- `Dispatcher([_ScriptedBackend(script=8 条 JSON 文本)], policy="api_only", max_attempts=1)` → `build_dispatcher_analyze_fn(dispatcher, "r882 integration prompt", task="video-frame")`。
- `run_stream_jobs(jobs, analyze, workers=4, cap=8, scale_interval_s=10)`：
  - 8/8 ok，`risk_type_counts={"spill_or_obstruction": 3}`（脚本前 3 帧 yes、后 5 帧 no），顺序 `0..7`，t=`0..7`；
  - `model_used=scripted-vlm`、`fallback_used=False`、`status=yes/no` 都进结果；
  - 墙钟 0.004–0.011s（脚本后端 0.02s 是假延迟，无真实阻塞；故 `fps_1min` 触到 1s 窗口下限 = 8.0，`lag=0`、`eta=0`、`workers=4`）。
- 这只验证**接口兼容**（字段、返回结构、归一化、真实抽帧产物），**不是真实模型评测**。可选的真实 8 帧 API 调用未跑（r876/r878 已有真实并发数字；r880 入网还需 registry seed/`DispatcherLLM`，见 r881 §5）。

## 7. 怎么接 server（GET progress / SSE）——本次未改 `app/server.py`

> 现状（r881，2026-12-21 17:35 快照）：`app/server.py` 是 Flask `create_app()` 工厂，线上 `/api/analyze` 走单模型 pipeline，**没有**流式运行层/SSE；`model_dispatcher_r880` 仅 tests 导入。`server.py` 正被 ux-frontdoor 并行修改，本报告不引用行号。下面是给 server owner 的最小接线草案（**只是草案，未落地，未测试**）。

### 7.1 进程内注册表 + 3 个路由

```python
# app/server.py 未来接线草案（未包含在本交付内）
import json, threading, uuid
from flask import Response, jsonify, request
import job_runtime_r882 as jr

_RUNTIME_JOBS = {}   # job_id -> {"runtime", "latest", "cond", "done", "result"}
_JOBS_MAX = 32       # 只保留最近 N 个，避免常驻内存

def _start_stream_job(jobs, analyze_fn, *, workers, cap=16, **runtime_kw):
    job_id = uuid.uuid4().hex[:12]
    slot = {"latest": None, "done": False, "result": None}
    slot["cond"] = threading.Condition()
    def on_progress(snap):                      # worker 线程：只写 latest-wins 槽，不阻塞
        with slot["cond"]:
            slot["latest"] = snap
            slot["cond"].notify_all()
    runtime = jr.JobRuntime(analyze_fn, workers=workers, cap=cap, job_id=job_id,
                            on_progress=on_progress, **runtime_kw)
    slot["runtime"] = runtime
    def runner():
        res = runtime.run(jobs)
        with slot["cond"]:
            slot["latest"] = res["progress"]; slot["result"] = res; slot["done"] = True
            slot["cond"].notify_all()
    _RUNTIME_JOBS[job_id] = slot               # 满了先清最旧的 done
    threading.Thread(target=runner, daemon=True, name=f"r882-{job_id}").start()
    return job_id

@app.get("/api/stream/jobs/<job_id>/progress")           # 轮询兜底
def api_stream_progress(job_id):
    slot = _RUNTIME_JOBS.get(job_id)
    if slot is None:
        return jsonify({"ok": False, "error": "unknown job"}), 404
    return jsonify({"ok": True, "progress": slot["runtime"].progress()})

@app.get("/api/stream/jobs/<job_id>/events")             # SSE
def api_stream_events(job_id):
    slot = _RUNTIME_JOBS.get(job_id)
    if slot is None:
        return jsonify({"ok": False, "error": "unknown job"}), 404
    def gen():
        last = None
        while True:
            with slot["cond"]:
                if slot["latest"] is last and not slot["done"]:
                    slot["cond"].wait(timeout=15.0)      # 唤醒 or 心跳
                snap, done = slot["latest"], slot["done"]
            if snap is not None and snap is not last:
                last = snap
                yield "event: progress\ndata: " + json.dumps(snap, ensure_ascii=False) + "\n\n"
            if done:
                yield "event: done\ndata: " + json.dumps({"job_id": job_id}) + "\n\n"
                return
            yield ": keep-alive\n\n"                     # 每 ≤15s 注释心跳，防代理断开
    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.post("/api/stream/jobs/<job_id>/stop")
def api_stream_stop(job_id):
    slot = _RUNTIME_JOBS.get(job_id)
    if slot is None:
        return jsonify({"ok": False, "error": "unknown job"}), 404
    slot["runtime"].stop("user-stop")
    return jsonify({"ok": True, "job_id": job_id})
```

要点：
- **不要**直接把 `on_progress` 写成 `queue.put` 阻塞或写 socket；它跑在 worker 线程里。用上面的 latest-wins 槽 + `Condition.notify_all()`，SSE 端最多每 15s 一次心跳。
- 浏览器端：`new EventSource('/api/stream/jobs/<id>/events')` 收 `progress`/`done`；`EventSource` 断线自动重连，`progress()` 永远可轮询，二者可互为主备（GET 轮询适合 1–2s 间隔）。
- SSE 是长连接：Flask 开发/threaded 服务器可用；若将来上多 worker/多进程，注册表与 `Condition` 进程内共享不了，需换共享存储 + 轮询版，或固定单进程。
- 安全：沿用 server 已有 Host/Origin 允许列表校验；`job_id` 用随机 hex，不暴露文件路径；`_RUNTIME_JOBS` 必须 TTL/容量上限清理（SSE 断线后 slot 仍占内存）；`/events` 只发快照（无图像/无凭据）。
- 视频上传路径可以这样接（把 r876 抽帧 + r880 dispatcher + 本层串起来；r880 需先在 server 侧构造 `Dispatcher`）：

```python
sampled = va.sample_frames(video_path, fps=1.0, max_frames=min(max_frames, 120))
jobs = jr.jobs_from_frames(sampled["frames"], camera_id=Path(video_path).stem)
analyze = jr.build_dispatcher_analyze_fn(dispatcher, prompt_text, task="video-frame")
workers = jr.workers_from_bench(p95_latency_s, target_fps=1.0, safety=1.5, cap=16)
job_id = _start_stream_job(jobs, analyze, workers=workers, cap=16,
                           max_frames=max_frames, max_cost_usd=max_cost,
                           cost_per_frame_usd=est_cost_per_frame)
# 返回 {"job_id": job_id, "progress_url": f"/api/stream/jobs/{job_id}/progress", ...}
```

- 监控流路径：`stream_ingest_r876.grab_frames` 周期性返回新的 `{"path","timestamp","frame_index"}` → `jobs_from_frames(..., frame_no_offset=已分配序号)` → `runtime._accept` 等价地通过 `JobRuntime` 的 reader 迭代器产出（当前 `run()` 的 reader 需是一个可迭代对象；实时流可用生成器持续 `yield` 新 `FrameJob`，`stop()` 由外部停止生成器/触发 runtime.stop）。当前 `run()` 返回时 flush 剩余缓冲；`stop()` 时不会 flush。
- 当前 **没有** 把本层接进 `/api/analyze`，也没有新增 `/api/stream/*`；这是有意的：本次交付范围是 `src/job_runtime_r882.py` + tests + 报告，不碰 server/ui。

## 8. 局限与边界（诚实清单）

1. **未上线、未真调模型**：模块是离线运行层；线上仍是 r881 描述的单模型直连。真实 8 帧 API run（可选）未跑；§6.2 的集成是 scripted 后端零网络。r880 入网还差 registry seed / `DispatcherLLM`（r881 §5）。
2. **线程模型**：`analyze_fn` 在 Python 线程里跑，适合 HTTP 调模型（IO 等待释放 GIL）；若注入 CPU 密集的本地推理（YOLO/OCR）受 GIL 影响（torch/cv2 通常释放 GIL），需要改用进程池（本层未做）。
3. **`stop()` 不能强杀在飞调用**：只会停止收新帧、清空队列、等当前 `analyze_fn` 返回（`pool.close(timeout=10)`，默认 join）；若单次模型调用挂 60s，stop 也要等它（真正的超时应由 LLM 客户端超时控制）。测试里 0.05s×20 帧、2 并发：stop 后 <3s 返回。
4. **tick 的调用时机**：`stale_after_s` 只在「有结果到达」时顺带检查（`_on_result` → `buffer.tick(now)`），或显式调用 `buf.tick()`；没有独立定时器。极端情况：整个流只剩一个慢帧、之后没有新结果到达 → 要等它自己返回或 `flush()`；`window` 溢出是另一道保险（但需要 pending > window）。报告不声称「到点必跳」。
5. **自适应是启发式**：规则/阈值（1.15 倍、0.5s 地板、2×积压、2 轮空闲、±1/次、5s 间隔）没有在真实监控流上做长时调参；突发流量可能多轮才涨到位（demo 4 次 +1 到 8），瞬时抖动是否误减只做了逻辑测试，未做 soak。`latency_s` 用在线 p50 EMA 算 desired，与起点用 p95 的保守口径不同（有意，避免长尾永久加人）。
6. **口径**：`lag_seconds` 是源时间差（已摄入最新帧 − 已发射最新结果），**不含**模型单次延迟本身，也不是端到端延迟；与 r878 的 `alert_lag`（延迟+排队预测）不同。`fps_1min` 是发射吞吐且窗口最少 1s（短运行会低估/截断）；`eta_s` 用平均处理速率、`total=None` 时为 `None`；`cost_usd` 是 `processed × cost_per_frame_usd` 估算，非真实 token 账单，重试不额外计费。
7. **单路 reader / 单 runtime**：多相机 = 多 runtime（各自窗口/序号/进度）；跨相机不重排、不聚合。`frame_no` 假设同一路内单调整数、可补 skip；若上游序号本身乱序/重复含义不同，需要上游先归一。
8. **丢帧是永久的**：`window` 溢出/`flush` 的缺口只留 skip 占位并记 `dropped`；下游若把 `skipped` 当「无风险」会出错——必须按「未知」处理（`ok=False/skipped=True` 不参与风险时间线延续）。
9. **内存**：`frames`/`_emitted` 全量留在内存（`run()` 返回）；长流（数小时）应分段 `run` 或后续加落盘/流式回调（当前 `on_result` 在 pool 层可挂，但 `JobRuntime` 的 `on_result` 是内部缓冲消费，不对外给单帧回调——只有 `on_progress` 快照）。`_RUNTIME_JOBS` 注册表若照 §7 接线需自己限容。
10. **`run()` 单次使用**；`on_progress` 在 worker 线程执行，慢回调会拖慢该 worker（设计上要求快）；回调用 latest-wins 槽即可。
11. **未做**：断点续跑、多 job 合并、GPU 配额、真实 token 成本核算、与 `/api/analyze` 单图路径的整合。demo 的 18.8 FPS 是 fake 0.3s 延迟，不能当真实吞吐/验收数字。

## 9. 下一步

1. **接 server**（§7）：`POST /api/stream/jobs`（视频上传或流 URL 启动）+ `GET progress` + `GET events`(SSE) + `POST stop`；先视频离线路径，再监控流生成器；`/api/status` 暴露 runtime 是否启用。由 server owner 在 ux-frontdoor 收尾后落地。
2. **真实 8 帧 smoke**：待 r880 Dispatcher 入网/registry seed 后，用 r876 抽 8 帧 + 真模型跑 `run_stream_jobs`，记录实测 `workers` 轨迹、`lag_seconds`、`eta_s`、`fps_1min`（对照 r876/r878 的并发数字校准 `safety` 与缩放阈值）。
3. **长跑 soak**：1 FPS 输入 10–30 分钟（可在 fake 延迟按 r878 分布采样做 dry-run），观察增减抖动、`window`/`stale_after_s` 选择、`dropped` 比例；据此调 `scale_interval_s`、`idle_rounds`、`backlog_factor`。
4. **UI/SSE**：进度条用 `processed/total`、`queue/in_flight`、`workers`；「画面落后 N 秒」用 `lag_seconds`；「约 M 秒后完成」用 `eta_s`；`skipped` 用「未知」样式，不显示成「无风险」。
5. 可选：`JobRuntime` 增加单帧 `on_result` 回调/落盘、多相机聚合、进程池后端。

## 10. 文件与复跑

| 文件 | 说明 |
| --- | --- |
| `src/job_runtime_r882.py` | 模块（`FrameJob/FrameResult/ReorderBuffer/AdaptivePolicy/AdaptivePool/JobRuntime/run_stream_jobs/workers_from_bench/jobs_from_frames/build_dispatcher_analyze_fn/demo_job_runtime`） |
| `tests/test_job_runtime_r882.py` | 38 个测试 |
| `reports/fusion/qa/JOB_RUNTIME_r882.md` | 本报告 |
| `reports/fusion/qa/job_runtime_r882_demo.json` | 40 帧 fake 0.3s demo 的完整指标 |
| `reports/fusion/qa/job_runtime_r882_integration.json` | r876 真抽帧 8 帧 + r880 scripted dispatcher 兼容结果 |
| `tmp/r882_demo_run.py`、`tmp/r882_integration_run.py` | 临时复跑脚本（非交付，可删） |

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
# 单测
.\.venv\Scripts\python.exe -m pytest tests\test_job_runtime_r882.py -q
# demo（零成本，约 2.1s；打印 40 帧/4→8/顺序/FPS 摘要）
$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m job_runtime_r882
# demo JSON / 集成 JSON
.\.venv\Scripts\python.exe tmp\r882_demo_run.py
.\.venv\Scripts\python.exe tmp\r882_integration_run.py
```

关联只读上下文：`VIDEO_ANALYSIS_r876.md`（真模型视频并发数字）、`MODEL_BENCHMARK_r878.md`（p95/建议并发/预警滞后）、`FLOW_GAP_AUDIT_r881.md`（线上未接 dispatcher / 主链缺口）。

# 流式监控运行时架构

## 1. 范围与结论边界

本实现只新增流式编排层，复用现有 `TrackingEngine`（ByteTrack、区域规则、规则内去重）和 `fuse_events`（传感器确定性融合），没有修改现有核心代码。

- 快路径目标：**每个实际进入分析队列的帧**都做 detector → ByteTrack → 区域/规则 → 传感器融合。
- 慢路径：VLM / OCR / 化学相只在首帧、周期关键帧、场景变化、规则候选、smoke/flame 候选或高危传感器候选上触发。
- “≥1 FPS”指快路径持续处理吞吐，不等于摄像头采集 FPS，也不等于 VLM 每秒出结果。延迟口径是 `frame.captured_at → 快路径结果完成`，包含队列等待，使用 `time.perf_counter`。
- 背压时主动丢旧帧，因此“每帧分析”严格说是“每个保留帧分析”；丢帧率必须作为安全指标同时上报。

## 2. 线程与队列

```text
 camera / RTSP / mp4 / frame iterable
                  |
                  v
         reader thread（只解码/读取）
                  |
                  | offer_nowait
                  v
      bounded queue（默认 2 帧，latest-wins）
                  |
                  | 满队列 -> 丢最旧帧，不阻塞 reader
                  v
         fast worker thread
          |-> external detector / YOLO
          |-> ByteTrack + zone rules
          |-> sensor fusion
          |-> event dedup -> single event dispatcher -> event sink
          |
          +-> keyframe/candidate gate
                    |
                    v
       slow ThreadPoolExecutor（默认 2 workers）
        + pending <= max_pending（默认 2）
        + per-task cooldown（默认 10s）
        +-> VLM
        +-> OCR
        +-> chemical phase
```

### 隔离手段

- 读帧与推理解析：reader 只做 `VideoCapture.read()` 和非阻塞入队，detector 再慢也不会堵住读取。
- 快慢隔离：VLM/OCR/化学相在线程池中，慢任务不占用 fast worker。
- 慢任务上限：同时 pending（含运行中）超过 `max_pending` 直接拒绝新任务并计数，避免无界 Executor 队列。
- 内存上限：帧队列有界；事件保留最近 1000 条，慢结果保留最近 100 条，延迟样本有界；去重索引按窗口清理。事件 sink 使用单分发线程，更新与入队在同一事件锁内完成，保证 confirmed/severity 升级通知不乱序；sink 队列深度会上报，生产应监控消费延迟。
- 当前是**线程隔离**，不是进程隔离。多摄像头部署建议每摄像头一个进程，见第 6 节。

## 3. 每帧与按需边界

| 能力 | 频率 | 说明 |
| --- | --- | --- |
| 视频解码 / 帧读取 | 每个源帧 | reader 线程；不等 detector |
| YOLO / 外部 detector | 每个保留帧 | detector 必须由调用方注入；不内置假 detector |
| ByteTrack | 每个 detector 成功帧 | 复用 `TrackingEngine` |
| 区域进入、停留、堵塞、出口、PPE 持续规则 | 每个跟踪帧 | 复用 `configs/tracking.json` |
| 传感器融合 | 每个保留帧 | 有 provider 时调用 `fuse_events`；无 provider 明确 unavailable |
| 事件去重 | 每个新事件/重复观测 | track、detector、fusion、VLM 各自稳定 key + 时间窗 |
| VLM | 关键帧/候选 + cooldown | 可注入完整 pipeline 适配器 |
| OCR | 关键帧/候选 + cooldown | 独立 callable；若 VLM 适配器内部已含 OCR，不重复注入 |
| 化学相 | 关键帧/候选 + cooldown | 独立 callable；同上 |
| 资源统计 | benchmark 采样 | CPU RSS、进程 CPU%、CUDA 可用时 GPU allocated/reserved |

## 4. 降级语义

| 缺失/失败 | 行为 | 是否允许伪造 |
| --- | --- | --- |
| 无 detector | `detector_status=unavailable`，不调用 tracker，不产生 person/smoke/flame | 否 |
| detector 抛错 | 当前帧 `error`，继续后续帧，记录 degradation | 否 |
| ByteTrack 后端缺失 | `tracking_status=unavailable/error`，保留 detector 原始 smoke/flame 候选 | 否 |
| 无传感器 provider | `fusion_status=unavailable`，不把空传感器当“正常” | 否 |
| 传感器 schema 错误 | `fusion_status=error`，不产生融合风险 | 否 |
| 传感器时间超出当前融合窗 | 计入 `stale_sensor_events_ignored`，不把旧报警改写成当前报警 | 否 |
| 无 VLM/OCR/化学相 callable | 对应慢任务 unavailable，快路径继续 | 否 |
| 慢任务抛错 | 记录 task error，快路径继续 | 否 |

smoke/flame 只输出 `candidate`，证据明确写着“detector observed …; not a confirmed fire/smoke assessment”。慢任务 finding 中 `rejected` 被丢弃；`simulated` 只保留审计事件并强制 `severity=uncertain/confidence=0`，且不进入后续传感器融合的强佐证池；NaN 置信度按 0 处理。合成 benchmark 的 color detector 与合成传感器在报告中单独标注，不能作为真实识别精度证据。

## 5. 接入主服务

```python
from streaming import StreamingAnalyzer
from tracking import TrackingEngine


def detector(frame_bgr):
    # 返回 [{"class_name": "person", "bbox": [x1,y1,x2,y2], "confidence": 0.9}, ...]
    ...


def vlm_adapter(frame_bgr, context):
    # SafetyAnalysisPipeline.analyze() 需要图片路径：写临时 JPEG 后调用。
    # timestamp=context["observed_at"]，sensor_events=context["sensor_events"]
    # 返回 AnalysisReport 或 {"findings": [...]}；流式层会提取 findings。
    ...


def sensor_provider(frame):
    # 必须非阻塞、线程安全，事件时间与 frame.observed_at 对齐。
    # 返回 [] 表示“本轮明确无事件”；不要返回 None 冒充传感器故障。
    ...


analyzer = StreamingAnalyzer(
    detector,
    tracker=TrackingEngine(config_path="configs/tracking.json"),
    vlm=vlm_adapter,
    sensor_provider=sensor_provider,
    event_sink=lambda event: event_bus.publish(event),  # 生产环境应入无界/有界消息队列，勿做慢 IO
)
analyzer.start("rtsp://camera/stream")   # 非阻塞；reader/fast/slow 各自隔离
# 服务循环可读取 analyzer.stats()；退出时 analyzer.close()
```

注意：

- `SafetyAnalysisPipeline.analyze()` 内部已经包含 OCR 和化学相分支。使用完整 pipeline 作为 `vlm_adapter` 时，通常不要再单独注入 `ocr`/`chemical_phase`，否则同一关键帧会重复跑。
- 录像文件接入时，用 `observation_start` 把视频相对时间映射到真实 UTC 起始时间，传感器才可能正确做时间关联。
- `event_sink` 在独立单线程 dispatcher 中调用，不阻塞 fast worker；同一事件的重复观测只更新计数，状态/severity 升级会保留原 `event_id` 并再次通知，不会出现旧 medium 晚于新 high 到达。生产环境仍应监控 `event_sink_queue_depth`，避免 sink 长期阻塞导致队列增长。
- `stop()` 可中断 pacing 等待；`close()` 会等待 fast worker 退出后才 reset tracker/关闭慢任务池，并等待事件 dispatcher 排空，避免并发 emit/submit 或通知丢失。若 detector/sink 本身卡死，`close()` 也会等待；生产环境应给 detector/摄像头/sink 设置超时。对某些摄像头驱动，阻塞中的 `capture.read()` 可能要到下次读超时才返回。

## 6. 多摄像头扩展

推荐 **每摄像头一个进程 + 中心事件服务**：

1. 每个进程一个 `StreamingAnalyzer`、一个 tracker 状态机、一个有界帧队列和慢任务池。
2. detector 模型随进程加载，避免多个线程共享非线程安全 GPU 模型；显存按摄像头数线性预算。
3. 若 YOLO 支持批量，可把 detector 抽成独立推理服务，但 tracker 必须按摄像头保留独立状态。
4. 中心服务消费 `event_sink`，按 `camera_id + zone + track_id + risk_type` 做跨进程告警去重和派单。
5. 全局慢路径预算（VLM 并发、每摄像头 cooldown、优先级）应放在中心调度器；高危候选优先于周期关键帧。
6. 监控每路 `analysis_fps`、`drop_rate`、`queue.current/max`、慢任务拒绝数和 degradation；持续低于 1 FPS 或丢帧率过高时告警，而不是静默降级。

## 7. 主要风险

- **丢帧漏检**：latest-wins 用时效换内存/低延迟。快速闪烁事件若落在被丢帧上，快路径看不到；安全场景应同时监控丢帧率，并考虑专用事件 detector 或更高采样链路。
- **真实慢模型未测**：benchmark 的慢任务是显式模拟睡眠；真实 VLM 约 19s、本地 Qwen2.5-VL 3B 约 9.5s 的口径没有在本任务中重新测量。
- **COCO detector 不含 smoke/flame**：项目视频 benchmark 主要验证 person/ByteTrack；真实烟雾/火焰需要专用 detector，合成颜色检测不能证明真实精度。
- **CPU-only**：本机 CUDA 不可用，GPU 内存字段明确为 unavailable；多摄像头 GPU 显存和吞吐未验证。
- **传感器时序**：provider 必须提供带时区时间；录像必须配置 `observation_start`，否则只能报告融合不可用/时间不匹配。
- **事件 sink 队列无界**：单 dispatcher 保证顺序且不阻塞快路径，但若 sink 长期阻塞，内部事件队列会增长；必须监控 `event_sink_queue_depth`，生产环境应接入可背压的外部消息总线并设置 sink 超时。
- **线程而非进程隔离**：当前满足 worker 线程隔离；模型崩溃、显存泄漏的强隔离需要按第 6 节拆进程。

## 8. 复现

```bash
# 单元与相关回归
.venv/Scripts/python.exe -m pytest tests/test_streaming.py tests/test_tracking.py tests/test_video_tracking.py tests/test_sensor_fusion.py -q

# 实时 pacing：真实本地 COCO YOLO + 项目视频 + 合成视频
.venv/Scripts/python.exe scripts/benchmark_streaming.py --realtime --out reports/streaming/benchmark_realtime

# 饱和/背压：尽快解码，观察丢帧
.venv/Scripts/python.exe scripts/benchmark_streaming.py --no-realtime --out reports/streaming/benchmark_saturation
```

benchmark 的 overall pass 不只检查 FPS：还检查 source 无错误、detector/tracker 每帧成功、慢任务调度无错误且全部完成；合成用例额外要求 smoke/flame/gas/temperature/obstruction 真值事件都出现。实测结果与达标判断见 `reports/streaming/RESULTS.md`；原始逐用例指标见 `reports/streaming/benchmark_realtime/summary.json`。

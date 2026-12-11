# 流式监控实测结果

## 结论

**达到 ≥1 FPS 持续快路径分析目标。** 在按视频时间轴实时 pacing 的最终 benchmark 中，三段项目视频为 **9.9–10.1 FPS**，合成视频为 **15.1 FPS**；所有用例的 source、detector、ByteTrack、慢路径调度检查均通过，合成用例的真值事件也全部出现。

这里的 1 FPS 是 detector + ByteTrack + 区域规则 + 传感器融合的快路径吞吐，**不是 VLM 每秒出结果**。真实 VLM/本地 Qwen2.5-VL 的 19s/9.5s 延迟没有在本任务中重新测量；benchmark 的慢任务是显式标注的 40ms 模拟睡眠。

## 测试环境与口径

- 系统：Windows，CPU-only，CUDA 不可用。
- 真实 detector：本地 `D:/XHHinfo/models/yolov8n.pt`（Ultralytics YOLOv8n，COCO 80 类），不下载权重。
- 项目视频：`data/web_video/` 下 3 段，每段 12s / 10 FPS / 120 帧。
- 合成视频：12s / 15 FPS / 180 帧 / 640×480；颜色分割 detector + 合成传感器，仅验证编排与事件链。
- 帧队列：2 帧，latest-wins，满队列丢最旧帧，reader 不等待推理。
- 慢路径：2 workers、pending 上限 4、每任务 cooldown 2s（benchmark 覆盖值；默认配置为 10s）。
- 延迟：`frame.captured_at → 快路径完成`，包含队列等待，使用 `time.perf_counter`；慢路径单独统计。
- FPS：处理帧数 / 快路径运行墙钟时间；实时 pacing 模拟摄像头持续输入。

## 最终实时 benchmark

| 用例 | 处理/源帧 | Analysis FPS | p50 ms | p95 ms | 队列最大 | 丢帧率 | 事件数 | RSS 峰值 MiB | ≥1 FPS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| video_food_transient | 119/120 | 9.972 | 22.31 | 26.72 | 2 | 0.8% | 0 | 515.2 | PASS |
| video_ppe_persist | 120/120 | 10.061 | 22.65 | 26.05 | 1 | 0.0% | 0 | 517.9 | PASS |
| video_spill_persist | 120/120 | 10.053 | 22.07 | 24.18 | 1 | 0.0% | 0 | 519.4 | PASS |
| synthetic_stream | 180/180 | 15.065 | 2.64 | 3.86 | 1 | 0.0% | 7 | 487.9 | PASS |

GPU 内存：**unavailable（CUDA 不可用）**，没有伪造 GPU 指标。CPU 内存为 benchmark 进程 RSS 峰值；原始 JSON 中还包含进程 CPU% 采样。

### 慢路径调度

| 用例 | 调度 | 完成 | 拒绝 | cooldown 跳过 | 慢任务 p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| video_food_transient | 15 | 15 | 0 | 126 | 40.55 |
| video_ppe_persist | 15 | 15 | 0 | 129 | 40.77 |
| video_spill_persist | 15 | 15 | 0 | 129 | 40.58 |
| synthetic_stream | 12 | 12 | 0 | 174 | 40.47 |

慢任务没有阻塞快路径；它们只出现在首帧、周期关键帧、场景变化或候选事件上。

## 事件结果解释

- 三段项目视频事件数为 **0**：这些视频是拼接的静态镜头序列，本 benchmark 只验证真实 YOLO 的持续吞吐与 ByteTrack/规则链路，不把“0 事件”解释成安全或高召回。COCO YOLO 也不含 smoke/flame 类别。
- 合成视频产生 **7 个去重事件**：`smoke_detected`、`gas_exposure`、`flame_detected`、`overheating`、`spill_or_obstruction`×2、`visual_inferred_risk`。
- smoke/flame 事件保持 `candidate`，不会把 detector 观察直接写成已确认火灾；合成传感器高危报警保持 `high + uncertain`，直到有同区同时窗的强视觉佐证。
- 合成颜色 detector 与合成传感器**不是真实识别精度证据**；它们验证的是 detector → ByteTrack → 区域规则 → sensor fusion → 事件去重的完整编排。

## 自动化验证

```text
80 passed
```

命令：

```bash
.venv/Scripts/python.exe -m pytest tests/test_streaming.py tests/test_tracking.py tests/test_video_tracking.py tests/test_sensor_fusion.py -q
```

覆盖：latest-wins 不阻塞读帧、丢帧计数、每帧 detector/ByteTrack/规则/融合、慢路径并发上限与 cooldown、OCR/化学相 findings、事件去重与安全升级、sink 升级通知乱序回归、rejected/simulated/NaN/非法枚举、陈旧传感器（含 Unix 0）、capture-to-result 延迟、关闭时 worker 隔离、自定义配置默认合并、真实 tiny MP4 读取。

## 风险与未验证项

- **真实慢模型未测**：40ms 是模拟任务；真实 VLM 约 19s、本地 Qwen2.5-VL 3B 约 9.5s 需要接入后单独压测。
- **丢帧漏检**：latest-wins 用时效换低延迟；food 视频丢帧 0.8%，快速闪烁事件可能落在丢帧上。生产应监控丢帧率并告警。
- **项目视频事件为 0**：不能据此证明区域规则或真实危险召回；合成用例只证明机制连通。
- **CPU-only**：GPU 吞吐/显存、多摄像头 GPU 竞争未验证。
- **线程隔离而非进程隔离**：detector 卡死时 `close()` 会等待 fast worker；生产应给 detector/摄像头设超时，多摄像头按进程拆分。
- **传感器时序**：provider 必须非阻塞、线程安全、时间带时区；录像需配置 `observation_start`。

## 接入与扩展

见 [ARCHITECTURE.md](ARCHITECTURE.md) 第 5–6 节：主服务非阻塞 `start()`，注入 detector/VLM/sensor provider/event sink；多摄像头推荐每路一个进程、中心事件服务做全局去重与慢任务预算。

## 证据文件

- [benchmark_realtime/summary.json](benchmark_realtime/summary.json)
- [benchmark_realtime/README.md](benchmark_realtime/README.md)
- [benchmark_realtime/video_food_transient.json](benchmark_realtime/video_food_transient.json)
- [benchmark_realtime/video_ppe_persist.json](benchmark_realtime/video_ppe_persist.json)
- [benchmark_realtime/video_spill_persist.json](benchmark_realtime/video_spill_persist.json)
- [benchmark_realtime/synthetic_stream.json](benchmark_realtime/synthetic_stream.json)

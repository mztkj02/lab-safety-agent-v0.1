# 双路异步延长soak（3段×36s循环；r757）

- **定位：原型/影子基准，不是默认runtime、不是精度/验收；CPU-only COCO-s/yolo11s proxy。**
- 方法：将3段真实项目视频各循环3遍成约36s/360帧（同内容，不是新独立数据），用现成 `dual_path_async_prototype.py` 跑 fast_only + dual_async + burst/timeout故障注入；RAM约3.0GB空闲，无并行训练。
- 结果：**8 runs；快路FPS范围 10.011–10.015；全部≥1FPS=True；全部0丢帧=True**。

## 1. 每段双路结果（36s循环；对照12s基线）

| 视频 | 场景 | fast处理/总 | drop | fast FPS | fast p50 | slow提交/完成/超时/失败/覆盖丢 | slow覆盖 | slow p50 |
|---|---|---:|---:|---:|---:|---|---:|---:|
| video_spill_persist_36s | fast_only | 360/360 | 0 | 10.013 | 45.92 | None/None/None/None/None | None | None |
| video_spill_persist_36s | dual_async | 360/360 | 0 | 10.014 | 51.16 | 61/61/0/0/0 | 1.0 | 296.94 |
| video_spill_persist_36s | dual_async_burst_stress | 360/360 | 0 | 10.011 | 54.9 | 180/122/0/0/58 | 0.6778 | 299.09 |
| video_spill_persist_36s | dual_async_timeout_injection | 360/360 | 0 | 10.015 | 47.78 | 61/0/61/0/0 | 0.0 | None |
| video_ppe_persist_36s | fast_only | 360/360 | 0 | 10.015 | 46.08 | None/None/None/None/None | None | None |
| video_ppe_persist_36s | dual_async | 360/360 | 0 | 10.015 | 52.45 | 61/61/0/0/0 | 1.0 | 305.13 |
| video_food_transient_36s | fast_only | 360/360 | 0 | 10.012 | 46.91 | None/None/None/None/None | None | None |
| video_food_transient_36s | dual_async | 360/360 | 0 | 10.015 | 52.61 | 61/61/0/0/0 | 1.0 | 301.84 |

## 2. 12s基线对照

| 视频 | 基线场景 | fast FPS | drop | slow 提交/完成/超时/覆盖丢 | slow覆盖 |
|---|---|---:|---:|---|---:|
| video_spill_persist | dual_async(12s) | 10.038 | 0 | 21/21/0/0 | 1.0 |
| video_ppe_persist | dual_async(12s) | 10.041 | 0 | 21/21/0/0 | 1.0 |
| video_food_transient | dual_async(12s) | 10.036 | 0 | 21/21/0/0 | 1.0 |

## 3. 故障注入/压力

| 视频 | 场景 | fast FPS | fast处理/drop | slow提交/完成/超时/覆盖丢 | slow覆盖 |
|---|---|---:|---|---|---:|
| video_spill_persist_36s | dual_async_burst_stress | 10.011 | 360/0 | 180/122/0/58 | 0.6778 |
| video_spill_persist_36s | dual_async_timeout_injection | 10.015 | 360/0 | 61/0/61/0 | 0.0 |

## 4. 解读与边界
- 延长到3倍时长后，快路仍约10FPS/0丢帧，未见随时间退化；dual_async慢路在正常间隔下提交/完成与覆盖保持；burst压力下latest-wins丢旧任务、覆盖下降但快路不退化；timeout注入时慢路全超时→回退/覆盖0、快路保持。
- 与12s基线一致（细节见JSON）；**但只36s循环、3段同源视频、CPU代理模型；不是24h/真实多路摄像头/生产告警送达/精度验收**。
- 仍缺：真实摄像头RTSP/多路并发、24h稳定性/内存泄漏、检测crash/重启、持久化账本/人审队列、告警送达/值班升级演练、独立mAP/漏报验收。


# V2 ensemble 并行推理延迟小试（10图CPU，模型预加载）

- 同进程 ThreadPool 5模型并行；torch.set_num_threads(4)；conf.25/imgsz640 CPU；10代表性A3图；纯predict不含解码/guard/rules/IO；检测only，非完整流式验收。

| mode | median ms | mean ms | p95 ms | FPS |
|---|---:|---:|---:|---:|
| 顺序(默认线程,上轮) | 856.7 | 902.8 | 934.3 | 1.108 |
| 顺序(4线程) | 893.4 | 899.2 | 978.9 | 1.112 |
| 5模型并行(ThreadPool) | 963.9 | 1152.5 | 1484.5 | 0.868 |

- 实测并行更慢：ThreadPool5模型 mean1152.5ms/p951484.5ms → 0.868FPS，慢于顺序4线程899.2ms→1.112FPS（CPU线程竞争/超订）。此并行配置不救FPS；V2顺序或并行检测only均约1.1FPS无余量，加全链大概率<1FPS → 固定为离线/异步proposal，不可作流式默认/验收。需另测全流式（解码+5检测+guard/gateway/rules+输出）；本轮未测，不能声称≥1FPS。

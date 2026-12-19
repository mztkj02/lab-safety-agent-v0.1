# A3 V2容器proposal ensemble CPU延迟/B 1FPS约束审查（Lead本地，10图）

- 10张代表性A3数值标签图（#01–#10）；ultralytics CPU conf.25/imgsz640；模型预加载后纯predict计时（不含图像解码/guard/gateway/rules/视频IO）；顺序单进程；**非完整流式基准**。

| pipeline | median ms/img | mean ms/img | p95 ms | seq FPS | ≥1FPS? |
|---|---:|---:|---:|---:|---|
| coco_n | 43.4 | 45.6 | 58.7 | 21.943 | YES |
| coco_s | 76.5 | 78.9 | 92.8 | 12.68 | YES |
| coco_m | 176.3 | 180.6 | 205.5 | 5.537 | YES |
| coco_l | 215.8 | 238.5 | 238.3 | 4.192 | YES |
| yw_l | 351.6 | 359.2 | 376.1 | 2.784 | YES |
| pool_V2_seq_total | 856.7 | 902.8 | 934.3 | 1.108 | YES |
| pool_COCO4_seq_total | 507.9 | 543.6 | 566.0 | 1.84 | YES |

- 结论：若V2集合总延迟远超1000ms/图，则它不满足≥1FPS监控流——只能离线/异步proposal或按需复核；流式主线仍须轻量模型。单COCO n/s来看≥1FPS但精度/召回有限；需在精度-延迟间权衡，不把V2当默认/验收。

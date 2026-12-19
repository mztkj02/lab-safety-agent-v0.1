# 切块COCO-s 全图+2×2：batch推理 vs 顺序延迟小试（10图CPU）

- 同模型COCO-s 640；10张代表性A3图；每图full+4 tiles(重叠10%)；顺序=5次predict；batch=list(5图)一次predict；仅检测latency，不含解码/guard/gateway/规则/IO；post-hoc，不是完整流式验收。

| mode | median ms | mean ms | p95 ms | FPS(mean) |
|---|---:|---:|---:|---:|
| 顺序 full+2×2 | 248.5 | 250.5 | 292.9 | 3.99 |
| batch5 full+2×2 | 307.0 | 312.7 | 333.7 | 3.2 |
| full单图 | 54.1 | 54.0 | 68.0 | 18.52 |

- 若batch显著降低mean，可把tiled detector改成batch并复跑全链benchmark；否则保持顺序/离线。

# throughput_v31_paced_long_r833：v3.1 真实协议 1 FPS paced 长流（90 s @ w24 / 60 s @ w32，max_tokens 2600）—— 平均跟上但无余量，且修正「多开 worker」的读法

> 时间：2026-12-21 10:47:28 / 10:48:38 本地（Asia/Shanghai；= 02:47 / 02:48 UTC 周一，**peak 计费档**）。工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。
> 脚本：`bench_v31_e2e_r831.py paced`（r831 起同一把尺），`summarize_paced_r833.py`（统一重算 6 个 paced 轮次）。
> 真实 v3.1 协议 `risk_recall/prompt_v31_blind_only_r816.md`，CommandCode `deepseek/deepseek-v4.1-flash`（latest），`reasoning_effort="off"`，`max_tokens=2600`（r832 验证消除截断），输入 = `data/web_video/` 三段 lab 视频整秒帧（1024×768，JPEG q85），1.0 s 到达间隔，worker 内 JPEG prep 计入。
> **只写本目录、未改主线、未 commit。非准确率/召回验收；不是真实 RTSP 相机、不是多摄、不是长时 SLA。未 claim 达标。**

## 0. 结论先行

1. **长流平均跟得上 1 FPS 到达，但没有余量**：90 帧 / 24 workers：**HTTP 90/90、严格有效 90/90、`finish_reason=stop` 90/90**；流内（到达 10 s → 末帧到达 89 s）完成 **79/79 s = 1.000 FPS**；在飞请求全程 5–9（最大 9，均值 6.22），**积压不增长**。60 帧 / 32 workers：60/60 严格有效，流内 **51/49 s = 1.041 FPS**，在飞最大 8、均值 6.0。**r832 的 max_tokens=2600 在长流里 150/150 全部 stop、无截断。**
2. **延迟和尾部才是问题**：90 帧 w24 延迟均值 **7.61 s**、p50 7.00 s、p95 **14.86 s**、最大 **27.10 s**（idx 83，completion 仅 671 tokens，属服务端长尾）；末帧到达后还要排空 **21.11 s**（含尾有效吞吐 0.817 FPS）。w32 60 帧：均值 6.85 s、p95 11.89 s、max 12.67 s，排空 9.60 s。**「平均吞吐 ≈1 FPS」≠「单帧按时返回」**，告警延迟 2.4–27 s。
3. **修正 r832 的并发建议（重要）**：单摄 1 FPS 到达时，在飞只有 λ×L ≈ 6–9 个（Little 定律）；w24/w32 的 pool 里有 15–23 个 worker 全程闲着（本地队列等待 max 0.3 ms）。**多开 worker 对单摄 1 FPS 到达不增加吞吐**。r832 的 c24/c32 整批 1.689/2.705 FPS 是「同时把 24/32 个请求一次性发出去」的批量容量，不等于单摄 1 FPS -paced 有余量。**推荐：单摄 1 FPS 用 8–16 workers 足够（覆盖在飞 5–9）；要真余量只能减少 VLM 调用/缩短单帧耗时，或对多摄/更高采样率另做 paced 实测。**
4. **口径修正**：r831/r832 用的「中段窗 [10 s, 末帧到达−5 s]」在长流里会切在排空过程中——90 帧这轮该窗读 0.9865 FPS（<1），但 10 s→末帧到达之间实际完成 79/79 s = 1.000 FPS。**本报告以 `in_stream_fps`（10 s → 末帧到达的完成数/秒）为主口径**，同时给 mid5（保守）与 incl_tail（含排空）三个数；下表的 6 轮全部统一重算（`v31_e2e_r833_summary.json`）。
5. **编排仍然通**：90 帧 w24 → `MainpathOrchestrator` routes：human_review_required 38、no_candidate_with_abstention 30、no_candidate 15、auto_candidate 7；**alert candidate 1**（连续 2 帧 auto 触发）、human_review_queue 68；`audit_ok=True`、ledger_len 90、confirmed 0。60 帧 w32 → 23 / 20 / 12 / 5，alert candidate 2，queue 43，audit_ok、ledger 60。`process_frame` 均值 0.475 ms / p95 0.817 ms（w24），0.377 / 0.500 ms（w32）。**注意：ledger 提交仍是排空后批处理（脚本沿 r831 行为），arrival→ledger 数字不可引；这里只报告逐帧 process_frame 成本。**

## 1. 两轮实测（真实 v3.1，max_tokens 2600，1024 px，q85，1.0 s 到达）

| 运行 | 帧数 / workers | HTTP OK / 严格有效 / stop | 首→末到达 | 末帧完成 | 排空尾 s | in_stream FPS（10 s→末到达） | mid5 FPS | incl-tail FPS | 末到达时在飞 | 在飞最大 / 均值 | 队列等待 max s | 延迟 mean / p50 / p95 / max s |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| **90 帧 w24** | 90 / 24 | 90/90 / 90/90 / 90 | 89.0 s | 110.11 s | **21.11** | **1.000**（79/79 s） | 0.9865 | 0.817 | 9 | 9 / 6.22 | 0.0003 | **7.611** / 7.001 / **14.857** / **27.103** |
| **60 帧 w32** | 60 / 32 | 60/60 / 60/60 / 60 | 59.0 s | 68.60 s | 9.60 | **1.041**（51/49 s） | 1.000 | 0.875 | 6 | 8 / 6.00 | 0.0001 | 6.853 / 6.774 / 11.893 / 12.668 |

- tokens：90 帧 w24 prompt 均 3188.9（cached 均 2531.6，79.4%）、completion 均 **726.7**（235–1730）；60 帧 w32 prompt 3189（cached 2560，80.3%）、completion 均 **755.5**（242–1674）。
- 延迟与输出长度仍强相关：黑帧（abstain，completion 约 260–430）2.6–4.5 s 返回；长 JSON 1.2–1.7k tokens 常 9–15 s。**最长尾（idx 83：27.1 s、671 tokens）不是输出长，是服务端波动。**
- 积压（arrived − completed）轨迹（w24，每 5 s）：5→8→8→7→7→9→7→6→7→6→5→7→9→7→8→8→7→6→…末到达 9 → 排空到 0（110.1 s）。**有界 5–9、不单调增长 → 服务速率 ≈ 到达速率 1 FPS。**
- `e2e_vlm_s` = 到达→严格校验完成，与 `latency_s` 几乎相同（即排队/pickup 成本 <0.5 ms；w8 24 帧曾出现 0.54 s 队列等待）。
- Orchestrator 路由（只列分布，不是精度）：w24 90 帧 status：partial 38 / abstain 30 / no 15 / yes 7；w32 60 帧：partial 23 / abstain 20 / no 12 / yes 5。**同素材不同轮次 status 仍在漂（见 r831 §3），不据此谈准确率。**

## 2. 六个 paced 轮次统一口径（max_tokens：r831=2000，r833=2600；全部 1024 px）

| tag | workers | frames | 严格有效 | in_stream FPS | mid5 FPS | incl-tail FPS | 排空尾 s | 在飞 max | 延迟 mean / p95 / max s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| r831_paced_w16 | 16 | 24 | 24/24 | 1.000 | 1.250 | 0.811 | 6.60 | 7 | 5.61 / 9.75 / 10.29 |
| r831_paced_w8 | 8 | 24 | 24/24 | 1.077 | 1.000 | 0.765 | 8.37 | 8 | 6.70 / 12.37 / 14.04 |
| r831_paced60_w16 | 16 | 60 | **59/60**（1 length） | 0.980 | 1.023 | 0.873 | 8.58 | 8 | 6.13 / 9.90 / 14.43 |
| r831_paced60_w8 | 8 | 60 | 60/60 | 0.980 | 1.023 | 0.932 | 5.37 | 9 | 6.00 / 10.00 / 12.16 |
| **r833_paced90_w24** | 24 | 90 | 90/90 | **1.000** | 0.987 | 0.817 | **21.11** | 9 | 7.61 / 14.86 / 27.10 |
| **r833_paced60_w32** | 32 | 60 | 60/60 | **1.041** | 1.000 | 0.875 | 9.60 | 8 | 6.85 / 11.89 / 12.67 |

读法：
- **in_stream FPS 全部落在 0.98–1.08**——系统以约 1 FPS 的服务速率跟上 1 FPS 到达；r831 w16 的 0.980 是因为有 1 帧被截断判失败（那帧进入 fail-closed 人审，不是没回来）。
- **incl-tail 0.77–0.93**：有限流含排空必然 <1（尾帧要在最后到达后再跑完整延迟）；**不是丢帧**。
- **mid5 在 1.0 上下摆动（0.987–1.250）**：它把窗关在末到达前 5 s，若此时积压仍多就读低（90 帧这轮 9 个在飞）；只适合作为保守下界，**不要单用它下「<1 FPS 不达标」的结论，也不要单用 in_stream 说「有富余」**。
- **没有一轮显示稳定余量**：in-stream 最大 1.077，多数 ≈1.00；延迟 p95 9.8–14.9 s、max 到 27 s。若验收要求「每帧 1 s 内」或「持续有 20% 余量」，当前 **未达到**。

## 3. 成本（按实测 usage、r817 价格快照）

- r833 两轮在 **peak 档**（周一 02:47–02:52 UTC，落在工作日 01–04 UTC 窗口；MOAT 会员 peak：输入 $0.12、输出 $0.48、缓存读 $0.0012 / 1M）：每帧 **$0.000431（w24）/ $0.000441（w32）**，1 FPS ≈ **$1.551–1.588/h**；两轮 150 次调用实际约 **$0.06525**（按 off-peak 价折算是 $0.03285，仅用于与 r831/r832 比较）。
- r831/r832 均在 off-peak：每帧 $0.000186–0.000248，1 FPS ≈ $0.67–0.90/h；r832 的 24/7 混合月成本 ≈ $605–739/月/摄 不变。
- **累计（保留数据）**：r831 209 次 / $0.044021（off-peak）；r832 92 次 / $0.018601（off-peak）+ 24 次作废预试 ~$0.0055；r833 150 次 / $0.06525（peak）。合计 451 次 / ≈$0.128（含作废 475 次 / ≈$0.133）。key 未泄漏（只读 env/User env）。

## 4. 修正与方案（r831/r832/r833 合并后的当前建议）

1. **单摄 1 FPS 在线配置**：v3.1 协议、1024 px、`reasoning_effort="off"`、`max_tokens=2600`、**worker 池 8–16 即可**（实测在飞 5–9 覆盖）；24–32 不多赚吞吐，只是闲置（本地 queue wait 近 0）。**撤回 r832「上调到 24–32 换余量」的说法。**
2. **要真正的余量**：方向只有减少每帧成本或降低延迟——(a) 门控：黑帧/近重复不送 VLM（r831 实测 36 帧中 12 黑 + 12 近重复，黑帧 20/20 返回 abstain）→ 每摄 VLM 调用率可从 1.0 降到 ~0.33–0.67 FPS，余量随之上来；**必须用金标验证门控漏报**（尚未做）。(b) 缩短输出（更短协议/输出 schema）能直接降延迟，但属 risk_recall 线，需预注册 + 独立验证；r832 已示压缩/降分辨率不是好杠杆。(c) 长尾处置：超时/慢帧降级或转人审（不自动判安全）；记录 p95/max。
3. **多摄/更高采样率**：r832 的整批 c24/c32 说明服务端能在 24/32 个同时在飞时给 1.69/2.71 FPS 的批量吞吐；但 1 FPS-paced 测到的在飞只有 6–9。要到 2–3 摄 ×1 FPS 的到达率（2–3 FPS），必须另做真实 paced（预计在飞会堆到 20–30，延迟会上升），**本次未测，不能外推**。
4. **编排接线**：`MainpathOrchestrator` 逐帧成本 ≤0.82 ms（p95，w24 90 帧），账本 audit ok；**上线时须改成边到边提交**（本脚本是排空后批处理，只有逐帧成本是可信的）。alert 只是 candidate，confirmed 恒 0。

## 5. 局限

- 只有 2 个新 run（90 帧 89 s、60 帧 59 s），加上 r831 的 4 个短 run；帧来自 3 段拼接式 lab 视频、每段 12 张整秒帧循环使用（含 1/3 纯黑转场）——不是实拍连续场景、没有 RTSP、没有多摄、没有持久化/UI；**不能代表通用视频或长期 SLA**。
- 单 key、单日时段：r833 在 peak 档；延迟波动受服务端影响（本轮遇到 27.1 s 单请求长尾）；无重试。
- 没有人工金标：不评价 v3.1 判定对错、不报召回/漏报；status 在轮次间漂移（同 36 帧、不同轮次 auto 5–7、alert 0–2）。
- mid5 / in_stream / incl-tail 三种口径同时给出，因边界处在飞不同会有差异，已在 §2 说明；引用时请带口径名。
- 成本为按 usage×价格快照计算，不是账单。

## 6. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$py = ".\.venv\Scripts\python.exe"; $d = ".\reports\fusion\resident_optimizer\throughput"
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r833_paced90_w24 --frames 90 --interval 1.0 --workers 24 --max-tokens 2600 --side 1024
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r833_paced60_w32 --frames 60 --interval 1.0 --workers 32 --max-tokens 2600 --side 1024
& $py -X utf8 "$d\summarize_paced_r833.py"    # -> v31_e2e_r833_summary.json/.log（统一重算 6 个 paced 轮）
```

产物（均在本目录）：
- `throughput_v31_paced_long_r833.md`：本报告。
- `summarize_paced_r833.py`、`v31_e2e_r833_summary.json/.log`：六轮统一指标。
- `v31_e2e_r833_paced90_w24.json` / `raw_v31_e2e_r833_paced90_w24.jsonl` / `.log`；`v31_e2e_r833_paced60_w32.json` / `raw_..jsonl` / `.log`：逐帧到达/完成墙钟、usage、校验、route、ledger hash。
- 旧 `v31_e2e_r831_summary.json`（4 个 r831 paced 的 mid-window 汇总）仍保留；以 `v31_e2e_r833_summary.json` 的统一口径为准。

# throughput_v31_gated_r834：门控（黑帧跳过 / 近重复合并）前置到真实 v3.1 协议的 1 FPS paced 90 帧实测

> 时间：2026-12-21 13:48:12 起 90 s（Asia/Shanghai；05:48 UTC 周一，off-peak 档）。工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。
> 脚本：`paced_gated_r834.py`（复用 `bench_v31_e2e_r831.py` 的 load_frames / call_one / 严格校验 / candidates_from_eval，协议、模型、请求形状完全不变）。
> 输入：同 r831–r833 的 3 段 lab 视频整秒帧（1024×768，JPEG q85），90 帧、1.0 s 到达、**16 workers**、`max_tokens=2600`、`reasoning_effort="off"`。
> **只写本目录，未改主线、未 commit。不是准确率/召回验收；门控阈值是在同一批 36 帧上定的（in-sample），未做独立/泛化验证，未 claim 达标。**

## 0. 结论先行

1. **同样 90 帧 1 FPS 到达，加门控后 VLM 调用从 90 次降到 36 次（−60%，0.405 次/s）**：`changed_vlm 30 + audit_vlm 6`；另 27 帧近重复合并到上一 VLM 结果、27 帧纯黑跳过。**36/36 HTTP 200、`stop`、严格有效**（max_tokens 2600，最大 completion 1764）。剩下 16 workers 里同时最多只有 **6** 个请求在飞（均值 3.56），**0 排队**。
2. **门控本身实时**：每帧门控开销 **均值 1.472 ms / p95 2.129 ms / max 8.357 ms**（预算 1000 ms）；90 帧到达调度滞后均值 0.28 ms / max 0.6 ms。
3. **但 VLM 延迟没有变快，反而在这轮更慢**：36 次调用延迟均值 **10.09 s**（p50 10.88 / p95 13.55 / max 17.12）；被 VLM 真正回答的「变化帧」到达→结果 **均值 10.50 s / p95 15.09 s / max 17.12 s**。原因：被送审的都是非黑的变化帧，输出更长（completion 均 **953.6**，288–1764；ungated 90 帧为 726.7）。**门控买到的是调用量/成本/并发余量，不是低延迟。**
4. **成本**：off-peak $0.000109 / 每到达帧 → **$0.398/h @1 FPS**（36 次共 $0.009845 / 89 s）；同 90 帧 ungated（r833 w24，off-peak 价折算 $0.781/h）≈ **−49%**。按每 VLM 调用算 $0.000273/次（比 ungated 的 $0.000217 高，因为被送的都是长输出帧）。
5. **编排跑通但发现一个真问题——缓存/合并帧被当成新的防抖证据**：90 帧 ledger 90 条、`audit_ok=True`、confirmed 0；routes = auto_candidate **14** / human 37 / abstain 3 / none 36。`alert_triggered_this_frame` 出现 **7 次**，且 **7 次全部发生在 `neardup_coalesce` 帧上**（连续两帧：changed 帧 → 近重复帧直接继承同一结果 → `consecutive_auto_frames=2` 触发）。alert_manager 去重后 alert candidates 6。**同一份 VLM 结果被计成「连续 2 帧」不是 2 次独立观测**；若要上线缓存/合并，`MainpathOrchestrator` 的 debounce 必须只数独立 VLM 结果（缓存命中不计 streak，或要求两次不同请求 ID 的 auto），否则告警数会被缓存放大。此问题留给 evidence/fp-gate/flow 线裁决，本轮只记录、不改主线。
6. **结论边界**：门控把 VLM 负载从 1.0 次/s 降到 0.405 次/s、同 offered 1 FPS 下在飞峰值 6、无排队，**这是「用 CPU 门控换 VLM 余量」的第一步实测**；但门控是否漏报（跳黑帧是否藏有风险、近重复阈值是否漏病变）未验证；黑帧还可能是**摄像头断线/被遮挡**，应计运维告警而非「安全」。

## 1. 门控规则（逐帧，流式）

对每个到达帧（已在内存的 BGR，1024×768）：
- 全帧灰度均值 **< 8** → `blank_skip`（不调用 VLM，orchestrator 收到 `candidates=[]` → `no_candidate`；**运维侧应把全黑帧当摄像头异常单独计数**）。
- 否则 16×16 灰度与**上一帧**平均绝对差 **< 0.5** 且存在上一 VLM 任务 → `neardup_coalesce`：不加新 API 调用，**共享最近一次 VLM 任务的结果**（通常它还在飞；结果产生时该帧也算完成）。
- 否则 → `changed_vlm`（送 VLM）。
- 定期全帧审计：`--audit-every 10`，帧索引 0,10,…,80 强制送 VLM（若门控本来不送则记为 `audit_vlm`）：本轮 6 次，其中 3 次是黑帧、3 次是近重复帧（索引 20/50/80 为 neardup，0/30/60 为 blank）。
- 模型调用：`call_one` 原样复用（每帧 worker 内 JPEG 重编码约 2 ms 计入；调用不重试，timeout 240 s）。**无任何图像缩放/裁剪。**

## 2. 实测结果（90 帧，1.0 s 到达，16 workers，max_tokens 2600，off-peak）

| 指标 | 值 |
|---|---|
| offered / span | 90 帧 / 89.0 s（实际到达滞后 mean 0.28 ms，max 0.6 ms） |
| 门控决策 | changed_vlm **30**、audit_vlm **6**、neardup_coalesce **27**、blank_skip **27** |
| VLM 调用数 / 调用率 | **36** / **0.4045 次/s**（ungated 同流 90 次 / 1.0 次/s） |
| HTTP OK / stop / 严格有效 | **36/36 / 36/36 / 36/36** |
| VLM 延迟（调用级）mean / p50 / p95 / max | **10.088 / 10.881 / 13.553 / 17.119 s**（min 3.589） |
| changed 帧到达→结果 mean / p95 / max | **10.502 / 15.094 / 17.122 s** |
| 非黑帧（63 帧：30 changed + 6 audit + 27 coalesced）到达→结果 mean / p95 / max | 9.868 / 14.094 / 17.122 s |
| 最后结果相对首到达 | 102.122 s（末帧到达 89.0 s 后**排空 13.122 s**） |
| 门控开销 mean / p95 / max | **1.472 / 2.129 / 8.357 ms** |
| VLM 在飞 max / 运行期均值 | **6** / 3.557（16 workers 中大部分空闲） |
| queue wait mean / max | 0.0 / 0.0 s |
| prep（JPEG）mean / p95 | 0.002 / 0.002 s |
| tokens prompt 均 / cached 均 / completion 均（min–max） | 3182.9 / 2488.9 / **953.6**（288–1764） |
| 成本（off-peak MOAT 价） | 总 **$0.009845**；每到达帧 **$0.000109**；**$0.398/h @1 FPS** |
| Orchestrator routes（90 帧） | auto_candidate **14**、human_review_required **37**、no_candidate_with_abstention **3**、no_candidate **36** |
| human_review_queue / alert_candidate | 40 / **6**（alert_triggered_this_frame 事件 7 次，见 §4） |
| ledger / audit / confirmed | 90 条 / `audit_ok=True` / 0 |
| process_frame 耗时 mean / p95 | 0.381 ms / 0.588 ms |

与同流 ungated（r833 90 帧 w24，off-peak 折算）对比：

| 指标 | ungated w24（r833） | gated w16（r834） |
|---|---:|---:|
| VLM 调用 / 90 帧 | 90（1.0 次/s） | **36（0.405 次/s）** |
| 严格有效 | 90/90 | 36/36 |
| VLM 延迟 mean / p95 / max s | 7.61 / 14.86 / 27.10 | 10.09 / 13.55 / 17.12 |
| 流内完成（10 s→末到达） | 79/79 s = 1.000 FPS | 非黑帧到达→结果 p95 15.09 s；无一项「1 s 内」 |
| 在飞 max | 9 | **6** |
| 排空尾 s | 21.11 | 13.12 |
| 成本 off-peak $/h @1 FPS offered | ~$0.781 | **$0.398** |
| auto_candidate / alert candidates | 7 / 1 | 14 / 6（含缓存放大，见 §4） |

注：gated 的「流内完成率」不适用原来的定义（黑帧不产生 VLM 结果，直接跳过），所以上表不给 gated 一个 FPS 数字；它的关键量是 **VLM 调用率 0.405 次/s、在飞 ≤6、门控 ~1.5 ms/帧**。**若按「每到达帧都在 <10 ms 内被门控分类、非黑帧在 ~10–17 s 内得到 VLM 结果」定义，门控链路在 1 FPS offered 下有余量；但绝不是「1 s 内出结果」。**

## 3. 怎么读：门控换来了什么、没换来什么

- **换来的**：同 1 FPS offered 流量下，VLM 调用 −60%、费用约 −49%、在飞峰值从 9 降到 6（16 workers 富余），可以让同一池子服务更多摄像头/更高采样率（**尚未实测多摄，不能外推数字**）。
- **没换来的**：单帧告警延迟。被送审的变化帧输出更长（均 954 tokens），延迟均值 10.5 s、p95 15.1 s；门控只是不浪费调用在黑帧和重复帧上。
- **样本里为什么能省 60%**：36 帧中 12 帧纯黑（三段 lab 视频 10 fps 拼接，每秒取 1 帧时恰好每 3 帧有 1 张黑转场）+ 12 帧与上一秒只差 0.1–0.2（几乎同图）+ 12 帧变化。**这是这批拼接式视频的结构，不是所有真实监控流都如此**；真实连续画面（轻微移动、灯光变化）可能大部分都判 changed（届时门控省不了多少、延迟问题回到 r833）。阈值（<8、<0.5）只在同一批 36 帧上定过，没做敏感性/跨集验证。
- **未验证**：被跳过的黑帧（均值 0.0，无内容，但可能是镜头断线/遮挡→运维事件）；近重复合并是否会在真实微小变化（如液体缓慢扩散、边缘裂缝出现）时漏掉风险——本素材近重复帧实际是**完全同图**（灰度差 0.1–0.2/255），不等于真实运动。

## 4. ⚠️ 缓存/合并帧被防抖当成新证据（本轮真实副作用）

- 7 次 `alert_triggered_this_frame` 的触发帧（全部 `neardup_coalesce`，streak=2）：i=29（父 i=28，`spill_persist_t05`←t04）、32（←31，t08←t07）、35（←34，t11←t10）、38（←37，`food_transient_t02`←t01）、47（←46，t11←t10）、65（←64，`spill_persist_t05`←t04）、68（←67，t08←t07）。→ alert_manager 去重后 alert candidates **6**。
- 机理：`MainpathOrchestrator` 对同一 `camera::track` 的连续 AUTO 帧计 streak；近重复帧共用前一帧的同一份 VLM 结果，却仍被计为「第 2 帧」，于是 **1 次独立判定就满足 debounce_frames=2**。ungated 同 90 帧只有 1 个 alert candidate。
- **这不是门控的精度收益，是计数漏洞**。上线缓存/合并前需在 orchestrator（evidence-audit/flow 线）加约束：缓存命中帧不计入 debounce streak（或记录 `evidence_independent=false` 并要求 streak 只由不同 request_id 的 AUTO 结果累加）。本轮不改主线，只在本目录报告。

## 5. 局限

- 只 1 个 gated run（90 帧 / 89 s），单 key、单时段（off-peak）、无重试；延迟/输出长度分布与 r833 不同（本轮 completion 均 954 vs 727），不能直接说「门控让延迟变慢/变快」——只能说不快，且门控不改善延迟。
- 门控阈值和素材 in-sample（r831 同一 36 帧）；没有独立集，没有金标，不报召回/漏报；不声称「安全」。
- `neardup_coalesce` 的帧在结果尚未产生时「挂靠」到在飞任务，若父任务失败（HTTP/超时/非严格 JSON），子帧也会共享失败→由 orchestrator 按 invalid 走人审；本轮 36/36 成功未触发该路径。
- 编排仍为排空后批处理提交（沿 r831 行为），只有逐帧 `process_frame` 成本是可信的；arrival→ledger 不可引。
- 黑帧跳过在 orchestrator 里表现为 `no_candidate`（与「看过且无风险」同路由）——**语义上应区分 `gate_skipped_blank` 与真正的 VLM no-risk**，并另发运维事件；这是建议，本轮未改 orchestrator。

## 6. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$py = ".\.venv\Scripts\python.exe"; $d = ".\reports\fusion\resident_optimizer\throughput"
& $py -X utf8 "$d\paced_gated_r834.py" --tag gated_r834_paced90 --frames 90 --interval 1.0 --workers 16 --audit-every 10 --max-tokens 2600
```

产物（均在本目录）：
- `throughput_v31_gated_r834.md`（本报告）、`paced_gated_r834.py`（门控 paced 脚本，复用 r831 的调用/校验函数）。
- `paced_gated_r834_gated_r834_paced90.json`（summary + 90 帧逐帧 `frames_decisions`（亮度/差/决策/共享父任务/到达与结果时刻/延迟）+ `orchestrator_routes` + 每次 VLM 调用记录）、`raw_gated_r834_gated_r834_paced90.jsonl`（36 条 VLM 调用原始记录）、`gated_r834_paced90.log`。
- 本轮用量：**36 次 API 调用 / $0.009845（off-peak）**，36/36 严格有效。保留数据累计（r831–r834）487 次 / ≈$0.138（含 r832 作废预试 ≈$0.143）；key 未泄漏。

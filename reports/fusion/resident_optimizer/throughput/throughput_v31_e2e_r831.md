# throughput_v31_e2e_r831：用真实 v3.1 风险协议重测 —— 短 JSON 的 1 FPS 不能直接代表主路

> 时间：2026-12-21 07:24–07:30（Asia/Shanghai）；工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。
> 本轮只写 `reports/fusion/resident_optimizer/throughput/`，未改主线、未 commit；只调用 CommandCode `deepseek/deepseek-v4.1-flash`（latest）。
> **结论边界：测的是「主路 v3.1 直连 API 请求吞吐 + 真实编排/账本」；不是准确率/召回验收，不是 RTSP 实时流，不是多摄，不是长期 SLA。未 claim 达标。**

## 0. 结论先行

1. **之前 r817 的「8 并发 2.04 FPS、1 FPS paced 稳态 1.0」是用 300 token 短 JSON prompt（约 660 tokens/帧）测的。** 主路真正在用的 v3.1 协议（`risk_recall/prompt_v31_blind_only_r816.md`，5.4k 字符，要求逐类 Stage1/Stage2/每类检查）完全不同量级：**每帧 prompt 3186–3190 tokens + 输出平均 618–793 tokens（最多 2000 被截断）≈ 3.8–4.0k tokens/帧**，是短请求的约 5.8–6.1 倍。
2. **实测真实 v3.1 延迟：单请求均值约 6 s，p95 约 10 s，最大 14.4 s**（不是 2–3 s）。并发 1/4/8/16 的有效 JSON 吞吐分别 **0.141 / 0.554 / 0.812 / 1.525 FPS**；**c8 不够 1 FPS，需要 ≥16 并发。**
3. **1 FPS 到达的 paced 流，8 或 16 workers 都能跟上，但只是「平均吞吐 ≥1」，不是「1 秒内出结果」**：
   - 60 帧、16 workers：HTTP 60/60、严格完整 **59/60**（1 次 `finish_reason=length`，2000 输出被截断）；中段窗 [10 s, 54 s] 完成 **46/44 s = 1.046 FPS**；尾帧排空 8.58 s；延迟均值 6.13 s / p95 9.90 s。
   - 60 帧、8 workers：HTTP 60/60、严格完整 **60/60**；中段窗 **45/44 s = 1.023 FPS**；尾帧排空 5.37 s；延迟均值 6.00 s / p95 10.00 s。
   - 队列等待几乎为 0（16w max 0.3 ms；8w max 142 ms）——**看起来是服务端并发上去了，不是本地排队**；首→末帧含尾完成率只有 0.87–0.93 FPS（有限流的尾部效应）。
4. **真实 `MainpathOrchestrator`（debounce=2、EvidenceLedger）已接上真结果跑通**：每帧 `process_frame` 均值 **0.27–0.46 ms**、p95 0.33–0.99 ms；账本 `audit_ok=True`，60 帧 8w 跑到 auto 6 / human 25 / abstain 20 / no 9、**alert candidate 2 个**（连续 2 帧 auto 触发），confirmed 恒 0。
5. **成本比 r817 贵约 4.3–5.2 倍**：真实 v3.1 约 **$0.00019–0.00023/帧**（off-peak、MOAT 价、含 2560/3188 prompt 前缀缓存），1 FPS ≈ **$0.68–0.83/h**，24/7 混合价 +$5 会员 ≈ **$605–739/月/摄**（全冷缓存 ≈ $1083–1217/月）。r817 短 JSON 是 $0.159/h / ≈$146/月。
6. **门控实测（本地零 API，36 个每秒 1 帧的真视频帧）**：12 帧是全黑转场（亮度 0.0）、12 帧与上一秒几乎相同（diff<0.2）、只有 12 帧是真正变化的画面。解码后判定耗时均值 1.39 ms / p95 1.53 ms。在 paced60_w8 上交叉验证：**20/20 黑帧 VLM 全返回 `abstain`**；把黑帧 + 近重复帧跳过可省 **2/3 的 VLM 调用**（这批素材上）。**但门控漏报代价未测，不能当唯一安全判决器。**
7. **方案**：在线用 **每摄 8–16 并发** + 黑帧/去重门控 + 短 TTL 缓存 + 定期全帧审计；`max_tokens` 从 2000 提或遇到 `finish_reason=length` 必须重试；下一步才是测门控后召回、压缩尺寸对 v3.1 的影响、多摄共享池。

## 1. 方法与口径

- 输入帧：`data/web_video/` 三段真实实验室视频（各 12 s、10 fps、1024×768、120 帧），**按整秒每视频取 12 帧 → 36 帧**；JPEG q85，最长边 ≤1024（原图已是 1024×768，不缩放，仅重新编码）。
- 探针请求内容：`prompt_v31_blind_only_r816.md` 全文 + 每请求尾部追加一句 sample_id/请求号要求（无 gold、无旧预测）。**不做任何改写的 v3.1 协议**。
- 请求：`POST https://api.commandcode.ai/provider/v1/chat/completions`，`model=deepseek/deepseek-v4.1-flash`，`reasoning_effort="off"`，`max_tokens=2000`，带浏览器 UA；key 从环境变量读，不打印不落盘。**无重试、无超时（timeout 240 s），无 429/5xx。**
- 计时：`call_one` 用 `urllib.request.urlopen` 前到读完响应；批量 wall = 从提交前到该档全部完成（线程池并发）。paced 流每帧 worker 内重新做 JPEG 编码（prep 也计入），按 `t_start + i*1.0 s` 到达，**全部 36 个实帧内容都在 uniq 里，60 帧流会循环回开头**（所以 60 帧不是 60 张不同画面）。
- 校验（严格）：能 parse 成 JSON 对象 + `predicted_risk_types` 为四类 core 的子集 + `prediction_status∈{yes,partial,no,abstain}` + `auto_decision_allowed` 为 bool + evidence 非空 str + `per_type_checks` 为 dict + confidence∈[0,1] + sample_id 对 + 内部一致（有类型必须 auto=true 且 yes/partial；no 必须空类型且 auto=true；partial 无类型时必须 auto=false）。**格式合规 ≠ 判断正确；本轮没有人工金标，不报召回率/准确率。**
- 编排：`src/mainpath_orchestrator_r788.py::MainpathOrchestrator(debounce_frames=2)`，真实跑 `process_frame`；`candidates_from_eval` 把 v3.1 输出映射为 candidate（schema 不合法 → status=invalid → 路由人审；空类型 partial/abstain → 对应状态无类型候选）。**重放是按到达顺序整批做的，账本提交发生在本轮流排空之后，所以 paced JSON 里 `e2e_arrival_to_ledger_commit_s` 是批处理假象（含整段等待），不能当端到端延迟引用**；逐帧同步提交成本看 `orchestrator_process_frame_us`（≤1 ms p95），真实上线应边到边提交。
- 报告里的「中段窗」= `summarize_v31_e2e_r831.py` 从原始 JSONL 用 `arrival = finished_wall - e2e_vlm_s` 重算：**只数落在 [到达+10 s, 末帧到达−5 s] 内完成的严格有效帧**，冷启动和尾部排空都排除。paced JSON 里 `summary.steady_window` 用的窗是 [5 s, 末帧到达] 且分子含窗外来完成帧，口径偏松，**以本报告中段窗为准**。
- 价格：沿用 `pricing_moat_r817.json` 的 MOAT 会员 off-peak 单价（输入 $0.06 / 输出 $0.24 / 缓存读 $0.0012 每 1M）。24/7 月成本按 r817 同法：每周 peak 35 h（工作日 01–04、06–10 UTC，2×）+ off-peak 133 h 混合，×730 h + $5 会员折算，**是外推不是账单**。

## 2. 主结果 A：并发 sweep（完整 v3.1 协议，max_tokens=2000）

| 并发 | n | HTTP OK | 严格完整 | 平均延迟 s | p50 s | p95 s | max s | wall s | 有效 JSON FPS | 平均 prompt / completion tokens | cached tokens | $/请求 off-peak |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 1 | 4 | 4/4 | 4/4 | 7.072 | 6.796 | 11.718 | 11.718 | 28.295 | **0.141** | 3186 / 858.5 | 2560 | 0.000247 |
| 4 | 8 | 8/8 | 8/8 | 6.227 | 6.290 | 10.984 | 10.984 | 14.440 | **0.554** | 3186 / 718.0 | 2560 | 0.000213 |
| 8 | 12 | 12/12 | 12/12 | 6.235 | 5.197 | 11.405 | 11.537 | 14.783 | **0.812** | 3188 / 720.6 | 2560 | 0.000214 |
| 16 | 16 | 16/16 | 16/16 | 5.878 | 5.628 | 9.265 | 10.488 | 10.493 | **1.525** | 3189 / 633.8 | 2560 | 0.000193 |

- 40/40 HTTP 200、40/40 `finish_reason=stop`、40/40 严格有效；completion 最小 275、中位 503.5、最大 1618 tokens。
- 与 r817 短 JSON 对比：那时 c1/c2/c4/c8 = 0.448/0.985/1.545/2.042 FPS；**同一并发下完整 v3.1 吞吐只有 r817 的 0.31–0.40 倍**（c1 0.141 vs 0.448，c4 0.554 vs 1.545，c8 0.812 vs 2.042）。
- 本 sweeps 的延迟不随并发线性恶化（c16 反而均值更低），提示单请求延迟主要是生成 token 数 + 服务端波动；小样本 n=4–16，不能当 SLA。

## 3. 主结果 B：1 FPS paced 流 + 真实编排

每轮：到达间隔 1.0 s；worker 内 JPEG prep（均值约 2 ms）+ API + 校验；下标按到达序，同一 `track_id=stream0`、`camera_id=r831_cam0`。

| 运行 | 帧数 / workers | HTTP OK | 严格完整 | 首→末到达 | 含尾排空 | 中段窗完成 | 中段 FPS | 排空尾 s | 延迟 mean / p95 / max s | 队列等待 max s | 有效帧/总排空 FPS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 24 帧 w16 | 24 / 16 | 24/24 | 24/24 | 23.0 s | 29.60 s | 10 / 8.0 s | **1.250** | 6.60 | 5.61 / 9.75 / 10.29 | 0.0002 | 0.810 |
| 24 帧 w8 | 24 / 8 | 24/24 | 24/24 | 23.0 s | 31.37 s | 8 / 8.0 s | **1.000** | 8.37 | 6.70 / 12.37 / 14.04 | 0.543 | 0.764 |
| **60 帧 w16** | 60 / 16 | 60/60 | **59/60** | 59.0 s | 67.58 s | 46 / 44 s | **1.046** | 8.58 | 6.13 / 9.90 / 14.44 | 0.0003 | 0.873 |
| **60 帧 w8** | 60 / 8 | 60/60 | **60/60** | 59.0 s | 64.37 s | 45 / 44 s | **1.023** | 5.37 | 6.00 / 10.00 / 12.16 | 0.142 | 0.932 |

- **唯一一次失败**（60 帧 w16，idx 2 `food_transient_t02`）：HTTP 200、`finish_reason=length`，`completion_tokens=2000`（把 2700 的 `max_tokens` 全花在极长的 JSON 列表上），`content_len=4502` 截断不是完整 JSON，延迟 14.432 s → 严格判失败、路由 fail-closed 为人审。**解法：max_tokens 提高（2600–3000）+ finish_reason=length 必须重试/降级，不能当作有效输出。**
- 在飞数（inflight）：整个流里稳定在 5–8，从不超过 workers 上限；60 帧末帧到达时仍有 6 个在飞 → 尾帧 5–9 s 后完成，所以「含尾 FPS」结构性 <1。
- 8w vs 16w 都刚过 1 FPS（1.02–1.05），余量只有 2–5%；**要留长尾余量建议 16**（本小样本里 16w 均值延迟更低、队列等待近 0），但这仍是单 key 单时段数字。
- **语义波动（只记录不评价对错）**：同一批 36 帧、同协议，w16 与 w8 两轮状态分布不同（如 60 帧 w16：partial 24 / abstain 20 / no 8 / yes 7；w8：partial 25 / abstain 20 / no 9 / yes 6）；auto 候选 7 vs 6、alert candidate 1 vs 2；24 帧 w16 只有 1 个 auto、w8 一个都没有。**吞吐可复现 ≠ 判定稳定。**
- 真实编排结果（paced60）：w16 routes human 25 / abstain 20 / no 8 / auto 7，alert candidate 1（idx 31→32 连续两帧 auto），human_review_queue 45；w8 routes human 25 / abstain 20 / no 9 / auto 6，alert candidate 2（idx 28→29、31→32），human_review_queue 45。两者 `audit_ok=True`、`ledger_len=60`、`confirmed_findings=0`（恒为 0，alert 只是 candidate）。`process_frame` 每帧均值 w16 0.398 ms / p95 0.540 ms，w8 0.459 ms / p95 0.986 ms。
- 这批视频本身是拼接静态镜头，且 **20/60 的请求是纯黑转场帧，VLM 全返回 abstain**；所以这些 auto/alert 数字不代表真实风险召回，也不是告警精度。

## 4. 主结果 C：成本（按本轮实测 usage）

- 每帧 tokens：prompt 3188–3190（其中 **2560 是前缀缓存命中**，占 ~80%；协议前缀可复用，但图像 token 不在缓存里）；completion 均值 618–793（随运行波动）。合计 ~3.8–4.0k tokens/帧。
- 每帧成本（off-peak MOAT）：**$0.000189–0.000231**；1 FPS = **$0.68–0.83/h**。
- 24/7 混合价（工作日 peak 2×，+$5 会员折算）≈ **$605–739/月/摄**（本小样本实测帧的组合；其中 24 帧 w16 因输出短是 $605，其余 $663–739）。
- 假设缓存完全冷（无 2560 前缀命中）：$0.00028–0.00036/帧 → 混合价 ≈ **$1083–1217/月**。
- 对比 r817 短 JSON（每帧 ~660 tokens）：$0.159/h off-peak、$146/月开始（含会员）——**真实主路协议使每帧成本上升约 4.3–5.2 倍**；若每天 3600 帧的 1 FPS 跑满，就是每月几百美元。
- 若门控只把「变化帧」送 VLM（本素材 12/36≈1/3）：按比例约 $0.23–0.28/h → 约 $205–250/月（含会员）；**这是这批素材上的门控比例外推，不是通用承诺，也不含门控漏报代价。**

## 5. 主结果 D：本地门控探针（零 API）

- 36 个整秒帧：**blank（8 位灰度均值 <8）= 12；neardup（16×16 灰度与上一秒平均绝对差 <0.5）= 12；changed = 12**。监测到 12 帧绝对黑（均值 0.0），全部是视频转场。
- 门控成本：解码后（16×16 灰度 + 均值 + 差）均值 **1.387 ms**、p95 1.527 ms、max 4.72 ms；从 mp4 按 `CAP_PROP_POS_FRAMES` seek 读一帧均值 5.8 ms / p95 15.2 ms（CPU OpenCV；实时流用 grab 顺序读更低）。
- 与 paced60_w8 的 60 条真实 VLM 结果交叉：
  - blank：20/20 HTTP 成功、20/20 有效，**VLM 全部返回 abstain**（20/20）；
  - neardup：20/20 有效，partial 10 / no 7 / yes 3；
  - changed：20/20 有效，partial 15 / no 2 / yes 3。
- 读法：跳黑帧几乎无损（VLM 本来也只给 abstain，还进不了 auto）；近重复帧可短 TTL 缓存/合并，但同一画面在不同轮次也可能给出 different 类型（见 §3 语义波动），缓存 TTL 只能 1–2 个采样周期，且必须定期全帧审计 + 候选/事件变化立即失效。
- 近重复只测了像素差 gate，没测 perceptual hash；也未验证「跳过近重复」在真实连续流上的召回代价。**门控不是独立安全判决器。**

## 6. ≥1 FPS 方案（基于本轮实测）

1. **并发池**：每摄 **8–16 个异步 worker**（8 只刚过线、无余量；16 的稳态 1.046 FPS、尾部排空 8.6 s）。多摄共享有界队列 + 每摄配额，防止一摄长尾拖垮其他摄；>16 并发未测。
2. **两阶段门控（先筛后 VLM）**：每帧解码后先在 CPU 上做亮度 + 16×16 灰度差（~1.4 ms）；纯黑帧直接 skip 并记 `skipped_blank`（这批素材 1/3）；近重复帧走短 TTL 缓存（这批素材又 1/3）；只有 changed 帧进 VLM。**门控后剩余帧的到达率下降，同一个池的有效容量随之上升；但每条被 skip 的帧要有审计采样，不能把「没送 VLM」当成「安全」。**
3. **缓存**：内容 hash/dHash + 1–2 个采样周期 TTL；事件/候选/告警状态变化立即失效；连续无变化时每 5 s 至少一次全帧审计。本轮前缀缓存实测稳定命中 2560 tokens（仅 prompt 部分，省 ~80% 输入 token），**缓存不降延迟也不缓存图像语义**。
4. **压缩/裁剪**：本轮为了控制变量保持 1024×768、JPEG q85；v3.1 协议下不同分辨率的延迟/有效 JSON/召回**尚未测**（r817 的 768/512 只适用于短 JSON 且延迟没单调变快）。下一轮再测 768/512 或 ROI 裁剪，且必须用带金标的风险集。
5. **截断与失败**：`max_tokens` 2000 时 60 帧 16w 有 1 次 `finish_reason=length`（completion 2000）；建议 max_tokens 2600–3000，仍 length 则视为失败重试（有界退避），不得把截断文本当有效结果；超时/429/5xx → 人审，不自动判安全。
6. **验收埋点**：分别记 offered / HTTP / strict-valid / committed FPS、queue wait、inflight、oldest age、elapsed p50/p95/max、finish_reason、cached_tokens；以真实连续视频全链路的 `committed strict-valid frames ÷ wall` 验收，不用组件倒数拼。**本报告的 1.02–1.05 FPS 仅为中段窗吞吐测量，不是端到端验收。**

## 7. 局限（与数字一起读）

- 单 key、单时段（07:24–07:30 本地，周日 UTC 晚间，off-peak），无重试，**n 小**（sweep 4/8/12/16；paced 24+24+60+60）。延迟 p95 是经验分位。
- 素材只有 3 段拼接式 lab 视频的 36 张帧（每段 12 张），60 帧轮会重复内容；不是实拍连续流/RTSP，没有多人多摄、没有持久化落盘（ledger 在内存）、没有 UI/通知。
- 编排提交是排空后批处理（见 §1），只有 `process_frame` 的逐帧成本是内联的；真实在线应边到边提交，届时 arrival→ledger 还要加 ~0.3–0.5 ms。
- **没有金标**：不知 v3.1 在这些视频帧上判得对不对；本轮 abstain 很多（20/60），状态/类型在不同轮次波动明显 → 只测「吞吐与格式完整」，不能写成准确率/召回/告警精度；也不代表「所有 1 FPS 都达标」。
- 价格来自 r817 的抓取快照，是公开页而非账单；月成本是混合价外推。
- 门控只在 36 帧离线样本上测了像素统计，未验证跳过近重复帧的召回/漏报；近重复阈值 2.5/0.5 未做敏感性试验。

## 8. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$py = ".\.venv\Scripts\python.exe"
$d  = ".\reports\fusion\resident_optimizer\throughput"

& $py -X utf8 "$d\bench_v31_e2e_r831.py" probe --tag v31_e2e_r831_probe
& $py -X utf8 "$d\bench_v31_e2e_r831.py" sweep --tag v31_e2e_r831_sweep --levels 1,4,8,16 --n 4,8,12,16
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r831_paced_w16    --frames 24 --workers 16
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r831_paced_w8     --frames 24 --workers 8
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r831_paced60_w16  --frames 60 --workers 16
& $py -X utf8 "$d\bench_v31_e2e_r831.py" paced --tag v31_e2e_r831_paced60_w8   --frames 60 --workers 8
& $py -X utf8 "$d\summarize_v31_e2e_r831.py"     # -> v31_e2e_r831_summary.json/.log
& $py -X utf8 "$d\gate_probe_r831.py"             # -> gate_probe_r831.json/.log（零 API）
```

产物（均在本目录）：

- `throughput_v31_e2e_r831.md`：本报告。
- `bench_v31_e2e_r831.py`：测量脚本（probe / sweep / paced + 真实编排重放）；`summarize_v31_e2e_r831.py`：中段窗重算；`gate_probe_r831.py`：本地门控探针。
- `v31_e2e_r831_probe.json`、`raw_v31_e2e_r831_probe.jsonl`、`v31_e2e_r831_probe.log`、`v31_e2e_r831_probe_frames.json`（36 帧清单）。
- `v31_e2e_r831_sweep.json`、`raw_v31_e2e_r831_sweep.jsonl`、`v31_e2e_r831_sweep.log`。
- `v31_e2e_r831_paced_w16.json` / `_w8.json` / `_paced60_w16.json` / `_paced60_w8.json` + 对应 `raw_*.jsonl` 与 `.log`：每帧请求/usage/校验结果/到达与完成墙钟；`orchestrator_routes` 含逐帧 route、streak、hash。
- `v31_e2e_r831_summary.json` / `.log`：四个 paced 的中段窗、在飞数、队列等待、tokens、成本；含与 r817 的对照值。
- `gate_probe_r831.json` / `.log`：36 帧亮度/差/门控耗时 + paced60_w8 交叉表。
- 本轮实际用量：**209 次 API 调用，209/209 HTTP 200，208/209 严格有效，按 r817 快照价共 $0.044021**。

---

**后续（r832，07:45–07:49）**：见同目录 `throughput_v31_compress_r832.md`。同协议下 max_tokens=2600 使 92/92 严格有效（最大 completion 1674，修掉 r831 的 2000 截断）；1024→768→512 无稳定提速（延迟由输出长度主导）、判定的 status 分布随尺寸改变；真正占满档位的整批 c24/c32 = 1.689 / 2.705 FPS（均严格有效），建议在线池 24–32 workers/摄。r831 的 c16=1.525 仍成立但处于临界，且 r832 的单波 12 并发结果低于 1 FPS。

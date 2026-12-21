# throughput_latest_r817：DeepSeek V4.1 Flash (latest) 单摄监控流 ≥1 FPS 复测

> 时间：2026-12-21 01:33–01:52（Asia/Shanghai）；工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`。  
> 范围：CommandCode 直连 API + 真实 lab 图片的带图短请求基准；未改主线源码、未 commit、未写 key。  
> **结论边界：这里的 FPS 是直连 API 的请求吞吐，不是完整监控系统 FPS；本轮没有做检测精度/召回率验收。**

## 0. 结论先行

1. **能，但有条件：必须关掉推理，且并发 ≥4。** 在 `deepseek/deepseek-v4.1-flash`（latest）+ `reasoning_effort="off"` + `max_tokens=300` + 1024 px 下：
   - **4 并发**：4 轮共 50 次（10/10/20/10），有效 JSON 吞吐 **1.48–2.15 FPS**（50/50 严格完整）。
   - **8 并发**：4 轮共 50 次（10/10/20/10），有效 JSON 吞吐 **1.05–3.00 FPS**（48/50 严格完整）；n=20 补充为 **3.00 FPS**，去缓存 n=20 为 **3.13 FPS**。
   - **1/2 并发不够**：c1 平均 **0.415 FPS**（0.38–0.45），c2 平均 **0.816 FPS**（0.65–0.98），两档均未稳定到 1 FPS。
   - 生产建议：**每摄 6–8 个异步 worker**（最低 4），1024 px 全帧短风险 JSON。
2. **关键配置坑：`reasoning_effort` 必须用 `"off"`。** 该 latest 端点只接受 `off|low|medium|high|xhigh|max`，旧的 `"none"` 返回 **HTTP 400**；默认（不传）或 `"low"` 时，max_tokens 300–400 全被 reasoning 吃掉，**content=null、finish_reason=length**。这与 r806 的 4 并发 9.745 s / 0.303 FPS（默认推理、max_tokens=3000）方向一致：默认思考模式不适合在线 1 FPS。
3. **JSON 完整率高，但不是 100% 语义正确。** 全部 **300/300** 请求 HTTP 200、300/300 可解析 JSON、**300/300 `finish_reason=stop`**（无截断；max completion 118 tokens）。严格完整 **297/300 = 99.0%**；风险任务 **287/290 = 98.97%**。3 个失败是：512 c1 1 次自造枚举 `chemical_spill_or_obstruction`，1024 c8 2 次 `evidence=""`（空字符串）。
4. **延迟是秒级，不是“1 秒内”。** 1024 服务延迟均值 **1.75–2.75 s**，中位 1.79–2.56 s；n=20 时 p95 **2.16–2.52 s**；10 次小批次里出现 8.54 s / 12.19 s 长尾，p95 可到 8.5–12.2 s。**≥1 FPS 指吞吐，不是单帧 1 s 内返回**；告警结果通常晚约 2–3 s。
5. **1 FPS paced 流实测能跟上**：30 帧、每 1.0 s 到达、8 workers、1024 px、唯一 nonce（去缓存）：**30/30 HTTP 与严格 JSON 成功**；稳态窗 24/24 = **1.0 FPS**；首帧到末帧完成含尾 **0.975 FPS**（0.9746，尾帧 1.78 s 排空，属结构性低于 1）；queue wait p95 **57 ms**；端到端 p95 **2.71 s**，最大 2.83 s。即：**1 FPS offered load 不积压，但结果是 2–3 s 后到。**
6. **成本（MOAT 60% off，off-peak）**：1024 px、cache-cold、c8 下约 **660 tokens/帧 → 2.375 M tokens/h → $0.159/h** token 费（+ MOAT 年费 $60 ≈ $0.007/h）；把工作日 peak 2× 价算进去，24/7 约 **$140/月** token + $5 会员 ≈ **$146/月/摄**。768 token 约 $102/月、512 token 约 $83/月（另加 $5 会员）。若完全相同画面命中输入缓存，1024 在 off-peak 约 **$0.048/h**、24/7 混合约 **$42/月**，但实时视频帧会变，不能按这个下限做预算。
7. **语义稳定性是独立风险**：同一张图、同一 prompt，默认温度下 260 条风险响应里 **121 条判无风险、53 条 flammable_near_heat、49 条 spill_or_obstruction、19 条 reagent_management**；设 `temperature=0` 的 30 条仍有 10 无风险 / 12 易燃 / 8 泄漏。容器任务 10 次里 8 次 count=2、1 次 count=7、1 次 count=8。**格式合规 ≠ 检测正确/稳定；本轮未做人工金标，因此不报召回率，也不能把“JSON完整 99%”写成“风险判断准确”。**
8. **建议**：在线主路用 latest `reasoning_effort=off`、1024/768、6–8 路有界池；本地变化/YOLO 门控 + 短 TTL 缓存 + 定期全帧审计；突发/长尾时并行降级到 ultrafast 或排队合并；必须接真实视频、检测器、账本后重测端到端 FPS，并用风险金标集验收召回。

## 1. 方法

### 1.1 端点、输入与请求

- 端点：`https://api.commandcode.ai/provider/v1/chat/completions`；模型：`deepseek/deepseek-v4.1-flash`（页面标题 “DeepSeek V4.1 Flash (latest)”，2026-12-14 发布）；带浏览器 UA（Chrome/131）。
- Key：进程 env `COMMANDCODE_API_KEY` 为空时读 Windows User env；未打印、未落盘。
- 输入：**唯一一张真实 lab 图** `data/real_ehs_independent_bbox_pilot_r785/images/extheat_004.jpg`（1280×1707，363,506 B）。最长边 1024/768/512，JPEG quality=85，base64 data URL。1024 编码为 768×1024、117,164 B；768 为 576×768、71,927 B；512 为 384×512、38,234 B。
- 主任务（风险短 JSON，`max_tokens=300`）：
  ```
  You are a laboratory safety reviewer. Inspect this photo and return ONLY one compact JSON object, no markdown, no explanation:
  {"risk": true|false, "types": ["..."], "evidence": "short visible fact"}
  Allowed risk types: reagent_management, packaging_damage, spill_or_obstruction, flammable_near_heat, food_or_drink, container_bulging.
  Include only clearly visible risks; if none are visible use risk=false and types=[]. Do not infer PPE or hidden hazards. Keep evidence under 20 Chinese characters.
  ```
- 辅助任务（容器识别，1024 c8）：返回 `{"containers":[{"kind":...,"label_readable":bool}],"count":n}`，`max_tokens=300`。
- 并发 1/2/4/8；每档每轮 n=10（满足 6–10）；另做：同配置重复 1 轮（1024 c1–c8）、n=20 补充（1024 c4/c8）、去缓存 nonce 轮（1024 c4/c8，768/512 c8）、`temperature=0` 轮（1024 c4/c8）、1 FPS paced 流（30 帧、8 workers）。
- 计时：每请求 `urlopen` 前到响应 body 读完；batch wall 从提交前到该档全部完成；**图像 decode/resize/JPEG/base64 在主 sweep 前预先完成，不计入 FPS**（prep 单独记录）；paced 流中每帧 worker 内重新做 prep，计入端到端。无重试；HTTP timeout=180 s；无 429/5xx/超时。

### 1.2 请求形状探针（为什么必须 `off`）

探针不计入主统计（`probe_ds41_r817.jsonl`、`probe_ds41_r817b.jsonl`）：

| 配置（1024 图，同一 prompt） | HTTP | 延迟 s | finish_reason | content | reasoning tokens | 结果 |
|---|---:|---:|---|---|---|---|
| 默认（不传 reasoning_effort），max_tokens=300 | 200 | 4.401 | length | null | 300 | ✗ 无正文 |
| `reasoning_effort="low"`，300 | 200 | 4.086 | length | null | 300 | ✗ 无正文 |
| `reasoning_effort="none"`，300 | **400** | 0.441 | — | — | — | ✗ 参数非法 |
| `reasoning_effort="off"`，300 | 200 | 1.689 | stop | 77 字符 JSON | 0 | ✓ |
| `off` + `response_format={"type":"json_object"}`，300 | 200 | 1.677 | stop | 70 字符 JSON | 0 | ✓ |
| `off`，200 | 200 | 3.929 | stop | 74 字符 JSON | 0 | ✓ |
| `off`，400 | 200 | 4.395 | stop | 73 字符 JSON | 0 | ✓ |
| 默认，max_tokens=400 | 200 | 13.662 | length | null | 400 | ✗ 无正文 |
| `off` 容器识别，300 | 200 | 1.805 | stop | 126 字符 JSON | 0 | ✓ |

`"none"` 的 400 原文：`Invalid option: expected one of "off"|"low"|"medium"|"high"|"xhigh"|"max"`。  
**落地提醒：若 DSH/项目里仍配 `SAFETY_LLM_REASONING_EFFORT=none`，换成 CommandCode latest 会直接 400；应改为 `off`，并把 max_tokens 设为 300 左右（输出均值仅 26–30 tokens）。** `response_format=json_object` 可用但本轮主 sweep 未依赖它。

### 1.3 统计口径

- **HTTP 成功率** = HTTP 200 数 / 尝试数。
- **严格 JSON 完整** = 能 parse 成 dict + schema 合法（risk 为 bool、types 为允许枚举的 list、evidence 非空 str；或有 count==len(containers)）+ 内部一致（`risk == (len(types)>0)`；`count==len(containers)`）。`finish_reason=stop` 但 evidence 为空也算不完整。
- **HTTP FPS** = HTTP 成功数 / batch wall s；**有效 JSON FPS** = 严格完整 JSON 数 / batch wall s。两者本轮在主 sweep 几乎相等；决策看后者。
- 成本按响应 `usage` 的实际 prompt / cached_tokens / completion 计算；价格见 §4.2 与 `pricing_moat_r817.json`。

## 2. 主结果：1024 px 短风险 JSON

### 2.1 第一轮：1/2/4/8 并发（n=10/档）

| 并发 | HTTP OK | 严格完整 JSON | 平均延迟 s | 中位 s | p95 s | wall s | HTTP FPS | 有效 JSON FPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10/10 | 10/10 | 2.234 | 2.208 | 2.999 | 22.340 | 0.448 | **0.448** |
| 2 | 10/10 | 10/10 | 1.954 | 1.919 | 2.331 | 10.154 | 0.985 | **0.985** |
| 4 | 10/10 | 10/10 | 2.185 | 2.093 | 3.092 | 6.473 | 1.545 | **1.545** |
| 8 | 10/10 | 10/10 | 2.748 | 2.562 | 4.896 | 4.898 | 2.042 | **2.042** |

第一轮 c8 的 wall 4.898 s 由 1 个 4.896 s 长尾决定（10 请求 = 8+2 两波）；c1 的每请求均值 2.234 s 含 1 次 2.999 s 尾。

### 2.2 复测、补充、去缓存与 temperature=0（均 1024 px）

| 批次 | 并发 | n | HTTP OK | 严格完整 | 平均延迟 s | p95 s | 有效 JSON FPS | 备注 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| R2 复测 | 1 | 10 | 10 | 10 | 2.618 | 3.934 | 0.382 | |
| R2 复测 | 2 | 10 | 10 | 10 | 2.960 | 12.190 | 0.647 | 1 个 12.19 s 长尾 |
| R2 复测 | 4 | 10 | 10 | 10 | 2.051 | 2.922 | 1.647 | |
| R2 复测 | 8 | 10 | 10 | 9 | 2.494 | 8.542 | 1.053 | 1 个 8.54 s 长尾；1 条空 evidence |
| 补充 n=20 | 4 | 20 | 20 | 20 | 1.772 | 2.163 | **2.154** | HTTP FPS 2.154 |
| 补充 n=20 | 8 | 20 | 20 | 19 | 2.116 | 2.418 | **2.999** | HTTP FPS 3.157；1 条空 evidence |
| 去缓存 nonce | 4 | 10 | 10 | 10 | 1.944 | 2.971 | 1.828 | 唯一前缀，cached=0 |
| 去缓存 nonce | 8 | 20 | 20 | 20 | 2.139 | 2.516 | **3.130** | 唯一前缀，cached=0 |
| temp=0 | 4 | 10 | 10 | 10 | 2.230 | 2.624 | 1.480 | temperature=0 |
| temp=0 | 8 | 10 | 10 | 10 | 2.610 | 4.065 | 1.611 | temperature=0 |
| temp=0 去缓存 | 8 | 10 | 10 | 10 | 2.426 | 2.995 | 2.375 | temperature=0 + nonce |

**1024 合并（main 与 nonce 分开）：**

| 并发 | 轮次 / 请求数 | 有效 JSON FPS（各轮） | 均值 | 范围 | 严格完整 |
|---:|---|---|---:|---|---:|
| 1 | 2 轮 / 20 | 0.448, 0.382 | 0.415 | 0.38–0.45 | 20/20 |
| 2 | 2 轮 / 20 | 0.985, 0.647 | 0.816 | 0.65–0.98 | 20/20 |
| 4 | 4 轮 / 50（10,10,20,10） | 1.545, 1.647, 2.154, 1.480 | 1.706 | 1.48–2.15 | 50/50 |
| 8 | 4 轮 / 50（10,10,20,10） | 2.042, 1.053, 2.999, 1.611 | 1.926 | 1.05–3.00 | 48/50 |
| 8（去缓存 nonce） | 3 轮 / 40（10,20,10） | 2.904, 3.130, 2.375 | **2.803** | 2.37–3.13 | 40/40 |
| 4（去缓存 nonce） | 1 轮 / 10 | 1.828 | — | — | 10/10 |

读法：**c8 四轮全部 ≥1.05，均值 1.93；c4 四轮全部 ≥1.48，均值 1.71；c2 最高 0.985，不能算稳定 ≥1。** c8 在 R2 出现 8.54 s 长尾 + 空 evidence，拉低到 1.05（HTTP FPS 1.17）；n=20 与去缓存轮各为 3.0/3.1，说明小批次对长尾很敏感。生产上把 4 并发当最低线、6–8 并发当推荐配置，并保留突发余量。

### 2.3 768 / 512 对比（第一轮 n=10/档；去缓存 c8 n=10）

| 最长边 | 编码尺寸 | payload B | prompt tokens（main / nonce） | c1 | c2 | c4 | c8 main | c8 去缓存 | c8 平均延迟 s（main / nonce） | 严格完整（第一轮 main+nonce） |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 1024 | 768×1024 | 117,164 | 622 / 634 | 0.448 | 0.985 | 1.545 | 2.042 | 2.904 | 2.748 / 1.746 | 50/50 |
| 768 | 576×768 | 71,927 | 407 / 419 | 0.425 | 0.905 | 0.931 | 1.463 | 2.836 | 3.535 / 1.946 | 50/50 |
| 512 | 384×512 | 38,234 | 317 / 329 | 0.351 (9/10) | 1.013 | 1.804 | 2.121 | 2.242 | 2.414 / 2.152 | 49/50 |

- 512 c1 的 9/10：第 2 条返回 `{"risk":true,"types":["chemical_spill_or_obstruction"],...}`，finish=stop、可解析，但**自造枚举**不在允许集合内；严格校验判失败。这是本轮唯一一次枚举错误（1/290 风险请求）。
- 512 的 prompt tokens 比 1024 少约 49%，768 少约 35%；但**延迟/吞吐在本样本中并不随尺寸单调变快**（768 c4 0.931、c8 1.463 反而慢于 1024 对应值，与长尾/服务波动混杂）。去缓存 c8 三者 2.24–2.90 FPS 接近。
- **压缩只测了吞吐与 token，没有测风险召回、小字标签/证据可读性**；不能只按 FPS 选 384/512。若需降本，优先拿 768 做带金标的召回对照，再决定是否从 1024 下调。

### 2.4 容器识别辅助任务（1024 px、c8、n=10、去缓存）

| 项 | 结果 |
|---|---|
| HTTP / 严格 JSON 完整 | 10/10 / 10/10 |
| 平均延迟 / p95 | 2.182 s / 3.230 s |
| wall / 有效 JSON FPS | 5.055 s / **1.978** |
| tokens（prompt / completion） | 600.4 / 55.3 |
| 输出一致性 | 8/10 为 `count=2`（beaker + reagent_bottle），1 次 `count=7`、1 次 `count=8`（把背景试管架里的试管也算入） |

结论：识别容器类短 JSON 在 c8 也能 >1 FPS；但“哪些试管算 standalone”定义不清时，计数不稳。上线前需固定“计数范围/最小可见尺寸”的规则。

## 3. 1 FPS paced 流（1.0 s 到达 × 30 帧，8 workers，1024 px，去缓存）

每帧 worker 内重新做 JPEG prep + API + 校验；每帧唯一 nonce 前缀（等价于帧内容变化、缓存冷）。

| 指标 | 值 |
|---|---|
| offered / 尝试 | 1.0 FPS / 30 帧 |
| HTTP OK / 严格 JSON 完整 | 30/30 / 30/30（全部 stop） |
| 首帧→末帧完成 wall | 30.781 s（末帧 29.001 s 到达，1.78 s 后完成） |
| 稳态窗（+5 s → 末帧到达）完成 | 24/24 = **1.000 FPS** |
| 含尾完成 FPS（30/30.781） | **0.975**（结构性 <1，不是丢帧） |
| queue wait（到 API 前，含 prep） | 均值 0.039 s，p50 0.037，p95 0.057，max 0.062 |
| 服务延迟（API） | 均值 1.965 s，p50 1.893，p95 2.682，max 2.796 |
| 端到端（到达→完成） | 均值 2.004 s，p50 1.931，p95 **2.713**，max 2.827 |
| tokens 均值 | prompt 633.6 / completion 25.73（cached=0） |

解释：**1 FPS offered load 在 8 workers 下没有排队与积压**（queue p95 57 ms），稳态完成率 1.0；含尾 0.975 只是有限 30 帧测试的尾部效应（r806 E6 24 帧 ultrafast 为 0.943，同一现象）。这证明“能跟上 1 FPS 到达”，但**响应是 2–3 s 后到**，不能写成“1 秒内告警”或完整系统验收。

## 4. 单摄全帧 1 FPS：并发、tokens/h、成本

### 4.1 需要多少并发

- Little 定律下界：`workers ≥ λ × L / U`；λ=1 req/s，1024 平均服务延迟 L=1.75–2.75 s，取 U=0.8 → **2.2–3.4 → 3–4 个**。但实测 c2 只有 0.65–0.98 FPS，不能作为可靠配置。
- **实测最低可靠并发：4**（四轮 1.48–2.15 FPS，50/50 严格完整）；**生产建议 6–8**，用于吸收 8–12 s 长尾与瞬时突发。c8 均值 1.93、去缓存 2.80–3.13 FPS。
- 若要支撑 N 摄全帧 1 FPS（线性外推，未实测 >8 并发）：每摄约 4–8 workers；即 4 摄约 16–32 workers、8 摄约 32–64 workers。一个 8 路池按 2–3 FPS 容量、留 20% 余量只够约 **1.6–2.4 摄**。>8 并发/多摄共享池需另测。

### 4.2 tokens/h 与成本（单摄 1 FPS = 3600 请求/h；cache-cold、1024/768/512）

价格来源（2026-12-21 读取）：[模型页](https://commandcode.ai/models/deepseek-v4-1-flash) / [MOAT 页](https://commandcode.ai/zh/settings/moat)。DeepSeek V4.1 Flash (latest) list off-peak $0.15 in / $0.60 out；**MOAT 60% off → off-peak $0.06 in / $0.24 out / cache read $0.0012 per 1M**；peak（周一至五 01–04 & 06–10 UTC）$0.12 / $0.48，输入输出 2×；周末与其余 17h 为 off-peak。本轮实测全部落在周日 UTC 晚间 off-peak。快照见 `pricing_moat_r817.json`。

| 项目（单摄、1 FPS、全帧） | 1024 px | 768 px | 512 px |
|---|---:|---:|---:|
| 去缓存平均 tokens/帧（prompt + completion） | 633.9 + 25.9 = **659.8** | 419.2 + 29.6 = **448.8** | 329.0 + 26.9 = **355.9** |
| tokens/h（总） | **2.375 M** | **1.616 M** | **1.281 M** |
| MOAT off-peak token 成本/h | **$0.159** | **$0.116** | **$0.094** |
| peak token 成本/h | $0.319 | $0.232 | $0.189 |
| 24/7 混合价 token 成本/月（730 h） | **$140.5** | **$102.4** | **$83.2** |
| + MOAT 年费折算 $5/月 | **$145.5** | **$107.4** | **$88.2** |
| 相同画面命中缓存（1024 c8 n=20） | off-peak $0.048/h；24/7 混合约 $42/月 | — | — |

- 月成本按一年 52 周估算：每周 peak 35 h、off-peak 133 h，混合 = (133×off-peak + 35×peak)/168；未含网关、订阅额度或其他固定成本，也未含重试/失败/多 tile/多票开销。
- “相同画面命中缓存”只是下界：主 sweep 重复同图同 prompt 时 prompt cached 512/622（约 82%），实际工作量下每一帧都变，按 cache-cold 列做预算更诚实；去缓存 nonce 轮证实 cached=0、成本回到 $0.159/h。缓存**没有稳定降低延迟**（c8 主 sweep 2.04 vs 去缓存 2.90），不能把缓存当 FPS 余量。
- 若走级联只把 p 比例帧送 VLM：tokens/h 与成本近似 ×p（每帧仍 1 次请求、k=1）；p=0.25 时 1024 约 0.59 M tokens/h、$0.040/h off-peak（**未含门控本身成本/漏报代价**）。p 的取值必须由召回验收决定。

### 4.3 级联 / 缓存 / 并行建议

1. **并行**：每摄 6–8 个异步 worker（最低 4；≤2 实测不足），1024 px、`reasoning_effort="off"`、`max_tokens=300`、短 JSON。多摄用共享有界队列、每摄配额，避免一摄长尾拖垮其他摄；不要给每摄开无限大池。
2. **有界队列**：latest-frame 合并、事件帧优先、记录 queue wait / oldest age / drop / coalesce；连续无变化帧可合并，但必须保留首帧证据。用队列掩盖低于到达率的服务能力是不可接受的。
3. **缓存**：内容 hash/dHash + 短 TTL（1–2 个采样周期）；运动/候选/告警状态变化立即失效；每 5 s 至少一次全帧审计 + 无候选帧抽样复核。缓存命中只省输入费（$0.16→$0.05/h 量级），不能当作吞吐余量。
4. **级联**：本地变化检测 + YOLO/小检测器先筛候选；VLM 只复核候选 + 定期全帧审计。一个 8 路池在 1024 约 2–3 FPS：p=100% 只够 1.6–2.4 摄；p=25% 可服务约 6–10 摄（同容量下），但门控漏报需独立验收；r806/r809 已记录 YOLO pilot mAP50 仅 0.1786，现有门控不能当唯一安全判决器。
5. **降级**：429/5xx/timeout 用有界指数退避 + jitter；风险事件进人审，不自动判安全；突发时可切到 ultrafast（r806 c8 2.44 FPS，但单价更高）或 768/512（需先验证召回）；保留 1024 作为高精度复核/证据路径。
6. **验收埋点**：分别记录 offered / completed / valid-JSON FPS、queue wait、oldest age、VLM 调用率、错误率、重试率、p95 延迟；以真实连续视频的全链路 completed valid frames / wall 验收，不用各组件倒数拼接。上线前需用带金标的风险帧测召回/误报，并对相同帧做一致性抽检（本轮已见语义漂移）。

## 5. 与既有 r806/r809 的关系

- **r809 Kimi `k3.1-pro`**：c8 0.232 HTTP/有效 JSON FPS，8 路也不够 1 FPS；本轮 latest 1024 c8 有效 JSON 1.93（去缓存 2.80），约为其 **8–12 倍**。
- **r806 DeepSeek ultrafast**：风险短 JSON c8 2.440 FPS、c4 1.013；本轮 latest（off）c8 1.93 均值、n=20 3.0，量级相当。差异混杂了批次/服务状态/prompt 长度，不能据此断言 latest 比 ultrafast 更快；但可说明 **latest 在关推理后足以进入在线主路候选，无需再默认只用 ultrafast**。ultrafast 的单价/配额以各账号合同为准，本轮未复核。
- **r806 标准 flash 默认推理 c4**：9.745 s、0.303 FPS（max_tokens=3000，n=4）——与本轮“默认推理慢且吃 token”一致；本轮短 max_tokens 默认更是 content=null。**不要拿默认推理的 latest 去扛 1 FPS。**
- **r799 的 0.3296 ms/帧**是编排常量估算、`measured_fps=null`，不是本轮或系统 FPS；56 张离线精标约 20 min 也不能换算在线能力。

## 6. 局限（必须与数字一起读）

1. **单图、静态重复**：只有 `extheat_004.jpg` 一张真实图；不是真实相机视频/连续帧；没有 detector、规则、ledger、UI、持久化。latency 结果只代表这一张图的 1024/768/512 编码与这段 prompt。
2. **单 key、单时段、小样本**：2026-12-20 UTC 周日晚约 15 分钟内；每档 10 次（补充 20 次）；观察到 8.54/12.19 s 长尾与批次间波动（c8 1.05–3.00）。不能当 SLA；未测 429/限流/重试/缓存失效/多租户；未测 >8 并发与多摄并行。
3. **语义不稳定**：默认温度 260 条风险响应里 121 无风险 / 53 易燃 / 49 泄漏 / 19 试剂管理 / 其余混合；temperature=0 的 30 条仍 10/12/8 三分布。容器计数 8 次=2、各 1 次=7/8。**没有人工金标**，不知道哪一个才对；本轮只证明“格式完整率与吞吐”，不证明检测质量。正式部署应固定更严格判定标准、温度/自一致性策略，并在金标集上验召回。
4. **严格校验口径**：3 个失败中 2 个是空 evidence、1 个是自造枚举；若只要求“可解析 JSON + risk/types 一致”（不校验 evidence 非空与枚举合法性），风险任务为 290/290；本文采用更严口径，且把空 evidence 视为需重试的失败。请勿把 99.0% 严格完整率当成“风险判断 99% 正确”。
5. **FPS 口径**：batch 吞吐不含图像 prep（paced 流含）；batch c8 的 n=10 常是 8+2 两波，长尾影响大；paced 含尾 0.975 是结构性低于 1，稳态窗 1.0 不代表长期/SLA。  
6. **压缩未验召回**：512/768 只测速度/token，未测小字标签、证据、风险召回；384/512 未测，不能仅按成本选小图。
7. **价格时变**：MOAT 60% off、off-peak/peak 价来自公开网页（2026-12-21 抓取）；可能随促销/账号/计费规则变化，未含网关/额度/固定费用之外成本；$60/年（$5/月）是年付折算，月付 $10。缓存 read 的 peak 价两页表述不一致（本文按 MOAT 页 $0.0012），但 peak 窗口非本轮实测时段。  
8. **模型会漂移**：`deepseek/deepseek-v4.1-flash` 是 “latest” 别名（页面显示 2026-12-14 发布、Intelligence 40.6）；上游更新后需重跑。`reasoning_effort="none"` 被拒也说明 API 参数契约会变，上线前应先做连通/参数探针。

## 7. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$py = ".\.venv\Scripts\python.exe"
$dir = ".\reports\fusion\resident_optimizer\throughput"

# 1) 请求形状探针（小请求，不计入主统计）
& $py "$dir\probe_ds41_r817.py" --tag r817 --set shape    # none→400、默认/low→content null
& $py "$dir\probe_ds41_r817.py" --tag r817b --set off     # off 有效（200/300/400、jsonfmt、容器）

# 2) 主 sweep：1024/768/512 × c1/2/4/8 × n=10 + 去缓存 c8 + 容器 c8
& $py "$dir\bench_ds41_r817.py" --levels 1,2,4,8 --n 10 --sizes 1024,768,512 `
    --max-tokens 300 --tag r817

# 3) 复测、补充与 temperature=0
& $py "$dir\bench_ds41_r817.py" --levels 1,2,4,8 --n 10 --sizes 1024 --tag r817_r2 `
    --nonce-levels 4 --nonce-sizes 1024 --skip-container
& $py "$dir\bench_ds41_r817.py" --levels 4,8 --n 20 --sizes 1024 --tag r817_supp `
    --nonce-levels 8 --nonce-sizes 1024 --skip-container
& $py "$dir\bench_ds41_r817.py" --levels 4,8 --n 10 --sizes 1024 --tag r817_temp0 `
    --nonce-levels 8 --nonce-sizes 1024 --skip-container --temperature 0

# 4) 1 FPS paced stream（30 帧 / 8 workers / 1024 / 去缓存）
& $py "$dir\paced_ds41_r817.py" --frames 30 --interval 1.0 --workers 8 --tag r817

# 5) 汇总
& $py "$dir\summarize_ds41_r817.py"
```

产物（均在本目录）：

- `throughput_latest_r817.md`：本报告。
- `probe_ds41_r817.py`、`probe_ds41_r817.jsonl`、`probe_ds41_r817b.jsonl`、两份 `.log`：请求形状探针。
- `bench_ds41_r817.py`：主 sweep 脚本；`bench_ds41_r817.json`、`raw_ds41_r817.jsonl`：第一轮。
- `bench_ds41_r817_r2.json`、`raw_ds41_r817_r2.jsonl`：1024 复测 + 去缓存 c4。
- `bench_ds41_r817_supp.json`、`raw_ds41_r817_supp.jsonl`：1024 c4/c8 n=20 补充 + 去缓存 c8 n=20。
- `bench_ds41_r817_temp0.json`、`raw_ds41_r817_temp0.jsonl`：temperature=0 检查。
- `paced_ds41_r817.py`、`paced_ds41_r817.json`、`raw_paced_ds41_r817.jsonl`：1 FPS paced 流。
- `summarize_ds41_r817.py`：合并统计；`pricing_moat_r817.json`：价格快照。
- 各 `.log`：控制台输出（与 JSON 内容重复，便于人读）。

参考只读：`throughput_r809.md`、`bench_cc_r806.json`、`bench_kimi_r809.json`、`e2e_replay_dsv2_r799.md/.json`。

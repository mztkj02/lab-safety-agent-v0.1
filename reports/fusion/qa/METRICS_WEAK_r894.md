# 弱项/差距体检 · r894（metrics-weak-r894）

> 只读复扫；截止 **2026-12-21 20:36 CST**。只写本文件，不 commit。
> 范围：bbox / 风险 / 吞吐 / 模型横评 / 最差 5 个数字。素材取各线最新（r900/r901、r887、r871/r872、r833–r835、r876/r878/r892、r865、local_big 20:32）。
> **先看结论**：没有一项硬线能按"独立、干净"口径 claim 达标。bbox 离 90% 最远（−50.2pp）；风险唯一"点估计过线"，但 CI 上限 20.7%、无独立 gold；吞吐只是平均贴线、尾部无余量；整体仍 **≈62% / NO-GO**。

## 0. 读表须知（三个尺子）

- **旧 GT v1** = r786 AI 预标 439 container（56 张）；**GT v2** = r871 用 AI 共识修补 4 张 dense 图后的 852 container（不是人工 gold；52 clean 不变）；**pilot15** = 15 图 / 71 GT（用户确认的 Kimi 预标，in-sample 探索）。
- **单模型横评 r865** 是"旧 GT v1 + 统一 prompt + 56 张（除 gemini 12 张）"；**不能**与 GT v2 的 .3984 直接并列。Kimi r865 .4044（统一 prompt）与 r837 .3157（旧 prompt）也不是同一条。
- **"独立"** = 未参与调参、未看过的测试集。**目前没有**：56/52/pilot15 全是 in-sample；fresh60 / fresh60b 无 gold 且已使用；r785 是回溯设计集；没有未用池。

## 1. 一张弱项/差距表

> 编号前缀：**B**=bbox · **R**=风险 · **T**=吞吐/在线 · **M**=模型横评。"能救吗"：❌ 不能/不能 claim · ⚠️ 部分能/需前提 · ✅ 已有路径。

| # | 弱项 | 现在测得多少（口径） | 硬线/目标 | 差多少 | 真因 | 能救吗（要什么） | 证据 |
|---|---|---|---|---|---|---|---|
| **B1** | **56 张主口径 AP50（GT v2）** | **.3984**（TP 446/852，preds 1424，含 Kimi in-sample 最佳）；无 Kimi 重搜 .3654；r826 .3420；r817 .3390 | ≥ .90 | **−50.2pp**（只到硬线的 44%） | GT v2 把 4 张 dense 的 container 439→852（其中 dense4 的 568 个 GT 有 95.8% ≤40px）；模型极小瓶定位差；56 已被多轮调参，.3984 仍是 in-sample | ❌ 现有融合/投票救不了；需 **人工确认 GT + 新未用 test + 更强定位源/微调**；12/24 前 90% 不现实 | r871 §1.1；r887 §1；r886 |
| **B2** | **旧尺 / +3px 外扩** | 旧 GT **.4674**（TP 255）；+3px **.4852** → GT v2 **.3032**（−18.2pp） | ≥ .90 | 旧尺 −43.3pp；但旧尺已作废，不能引用 | r818 审计 8 图/251 框（56.7%）：major 4（293/245/095/164，155 框=35.0% of 443）、minor 3、ok 1 → 旧 GT 是漏标/错位/松框草稿；"+3 红利"是松框对齐，不是定位能力 | ❌ 旧值不可对外；+3px 不应默认；只能当历史 | r871 §0/§4；r818 §0；r886 |
| **B3** | **oracle 天花板**（任意源框覆盖 GT@IoU≥.5） | 旧 GT 6 源 **74.3%**（326/439）→ GT v2 **66.08%**（563/852）；全部已有源 **73.9%**（630/852）；Kimi+v3 仅 **47.8%**；dense4 55.8%（全源 65.5%） | ≥ .90 | −16.1～−23.9pp（oracle 本身）；比 .3984 高 26.3pp（全源高 34.1pp） | 6 源仍有 33.9% 的 GT 没有任何源 IoU≥.5（全 10 源也还有 26.1%；245 36.8%、095 46.8%）；**不是排序/投票问题** | ❌ 投票/融合/重排无解；只能加更准的源或人工框 | r843 补充；r871 §3；r887 §0 |
| **B4** | **pilot15** | **.8451**（TP 63/71，preds 252）；无 Kimi .7918/.7951；LOO 去 Kimi .7224；**直搬 56 只有 .3980** | ≥ .90 | −5.5pp，但只 15 图/71 GT、同集 74,637 次搜索；换 56 掉 44.7pp | 同集搜索过拟合；GT=用户确认的 Kimi 预标；小样本 | ❌ 不能当验收；只能当 in-sample 上界/探索 | r836；r837 §4 |
| **B5** | **clean52** | **.6954**（225/284）；noKimi 重搜 .6192；Kimi .5173；v3 .4794 | ≥ .90 | −20.5pp | 只剔了 4 张 dense 坏图；仍 AI GT + 56 调参；52 不是独立集 | ❌ 不能当独立成绩；换新盲测才可 | r871 §1.1 |
| **B6** | **dense4** | 旧 GT .0596 → GT v2 **.2712**（TP 221/568）；noKimi 重搜 .3077；yolo-world .3071；gdino .2950；单模型 DS-vision .0000 / Qwen .0114 / nemotron .0257；Kimi .1298；v3 .0873 | ≥ .90 | **−62.9pp**（对 .2712） | GT v2 的 568 个 GT 里 **95.8% ≤40px**；极小瓶 + 密排紧框 | ⚠️ 只部分：开放词表多源略胜（.30 档）；需小目标专用模型/超分/人审 | r871 §1.2；r887；r865 TABLE D |
| **B7** | **小框召回（20–40px）** | GT v2 **37.9%**（174/459；Kimi 34.0%、v3 15.9%）；<20px **27.0%**（38/141）；40–80px 71.7%；80+ 88.4% | —（AP 根因） | 20–40px 距 90% 还差 **52.1pp** | 极小瓶、紧框、高密度；tile（GT v2 .1181）、SAM、crop-refine、SoM（.1934）、grid 都没破局 | ⚠️ 部分能但未证：需更高有效分辨率/小目标模型/微调/人工；**prompt 与投票修不了** | r872 §1；r871；r887 |
| **B8** | **跨家族互证** | fresh60 DS↔Kimi **.4434/.4339**；+4px DS→Kimi **.4917**，但 Kimi→DS **.3666** | —（不是准确率） | 不能换算成 90%；只是"一致性" | DS 框紧、Kimi 框松的镜像；外扩只把 DS 推向 Kimi，不是通用收益 | ❌ 不能当准确率/验收；需人工 GT | r842；r844 §2.3 |
| **B9** | **本地 qwen3-vl:8b** | 12 张 **.3032**（44/109）；28 张 .2448（82/219）；**34/56 .2289**（88/247，preds 193，20:32；preds 20:42 已到 35 条，eval 仍 34 张；56 仍在跑） | ≥ .90 | −67.1pp（34 张） | 8B Q4、thinking 不可关（12 张里 3 张 greedy 空输出→rescue 2 张）、有效图 1–3min、0–1000 坐标、conf 全 .9 | ⚠️ 只适合免费离线兜底；不能实时；56 全量待完 | `local_big/REPORT.md`；`eval_qwen3vl8b_56_partial34.json` |
| **B10** | **应用内评测/基准口径** | `data/benchmark56` 内嵌旧 GT v1（439 框），应用 AP50 先读它；r892 UI 已把旧值标"已过时"并写入 GT v2 .3984 | 准确率可信 | 旧尺高估 4–18pp（best .4674→.3984；+3 .4852→.3032） | 基准先于 GT v2 落盘；heat 只有 4 框且不全（commons_308 未标） | ✅ 可救（UI 已标注；建议切 GT v2 sidecar；heat 不进 AP）；许可 15 条待回源 | r886；r892 §P1-8；data-license r894 |
| **R1** | **r785 回溯漏报** | gated zoom **2/31=6.45%**；union 3/31=9.68%；v3.1 4/31=12.9%；v2 12/31=38.7% | <10% | 点估计 −3.55pp；但 **Wilson 95% CI [1.79%, 20.72%]**（上限超线 10.7pp）；n=31，1 样本=3.2pp | r785 参与 prompt/zoom 设计（回溯）；n 小；union→gated 仅 1 个 discordant，McNemar p=1.0；gated replicate 仍 2/31 | ❌ 不能 claim <10%；需 **新未用池 + 预注册 + 独立人审 GT**（更大样本，约百例级） | r900；r834；r872 §1；r895 |
| **R2** | **阴性自动 FP / auto 层** | any-tile **15/40=37.5%**；gated **13/40=32.5%**（CI [20.1,48.0]）；**auto 层 10/10、auto FP 0/40**（CI [72.2,100]）；v2 auto 9/12→过门 9/9 | —（越少越好） | 13–15 张阴性被报类型（多数进人审，不是 auto 告警） | v3.2 放宽（r853 packaging 35/60）；r785 仅 40 阴性；auto 只 10 张；门是 r785 3 个 FP 上设计的定向补丁 | ⚠️ auto 层可控（门/人审）；整体 FP 需新 GT 才能测；不能写"显著改善" | r834；r900；r901 |
| **R3** | **per-type** | gated r834：reagent **18/18**（P 62.1%，FP 11）｜heat **3/3**（n=3，仅探索）｜spill **6/6**（P 42.9%，FP 8）｜packaging **3/5**（R 60%，P 42.9%，FP 4） | per-type 高召回 | packaging −40pp；heat 支持 3<5 | 小支持（18/3/6/5）；packaging 2 漏；spill/reagent FP 高；v3.1 单 prompt 更差（reagent 17/18、heat 2/3、spill 5/6） | ⚠️ 扩 per-type GT；packaging 专项；heat n=3 不能做结论 | `zoom_r834/score_gated_zoom_r785.json`；HANDOFF §1；BENCHMARK_RISK §2 |
| **R4** | **fresh60b 无 gold** | union 阳性 **40/60**（packaging 35/reagent 22/spill 14/heat 2）；gated zoom 新增 0；zoom 同标 spill **1/14**（7.1%）、packaging **2/35**（5.7%） | 独立验证 | 无 gold → 可信漏报/FP 数为 0 | v3.2 packaging 过宽 + zoom 偏严；r853 已被使用（12:17 后）；无未用池 | ❌ 当前不能当召回证据；需人审后才有 FP/recall；不再调阈值 | r857–r859；r895；HANDOFF §3/§4 |
| **R5** | **fresh60 Kimi vs DS** | Kimi v3.1 阳性 **15/60** vs DS union **29/60**；重合 14；DS-only **15**；Kimi-only 1（fresh_060）；一致 44/60；类型集一致 43/60 | 独立验证 | 相差 14 张 | Kimi 保守 / DS 激进（v3.2 packaging）；无 gold 不能判谁对 | ⚠️ 先人审 DS-only 15 张；需 gold | r854；r842 |
| **R6** | **E2E 自动层** | auto **10/10**（全为 gold 阳性）；静默漏 **2/31**；触达 **29/31=93.5%**；r834 回放 any-tile 人审 34/无候选 27；gated 修 status 后 auto 10/人审 32/无候选 29 | <10% 漏报 | 同 R1（CI 上限 20.7%；retro） | r785 回溯；auto 仅 10 张；zoom 只救回 1 个（labshield_164_head）；剩 2 漏 082/002 | ❌ 同 R1；不能当独立验收 | `e2e_union_zoom_r834.json`；fp_gate r881/r901 |
| **R7** | **线上/真实反馈** | accuracy estimator 真实库 **n=0**（event_reviews 0 / human_review_actions 0；events 7 全 simulated）→ 线上准确率 null | 可估算 | 无数据 | opt-in 默认关；真实人审复核 0 条 | ⚠️ 开 opt-in + 积累复核；当前只能报 null | r890；`accuracy_estimator_r890_real_n0.json` |
| **T1** | **1FPS paced（w8/w16/w24）** | w8 60 帧 **.980**（60/60；含尾 .932）；w16 60 帧 **.980**（59/60，1×length；含尾 .873）；w24 90 帧 **1.000**（90/90；含尾 .817）；w32 60 帧 1.041（含尾 .875） | ≥1 FPS | 流内贴线；含尾 0.82–0.93；w16 有 1 帧截断（finish=length） | 单请求 6–10s；1FPS 在飞 6–9；多开 worker 对 1FPS 到达不加吞吐（w24 有 15–23 个空闲） | ⚠️ 平均吞吐可维持；余量≈0；"含尾≥1"做不到（有限流结构性） | r831；r833 §2 |
| **T2** | **延迟尾部** | p95 **14.86s**、max **27.10s**、排空 **21.11s**（w24 90 帧）；w16 60 帧 p95 9.90/max 14.43；均值 6–7.6s；gated changed→result p95 15.09s | 1 FPS 实时 | p95 是 14.9 个采样间隔 | 输出 235–1730 tokens；服务端长尾（27.1s 那次 completion 仅 671）；黑帧 2.6–4.5s | ❌ "每帧 1s 内"做不到；⚠️ 超时降级/转人审/短输出/更快模型可缓；门控不降延迟 | r833 §2；r834 §0 |
| **T3** | **成本** | ungated off-peak **$0.68–0.83/h**、peak **$1.55–1.59/h**；24/7 混合 ≈ $605–739/月/摄；gated off-peak **$0.398/h（−49%）**；3 摄 gated peak **$0.66/摄·h** | — | 全冷缓存 ≈ $1083–1217/月/摄 | 每帧 ~3.8–4.0k tokens（3.19k prompt + .73k out）；缓存只省 prompt | ✅ 门控：90→36 次（.405/s）、单池带 3 摄；依赖素材 1/3 黑帧、未验漏报 | r833 §3；r834；r835 |
| **T4** | **吞吐/告警接线副作用** | r834 7 次 trigger 全在 neardup_coalesce；r835 14 次中 13 次；alert candidates 6；r891 默认 camera 跨上传 streak 1→2 误触发；并发 8 线程 12/12 丢 streak；r893 锁补丁未 apply | 告警不能放大/漏 | 1 次独立判定被计成连续 2 帧 | 缓存/合并帧计 streak；每请求新建 AlertDebouncer（实例锁）；默认 camera 共用 | ⚠️ 可修：缓存命中不计 streak/evidence_independent=false；共享锁 + upload 独立 camera；需合入 | r834 §4；r835 §5；r891；r893 |
| **T5** | **视频上传 / 评测耗时** | 视频 8 并发 24 帧 **1.042 FPS**（刚过线）；12 并发 60 帧 1.674 / 24 帧 1.247；GLM 视频 .605 FPS 不达标；评测 GLM **3.507s/张**（p95 7.33s；56 张 196.5s；w4 1.104 FPS）；Kimi **88.75s/请求**（p95 239.26s；56 张 43.5min）；QwenOmni 18.8–20.5s/图 | ≥1 FPS | Kimi 线性外推 1FPS 需 **~89 并发**；评测一轮 43.5min | Kimi hidden reasoning 225k tokens；GLM 免费快但不会框；QwenOmni 慢 | ⚠️ 视频可用 DS latest（12 并发）；Kimi 不能实时；GLM 只适合便宜探路 | r876；r878；r865 kimi；r883 |
| **M1** | **单模型最好**（统一 prompt，旧 GT v1） | Kimi k3.1-pro **.4044**（TP 220/preds 845；R 50.1%/P 26.0%）；r837 旧 prompt Kimi .3157 | ≥ .90 | **−49.6pp**（旧尺）；最好单模也不到一半 | 单模型 bbox 能力；Kimi 88.75s/req、hidden reasoning；temp=1 单样本 | ❌ 单模型无解；⚠️ Kimi 可作离线复核/融合源，不能在线 | r865 kimi；r871 |
| **M2** | **当前默认/免费 GLM** | bbox **.0000**（TP 0/439，44 框，解析 44.64%）；r892 8 张 0/60；风险 **38.7% 漏 / 80% FP** | ≥ .90 / <10% | 全不达标 | 不会 bbox（18 张无 boxes、7 空、6 框<1px、5 越界）；风险 max_tokens 只有 1024 截断；19/31 hit | ❌ 不能当识别/风险主模型；只适合连接测试/演示 | r878；r892；r865 glm4v |
| **M3** | **DS latest / DS-vision** | DS latest **.1628**（TP 102/493）；归一化 .2360；DS-vision .2202（归一化 .2822）；12 张 .1788 | ≥ .90 | −66～−74pp | 0–1000 归一化没写清；dense 差；输出 493 框 FP 多 | ⚠️ 归一化措辞 +8.3pp（.1517→.2360）是唯一小杠杆；仍远；不能单独当 bbox | r865 ds；r871 grid；TABLE_r872 |
| **M4** | **QwenOmni / nemotron / gemini / qwen2.5vl:3b** | QwenOmni **.3049**（TP 179/562；18.8–20.5s/图，p95 64–76s）；nemotron .2391（2.0–2.2s）；gemini-lite .2001（仅 12 张；严格解析 .0279）；qwen2.5vl:3b .0117（TP 13/439） | ≥ .90 | −60～−89pp | 模型能力/坐标/图像分辨率；gemini 样本少 | ⚠️ QwenOmni 精度最高但慢；nemotron 快但低；gemini 需更多样本；3b 不可用 | TABLE_r872；`local_big/REPORT.md`；r865 cc_vision |

### 表后六条要点（避免只看一个数）

1. **旧尺数字请全部退役**：`.4674/.4852/.6954/.8451` 都只能标 in-sample；对外主口径用 GT v2 的 **.3984**，并同时写"AI 共识 GT、非 gold、非验收"。
2. **oracle 不是 AP 上限**，是"并集覆盖"上限：563/852 = 66.1% 意味着 6 源并集也覆盖不了 33.9% 的 GT；但 .3984 与 66.1% 之间还有 26pp 空间，既有"没框到"，也有"框到了但排序差/重复框"。
3. **"auto 10/10" 与 "FP 32.5%" 不矛盾**：10 张 auto 全是 gold 阳性；13/40 的阴性"自动 FP"是模型报了类型、多数进了人审（auto 层 FP 0/40）。对外要说清是哪一层。
4. **per-type 的 heat 数字**：任务给的 `heat 2/3` 是 **v3.1 单 prompt**；union 与 gated r834 均为 **3/3**，但支持数只有 3（<5，仅探索），不能拿来说"热源达标"。
5. **r834 回放的人审/无候选数**：any-tile r833 是 34/27；gated r834 修 status 后是 32/29；**auto=10、静默漏=2/31 两者一致**。引用时别把两组路由数混着写。
6. **B9 是活的数字**：qwen3-vl:8b 已从 28 张 .2448 变为 34/56 .2289（20:32）；20:42 preds 已到 35 条，但尚无 eval35；56 全量仍在跑，本报告不写"最终 .2289"。

## 2. 最差的 5 个数字（用户看到会失望的）

| # | 数字 | 为什么失望 | 真因 | 能不能救（要什么） |
|---|---|---|---|---|
| 1 | **0.3984**（56 张 GT v2 AP50；旧尺 .4674） | 硬线 90%，最好的 in-sample 融合也只到 **39.8%**，差 50.2pp；用户以为"已经 85 分了"其实 pilot15 .8451 是 15 张同集搜索 | dense 4 张 GT 修后分母 439→852，新增几乎全是 ≤40px 极小瓶；模型定位不到；56 已被调参，.4674 是约 24.5k 次搜索的上界；pilot15 直搬 56 只有 .3980 | ❌ 现有源/投票/重排都救不了；需 **人工确认 GT + 新未用 test + 更强定位源（付费 VLM/小目标微调/高分辨率切块）**；12/24 前 90% 不现实 → 只能诚实 NO-GO 或改目标 |
| 2 | **66.1%**（6 源并集 oracle 覆盖；旧尺 74.3%，全 10 源 73.9%） | "那多找几个模型投票不就行了？"——不行，天花板就 66%；离 90% 差 23.9pp | 6 源仍有 33.9% 的 GT 没有任何源 IoU≥.5（全 10 源也还有 26.1%；commons_245 36.8%、commons_095 46.8%）；这是"框不到"，不是"排序差" | ❌ 投票/融合/重排无解；只能 **加更准的源或人工框**（全 10 源 73.9% 仍 <90） |
| 3 | **37.9%**（20–40px 小框召回 174/459；<20px 27.0%）；dense4 AP **.2712** | 风险最相关的"小瓶/试管"多数框不到；密集货架场景基本不可用 | GT v2 的 dense4 中 **95.8% ≤40px**；密排紧框；tile/SAM/crop-refine/SoM/grid 都试过，没破局（tile GT v2 仅 .1181） | ⚠️ 部分能但未证：**高有效分辨率切块 + 小目标检测/超分/微调 + 人工抽检**；prompt/投票修不了；短期别指望 90 |
| 4 | **20.72%**（6.45% 漏报率的 Wilson 95% 上限；FP 13/40=32.5%） | 唯一"看起来过线"的风险指标，其实不能 claim：2/31 点估计 6.45%，但 CI 上限 20.7% > 10%，且是 r785 回溯 | n=31（1 样本=3.2pp）；r785 参与 prompt/zoom 设计；union→gated 仅 1 个 discordant（McNemar p=1.0）；无独立 gold；fresh60b union 40/60 阳性但 zoom 同标只有 spill 1/14、packaging 2/35（大概率大量误报） | ❌ 现在不能写"达标"；需 **新未用池 + 预注册 + 独立人审 GT**，且样本要更大（约百例级才能把 CI 上限压到 <10%）；先用人审看 fresh60b 的 FP，尤其 packaging |
| 5 | **14.86s**（w24 90 帧 p95）；max 27.10s；含尾 **0.817 FPS** | "≥1FPS"只是平均在流内贴线；用户看到的告警可能是 15–27 秒前的画面；含尾不到 1 帧/秒 | VLM 单请求 6–10s（输出 235–1730 tokens）+ 服务端长尾；1FPS 在飞 6–9 已贴线，多开 worker 不加吞吐；门控不降延迟（changed 帧 p95 仍 15.09s） | ⚠️ 平均 1FPS 可维持；延迟只能 **门控（90→36 调用、$0.398/h）、超时降级/转人审、短输出、更快模型**；"每帧 1s 内"对 VLM 不现实 |

**并列扎眼（也在上表）**：单模型最好的 Kimi 也只有 **.4044**（旧尺；88.75s/请求，1FPS 线性外推 ~89 并发）；当前默认 **GLM bbox 0.0000、风险 38.7% 漏 / 80% FP**；DS latest **.1628/.2360**；本地 qwen3-vl:8b 34/56 **.2289**；QwenOmni .3049 但 18.8–20.5s/图。

## 3. 为什么说"测得差"：口径 / 证据质量

1. **没有独立 test**：56 / 52 / pilot15 全部 in-sample；fresh60 与 fresh60b 都无 gold 且已被使用（r848/r866）；GT v2 是 AI 共识、与部分被评模型同族；r785 是回溯；r853 已用；data-license 手里**没有未用池**；线上反馈 n=0。→ 现在所有"准确率"都只能叫诊断/探索。
2. **GT 本身就测得差**：r818 的 8 图/251 框（56.7%）审计把旧 GT 判成 major 4（293/245/095/164，155 框=35.0%）、minor 3、ok 1；旧 439 框不能整体当参考，GT v2 就是据此重标（仍 AI 共识）。**同集调参**：.4674 是 41 个含 Kimi 源组合 + 多 seed + 精修、约 24.5k 次评测的上界；pilot15 74,637 次；GT v2 的 4 张 dense 图是"按审计挑出"的，不是随机；zoom/门控阈值在同集上定。→ 不能写"提升/达标/显著优于"。
3. **口径混用风险**：旧 GT v1（439）与 GT v2（852）不可比；r865 单模型横评是旧 GT v1 + 统一 prompt，不能与 GT v2 .3984 并列；Kimi r865 .4044 与 r837 .3157 不同 prompt/temp；heat 只有 4 框且 commons_308 未标 → 不进 AP；per-type heat n=3 仅探索；fresh60b 无 gold；`+3px` 在 GT v2 崩到 .3032，不应再当卖点。
4. **基准包/许可**：`benchmark56` 默认仍读旧 GT v1（r892 UI 已标注并加入 GT v2 文案）；data-license r894 发现 benchmark56 的 `licenses.json` 漏了 CDC/ATSDR 3 张、15 条待回源，`external_release_ready=false`；risk 包标签 = 42 AI 共识 + 29 用户裁决，非独立双标。→ "应用内 AP50"要带尺子名，不能直接叫"准确率"。
5. **证据链旁注（不在本表）**：r900 evidence-audit 新增 **EA-08/09/10** strict xfail（告警未进 hash 链、回滚不撤告警、verify 自动"治好"坏尾），相关 83 passed / 7 xfailed；r893 的共享锁补丁未 apply。→ "证据链可回滚"硬线同样未收口。
6. **活的/未完成**：qwen3-vl:8b 34/56 .2289（20:32；20:42 preds 35 条、无 eval35；56 全量仍在跑）；r892 UI 数字刷新晚于多数评测；引用时请带 RB 编号 + 日期 + 口径。

## 4. 还能做什么（按性价比，给 lead 排序）

1. **P0｜独立 GT + 新未用 test（bbox 与 risk 同一卡点）**：没有它，继续刷 in-sample 没有意义；risk 还需更大样本（n=31 的 CI 太宽）才能证明 <10%。
2. **P0｜停用旧尺**：对外统一 GT v2 .3984（或旧尺 .4674，必须标 in-sample）；+3px 关闭；删除 82.4%/69.2%/"准确率 85%"等旧话术（r892 已做一部分，继续守住）。
3. **P0｜修在线防抖**：缓存/合并帧不计 streak（r834/r835 放大）；跨实例共享锁（r891/r893）；默认 camera 与 upload 隔离（r891-B）。
4. **P1｜小框专项**：高分辨率 tile + 小目标检测/超分/微调 + 人工抽检；但 r871 已示 SoM/grid 负、tile 旧 .1773/GT v2 .1181，**短期不要承诺 90%**。
5. **P1｜风险先看 FP**：用 fresh60b 的 40/60 阳性做独立人审，先看 packaging 35 的误报，再谈漏报；Kimi 15 vs DS 29 的 DS-only 15 优先；不再用 r785 调阈值。
6. **P2｜模型推荐**：在线主路用 DS latest（或预算允许的 QwenOmni）；Kimi 只做离线复核；GLM 只做连接测试/演示；本地 qwen3-vl:8b 只做免费兜底。

## 5. 结论（一句话）

**差在 bbox 的极小瓶定位 + 没有可信独立 test：最诚实可报的是 56 张 GT v2 in-sample AP50 .3984（旧尺 .4674）、oracle 天花板 66.1%、风险回溯 2/31=6.45%（CI 上限 20.7%，无 gold）、吞吐 in-stream 1.000 但含尾 .817/p95 14.86s；离硬线：bbox −50.2pp，风险点估计过线但统计/独立证据都不够，1FPS 仅压线无余量，完成度 ≈62%，NO-GO。**

---

### 关键素材（本表引用）

- bbox：`reports/fusion/bbox_methods_r871/SUMMARY_r871.md`、`gt_repair/gt_v2_r871.md`、`resident_optimizer/eval_panel/gt_audit_r818.md`、`resident_optimizer/bbox_detect/{STATUS.md,gtv2_candidates_r887.md,kimi56_decomp_gtv2_r872.md,benchmark56_gt_version_r886.md}`、`resident_optimizer/fusion/{fusion_kimi_r836.md,fusion_kimi_56_r837.md}`、`vlm_bench_r865/local_big/REPORT.md` + `eval_qwen3vl8b_56_partial34.json`
- 风险：`resident_optimizer/risk_recall/{HANDOFF_RISK_RECALL_r872.md,STATUS.md,UNCERTAINTY_r900.md,zoom_consistency_r895.md}`、`risk_recall/zoom_r834/score_gated_zoom_r785.json`、`resident_optimizer/fp_gate/{STATUS.md,UNCERTAINTY_fp_gate_r901.md}`、`resident_optimizer/flow_integration/e2e_union_zoom_r834.{md,json}`、`fresh60_r835/{SUMMARY_r842.md,kimi_risk_agreement_r854.md}`、`qa/BENCHMARK_RISK_r887.md`
- 吞吐：`resident_optimizer/throughput/{throughput_v31_e2e_r831.md,throughput_v31_paced_long_r833.md,throughput_v31_gated_r834.md,throughput_v31_multicam_r835.md,STATUS.md}`、`qa/{VIDEO_ANALYSIS_r876.md,MODEL_BENCHMARK_r878.md,UI_WAVE2_r892.md}`、`resident_optimizer/flow_integration/{flow_online_debounce_r891.md,flow_online_debounce_lockfix_r893.md}`
- 模型/评测：`vlm_bench_r865/{cc_vision/TABLE_r872.md,kimi/REPORT.md,ds/REPORT.md,glm4v/REPORT.md,local_big/REPORT.md}`、`qa/MODEL_BENCHMARK_r878.md`、`qa/BENCHMARK_RISK_r887.md`、`qa/ACCURACY_ESTIMATOR_r890.md`
- 总账/边界：`COMPLETION_SCORE_r843.md`、`GOALS_r879.md`、`TASKLIST_r891.md`、`resident_optimizer/data_license/benchmark_pack_license_audit_r894.md`、`resident_optimizer/evidence_audit/{STATUS.md,EVIDENCE_AUDIT_r900.md}`

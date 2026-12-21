# MiniMax（CommandCode）56 张独立集 · 容器 bbox 评估票（r819）

> **用途边界**：这是**模型评估票 / GT 审计辅助**，不是人工 GT，不是验收。GT = `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 图、439 个 `container`，Kimi AI 预标注、用户未确认、非 gold）。所有数字只表示“与这份 AI GT 的一致程度”。
> 目录：`reports/fusion/resident_optimizer/alt_vlm/minimax56/`（只写此目录，未 commit）。
> 时间：2026-12-21 02:07–02:12（Asia/Shanghai，主跑 320.7 s）；模型：`minimax/minimax-m3.1-flash`（CommandCode 直连 `https://api.commandcode.ai/provider/v1/chat/completions`，`temperature=0.1`，`reasoning_effort=low`）。
> 同轮对照：GLM-4V-flash 票在 `../glm56/glm56_bbox_r819.md`；v3 在 `reports/fusion/vlm_bbox_expand56_r800/`；融合基线在 `reports/fusion/resident_optimizer/fusion/results_r817/`。

## 0. 一句话结论

**MiniMax-M3.1-Flash 可以作为这 56 张的独立模型评估票，但不能当人工 GT/验收；作为 bbox 融合源有初步正增益，但只是同一 56 张上调出的探索性信号，需冻结权重后另测。**

56/56 HTTP + JSON 解析成功；MiniMax-only **container AP50 = 0.3226、TP = 189/439、preds = 620**（recall .4305，precision@full .3048）——与 v3（0.3366 / 180 / 567）同档略低（图像级配对 bootstrap Δ = −0.012，95% CI [−0.104, +0.075]，分不开），远高于同轮 GLM-4V-flash（0.0000 / TP 1 / 140）。相对 v3 新增 **62** 个 GT TP（相对 v3∪YOLO 新增 **31** 个），v3∪YOLO∪MiniMax 覆盖 298/439（v3∪YOLO = 267）。在 v3 / v3+YOLO 基线上做简单 only-new 或 greedy 融合，AP50 最好可到 **0.388–0.406**（各自基线 +0.022~+0.052）；但最优权重全在同一 56 张上挑的，且 w=1 等权合并反而掉点 → 只能算**候选融合源**，不是已验证的融合收益。

## 1. 主结果（AP50 口径与 r817/r808 完全一致）

AP50 = 置信度排序贪心匹配 IoU≥0.5，全点插值；所有预测映射为单类 `container`。复跑 `eval_minimax56_r819.py` 的基线复现结果：v3 **.3366 / TP 180 / 567**、yolo_union5 **.2802 / TP 241 / 3457**、v3+YOLO(.7) anchor **.3673 / TP 250 / 3633**，与 `fusion/results_r817/summary_r817.json` 逐位一致；greedy v3+YOLO(.7) 基线 .3668 / 250 / 3592。

| 来源 | AP50 | TP | GT | preds | recall | precision@full |
|---|---:|---:|---:|---:|---:|---:|
| **MiniMax m3.1-flash only（本票）** | **0.3226** | **189** | 439 | 620 | 0.4305 | 0.3048 |
| GLM-4V-flash only（另路） | 0.0000 | 1 | 439 | 140 | 0.0023 | 0.0071 |
| VLM v3（参照） | 0.3366 | 180 | 439 | 567 | 0.4100 | 0.3175 |
| YOLO union5（参照） | 0.2802 | 241 | 439 | 3457 | 0.5490 | 0.0697 |
| v3 + YOLO union5 w=.7 anchor（融合基线） | 0.3673 | 250 | 439 | 3633 | 0.5695 | 0.0688 |
| greedy v3 + YOLO(.7)（解析基线） | 0.3668 | 250 | 439 | 3592 | 0.5695 | 0.0696 |

**不确定度（图像级 bootstrap，B=400/1000，seed 819/820，探索性）**：

- AP50 95% CI：v3 [0.208, 0.485]，MiniMax [0.181, 0.483]（B=400 那一版；B=1000 的配对版见下），v3+YOLO(.7) [0.228, 0.534]；56 张的方差很大，三者重叠。
- 配对 bootstrap（同一重采样，B=1000）：MiniMax − v3 = **−0.0119**，95% CI **[−0.1035, +0.0751]**，P(Δ>0)=0.395 → **统计上分不开，不能声称 MiniMax 比 v3 强或弱**，只能说“同档略低”。

**覆盖/互补性（同一 IoU≥.5 贪心匹配）**：

| 项 | 值 |
|---|---:|
| MiniMax TP | 189 |
| 与 v3 TP 重叠 | 127 |
| 仅 MiniMax 命中（v3 未中） | **62** |
| 仅 MiniMax 命中（v3、YOLO 都未中） | **31** |
| v3 ∪ YOLO 覆盖 | 267 |
| v3 ∪ YOLO ∪ MiniMax 覆盖 | **298**（+31） |
| GLM 相对 v3∪YOLO 新增 | 0 |

- MiniMax 相对 v3 的 62 个新增 TP 分布：`commons_293` 13、`risk_057` 11、`commons_245` 9、`risk_111` 5、`commons_353` 3、`labshield_055_head` 3、`commons_345` 3、`commons_095` 2、`commons_355` 2，其余 11 张各 1。
- 相对 v3∪YOLO 仍有新增的 31 个：`commons_293` 13、`commons_245` 7、`commons_353` 2、`commons_345` 2、`risk_057` 2，其余 5 张各 1。
- 所以 MiniMax 不是“另一个 v3 的复制品”：**对密集货架/药柜图确有独立补充**；但同时也有 v3 命中而 MiniMax 漏掉的图（`commons_108` −4、`labshield_164_head` −4、`epa_mercury_jars_above_sink` −3、`commons_321` −2 等）。

## 2. 调用成功率、配置与产出

| 项 | 值 |
|---|---:|
| 图片数 | 56 |
| HTTP 200 | **56/56 = 100%**（全部首次 200，0 次 HTTP 重试） |
| JSON 解析成功 | **56/56 = 100%**（0 次解析重试、0 次 salvage 修复；56/56 `finish_reason=stop`） |
| 有框图 / 零框图 | **44 / 12**（GT>0 的 42 张里 40 张有框，2 张零框） |
| 有效框 | **620**（0 丢弃；label 全为 `"container"`；0 个坐标交换/裁边） |
| 框/图 | mean **11.07**、median 5、min 0、max 125（`commons_293`）；v3 为 567 框 mean 10.1 |
| type 分布 | reagent_bottle 326、amber_bottle 112、vial 59、flask 28、beaker 21、wash_bottle 14、plastic_bottle 14、jar 11、graduated_cylinder 7、sample_bottle 6、canister 5、test_tube 4、glass_bottle 3、cup 3；其余 7 类共 9（burette、round_bottom_flask、bucket、carboy、kettle、storage_canister、dropper_bottle 各 1） |
| confidence | min 0.48 / max 0.99 / mean 0.8226 |
| tokens | prompt 59,390 + completion 71,805（其中 reasoning 53,932；答案正文约 17,873）= **131,195** |
| 延迟 | mean **11.41 s**、median 10.74 s、max 31.20 s；串行合计 638.8 s；并发 2 墙钟 **320.7 s** |

- **图像**：原图长边 ≤1024 等比缩放、RGB JPEG q92、`data:image/jpeg;base64,...`；56 张中 7 张被缩（`extkimi_009` 1280×906→1024×725、`epa_mercury_jars_above_sink` 1280×960→1024×768、`labshield_164_head` 1280×720→1024×576、`epaextra_011` 3024×4032→768×1024、`epa_big_piney_mercury_spill` 1280×960→1024×768、`labshield_082_head` 1280×720→1024×576、`labshield_055_head` 1280×720→1024×576）。输出坐标按 `orig/sent` 比例映射回原图像素再评；发送图存 `sent/`，sha256 在 raw 行内。
- **Prompt 与 GLM 那路逐字相同**（同一份中文容器-only tight bbox 指令：只框独立容器、整瓶全形、细试管逐支、排除仪器/漏斗/冷凝管/培养皿/管架；只输出 `{"boxes":[...]}`）。预处理/解析/AP50 口径也相同 → 两条路只差模型（以及 MiniMax 需要的 `reasoning_effort`）。
- **关键配置偏离：`reasoning_effort=low`**。MiniMax-M3.1-Flash 是思考模型、`reasoning_effort=off` 会被拒（HTTP 400）。默认不传 effort 时思考极长：最初 7 张默认档里 `risk_057`、`risk_074` 各把 6000 token 全烧在 reasoning 上（content 为空，`finish_reason=length`），重试 14000 才出结果（91 s / 120 s）；`risk_104`、`commons_245` 同样 6000 用尽，重试时出现 HTTP 524/长时间挂起（已 kill）。于是**全部 56 张统一改用 `reasoning_effort=low`、`max_tokens=8000`（解析失败时重试 16000，本次未触发）重跑**，默认档前 7 行原样存档在 `archive_default_effort/` 不参与评分。`low` 档 reasoning 53,932 tokens（平均 963/张），全部 `stop`、无截断。`probe` 也试过 `medium`：同图更慢、框更少（commons_293：low 29 s/141 框 vs medium 47 s/114 框），所以统一选 low。

## 3. 框质量 / 错误分析（不是“网格幻觉”）

**框级定位质量**（每个预测对同图任意 GT 取最大 IoU）：

| | n | mean | median | ≥0.1 | ≥0.3 | ≥0.5 | ≥0.75 |
|---|---:|---:|---:|---:|---:|---:|---:|
| MiniMax | 620 | 0.3212 | 0.2740 | 64.8% | 46.6% | **30.65%** | 11.1% |
| v3 | 567 | 0.3558 | 0.3208 | 71.3% | 51.2% | 32.1% | 13.4% |

→ 与 v3 同一量级、略弱；**不是 GLM 那种 77.9% 框 IoU<0.1 的等距网格假框**。抽看的叠图（绿=GT，红=MiniMax）：`commons_293` 125 个红框大多落在货架瓶子/罐子上（密集处常宽于单瓶、GT 逐瓶更细）；`labshield_055_head` 19 框基本逐个落在容量瓶/试剂瓶/烧杯上（16 TP）；`epaextra_002`（GT=0）11 个红框落在货架小物品/纸盒上 → 对这份 GT 是 FP，但也提示该图 GT=0 可能本身是 Kimi 预标漏掉。叠图在 `overlays/overlay_{commons_293,commons_245,labshield_055_head,epaextra_002,commons_072}.jpg`。

**零框 12 张**：`commons_072`、`commons_093`（这两张 GT=1，漏）、`risk_124`、`risk_154`、`risk_163`、`extkimi_001`、`extkimi_003`、`extkimi_005`、`extkimi_009`、`extkimi_010`、`epaextra_007`、`epaextra_011`（这 10 张 GT=0，零框正确）。**GT=0 的 14 张里只有 4 张出框，共 33 个 FP**：`risk_136` 16、`epaextra_002` 11、`extkimi_004` 5、`epaextra_004` 1；其余 10 张零框。对这 14 张，`v3` 也输出 15 个框（`risk_136` 11、`extkimi_004` 3、`risk_124` 1）；`epaextra_002` 的 11 框主要是货架上的小物品/纸盒，是否容器有争议（见叠图）。

**置信度阈值（MiniMax-only，信息性）**：th=0 → .3226/620 框；th=.5 → .3226/618；th=.6 → .3226/603；th=.7 → .3218/576；th=.8 → .3116/411；th=.9 → .2151/148（precision 升到 .757 但 recall 大降）。即 0.6–0.7 可削掉约 7% 框而 AP 不降；0.8+ 开始掉点，置信度不是“高置信必对”（最高分的框里也有 FP）。

**分图 TP 变化（MiniMax − v3）**：最大增益 `commons_245` +9（11 TP、117 preds；GT 39）、`risk_057` +7（32 TP vs 25；GT 40）、`risk_111` +3、`commons_345` +3、`commons_353` +3、`commons_355` +2（v3 0 TP）、`commons_293` +1（16 vs 15 TP，但 125 vs 159 preds）。最大损失 `commons_108` −4（6 vs 10）、`labshield_164_head` −4（17 vs 21）、`epa_mercury_jars_above_sink` −3（4 vs 7）、`commons_321` −2；另有 9 张各 −1（`risk_210`、`commons_072`、`risk_164`、`commons_356`、`commons_357`、`commons_095`、`risk_104`、`risk_068`、`epa_chemicals_above_utensils`）。密集货架仍是共同瓶颈：`commons_293` 81 GT 只有 16 TP（v3 15），`commons_095` 24 GT 只有 3 TP（v3 4），`commons_245` 39 GT 11 TP（v3 2）。

## 4. 与 v3 / YOLO ens 的简单融合（探索性；权重在同一 56 张上挑）

`eval_minimax56_r819.py` 用与 r817 相同的 `anchor_union` / `greedy_weighted_union`：
- **anchor_union**：base 框全保留；extra 中 `conf≥th` 且与已保留框 IoU<.5 的才追加，分数 `min(1, conf*w)`；
- **greedy**：所有源 `conf*w` 全局排序后贪心 NMS（IoU .5），`max_det=300`。

| 融合方案（取该方案在本 56 张上的最好配置） | 最好配置 | AP50 | TP | preds | 相对各自基线 |
|---|---|---:|---:|---:|---|
| v3 anchor + MiniMax only-new | w=.7, th=0 | **0.3884** | 232 | 1021 | **+0.0518 / +52 TP**（v3: .3366/180/567） |
| v3+YOLO(.7) anchor + MiniMax only-new | w=.7, th=.7 | **0.3893** | 278 | 3963 | **+0.0220 / +28 TP**（基线 .3673/250/3633） |
| greedy v3 + YOLO(.7) + MiniMax | w=.7, th=0 | **0.4061** | 276 | 3734 | **+0.0393 / +26 TP**（greedy 基线 .3668/250/3592） |
| greedy v3 + MiniMax | w=.7, th=0 | 0.3913 | 233 | 1019 | +0.0547 / +53 TP（v3） |
| anchor v3 → MiniMax(.7) only-new → YOLO(.7) only-new | — | 0.4024 | 280 | 3983 | +0.0351 vs v3+YOLO anchor |
| （GLM 对照）v3 anchor + GLM only-new | w=.05, th=0 | 0.3366 | 180 | 707 | +0（GLM 那路） |
| （GLM 对照）v3+YOLO(.7) anchor + GLM only-new | w=.05, th=.99 | 0.3673 | 250 | 3639 | +0 |
| **反例：v3 anchor + MiniMax w=1.0** | w=1.0, th=0 | **0.2881** | 232 | 1021 | **−0.0485**（等权会掉点） |
| **反例：v3+YOLO(.7) anchor + MiniMax w=1.0** | w=1.0, th=0 | **0.2972** | 278 | 3994 | **−0.0701** |

- 权重扫描：`v3+MiniMax` anchor 的 AP50 随 w：.3→.3730、.5→.3761、.7→.3884、1.0→.2881；`v3+YOLO+MiniMax` anchor（th=.7）：.3→.3845、.5→.3863、.7→.3893、1.0→.2985；greedy 3 源：.3→.3870、.5→.3907、.7→.4061、1.0→.3784。**增益来自“MiniMax only-new + 半权（w≈.5–.7）”，等权 w=1 明显掉点**。
- 配对 bootstrap（B=1000，仅条件于已选权重，**不含权重选择带来的乐观偏差**）：anchor v3+MiniMax(.7) − v3 = **+0.0507**，95% CI **[+0.0295, +0.0692]**；greedy 3 源 − greedy 基线 = **+0.0375**，CI **[+0.0147, +0.0545]**。即在这 56 张上“加了确实更好”，但**所有 w/th 都是在这 56 张上挑的**，不能把 CI 当独立验证。
- 融合后仍未解决的：密集图 recall 低（`commons_293` 仍只有 16 TP 左右量级；总数 278 TP 距 439 还很远），precision@full 只有 .07（preds 3963）。**这只是 AP50 的小幅改善，不是可上线融合方案**。
- 对照 fusion-coordinator-r817 的 56 集结果（独立搜 best .4057 / clean 3 源 .4142 / 4 源 .4169；均 in-sample 探索）：本轮 MiniMax greedy 3 源 **.4061** 与之同一量级；但属另一次 in-sample 扫描，不应相加/当独立证据。

## 5. 与 GLM-4V-flash（另路）对比

| | MiniMax m3.1-flash | GLM-4V-flash |
|---|---:|---:|
| HTTP / 解析成功 | 56/56 / 56/56 | 56/56 / 56/56 |
| 有框图 | 44/56 | 47/56 |
| 有效框 / 均值 | 620 / 11.07 | 140 / 2.50 |
| AP50 / TP / recall | **0.3226 / 189 / 0.4305** | 0.0000 / 1 / 0.0023 |
| 框 best-IoU ≥0.5 | 30.65% | 0.71%（1/140） |
| 相对 v3∪YOLO 新增 TP | **31** | 0 |
| 简单融合 | anchor/greedy 可到 .388–.406 | 全部无增益（最好 .3366；v3+YOLO+GLM 最好 .3673 仅 +0 TP） |
| 失败性质 | 与 v3 同档；密集图召回/定位仍难 | 等距网格模板假框/局部框/空图误报；3 变体×8 图探针 0 TP |

→ 同为“廉价 VLM 旁路”，**MiniMax 的 grounding 是可用的（与 v3 同量级），GLM-4V-flash 不可用**。两条路都只是评估票，不能当人工 GT；GLM 那路的结论（不能当票、不能入融合）不适用于 MiniMax。

## 6. 结论：能否当 56 票 / 能否入融合

1. **能当 56 张独立集的“模型评估票”**：56/56 成功、AP50 .3226 与 v3 .3366 同档（配对 Δ CI 跨 0）、远高于 GLM 的 0；并且带来 62 个 v3 没有的 TP（31 个 v3∪YOLO 都没有）。可用于：GT 审计的独立第二意见、与 v3 做互补覆盖分析、或候选融合源。**不能**当人工 GT、不能作为验收/金标，也不能说它比 v3 更准。
2. **可以作融合候选，但当前只是探索性正增益**：在 v3 或 v3+YOLO 上把 MiniMax 作 only-new 追加（**w≈.7，th 0–.7**）或 greedy 3 源（w=.7）有 +0.022~+0.052 AP50、+26~+52 TP；**等权/直接并入（w=1）会掉点**。由于 w/th 是在同一 56 张上选的、GT 是未确认 AI 框，这些数字**不能当已验证的融合收益**；若要入正式融合，应先冻结 `w≈.7, only-new` 规则并在另一批（或用户确认后）数据上复验。
3. **建议给 lead**：若需要“56 票/审计票”→ 可把 MiniMax-M3.1-Flash 作为独立模型票使用（与 GLM 不同，有定位能力）；若需要“入融合”→ 列 MiniMax 为候选源（only-new, w≈.7），但标注 exploratory；不要等权并入，也不要称为验收。若要稳，可再跑一次 `minimax/minimax-m4`（本轮未跑 56 张，仅单图探针与 m3.1 几乎一致）或重复采样估方差。

## 7. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\alt_vlm\minimax56\run_minimax56_r819.py --workers 2 --reasoning-effort low --max-tokens-first 8000 --max-tokens-retry 16000
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\alt_vlm\minimax56\eval_minimax56_r819.py
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\alt_vlm\minimax56\analyze_minimax56_r819.py
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\alt_vlm\minimax56\make_overlays_r819.py
```

| 文件 | 内容 |
|---|---|
| `run_minimax56_r819.py` | CommandCode 调用（可断点续跑；同 GLM prompt/预处理；low effort；解析重试/salvage；原图坐标回映） |
| `minimax56_preds_r819.json` | 56 张预测（原图像素 xyxy、type、confidence、parse/call_ok） |
| `minimax56_eval_r819.json` | AP50 主结果、coverage、融合全网格、bootstrap、诊断、逐图 TP/pred |
| `minimax56_analysis_r819.json` | 补充：greedy 基线、box best-IoU、分图 delta、配对 bootstrap、conf sweep |
| `minimax56_raw_m31_r819.jsonl`（`raw/`） | 56 行原始响应/usage/attempts，含完整 content 与 `boxes_sent` |
| `minimax56_run_status_r819.json` | 运行状态：n_done=56、parse_ok=56、boxes=620、pending/failed=[] |
| `run_m31.log`、`sent/`（56 张 JPEG q92）、`overlays/`（5 张叠图） | 运行日志 / 送图 / 目检 |
| `archive_default_effort/` | 默认 reasoning 档的前 7 行及状态（不参与评分；说明为何选 low） |
| `_probe_r819.py/.json`、`_probe_reasoning_r819.py`、`_probe_reasoning_*.json` | 模型/effort 探针：off 被 400 拒；low/medium/high 可用；risk_104、commons_293 的 low/medium 对比 |

## 8. 边界与限制

- GT 是 **Kimi AI 预标注、未用户确认、非 gold**；`uncertain` 40 个未计入；密集货架 GT 可能过密/口径不一，GT=0 的图也可能漏标（`epaextra_002` 叠图可见货架物品）。本报告所有数字仅是“与 merged_boxes_r786 的一致程度”，**不是准确率/验收**。
- 单次运行、`temperature=0.1`、**`reasoning_effort=low`**（为可跑通与成本统一降档）；若改 effort/temperature/prompt，AP50 可能变化；未估算重复采样方差。
- 融合的 w/th 全部在同一 56 张上挑；配对 bootstrap 不含“权重选择”的不确定性 → 只能算探索性正信号，不可宣称稳定增益。
- 只写 `reports/fusion/resident_optimizer/alt_vlm/minimax56/`；未 commit；未改任何既有 GT/预测/默认配置；MiniMax 仅用于评估/审计。

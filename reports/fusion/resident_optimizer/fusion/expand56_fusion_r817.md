# 56 张独立集 无 Kimi 跨源融合诊断（r817）

> 作者：`expand56-fusion-r817`（DSH 崩溃后重派）｜时间：2026-12-21 02:05（Asia/Shanghai）
> 作用域：`reports/fusion/resident_optimizer/fusion/` 下 `expand56_fusion_r817.py`、`expand56_fusion_r817.md`、`results_r817/`
> **性质：诊断 / 探索，不是验收。** GT 是 `merged_boxes_r786` 的 AI 预标（439 container，**未用户确认、非人画**）；所有阈值/权重都是在这 56 张上选的 → 数字偏乐观，只能当"还能到哪"的上界参考，不能当 holdout 成绩。
> 无 Kimi：全程未加载任何 Kimi 框。

## 0. 一句话结论（TL;DR）

- **r808 精确复现**：VLM v3 + YOLO union5（v3 锚定 + YOLO 去重 IoU<.5，YOLO 分数 ×.7）→ **AP50 .3673，TP 250/439，preds 3633**（与 r808 逐位一致）。
- **56 张无 Kimi 最佳**（本次搜索得到，偏乐观）：4 源 WBF：v3(1.0) + yolo_union5(1.8) + gdino(1.0) + yoloWBF(0.3)，GDINO 先按 conf≥.1 且相对面积≥.15% 过滤，WBF iou=.5 / `conf_type=max` / `count_norm=True`，再**丢掉只含 GDINO 的簇** → **AP50 .4169，TP 262/439，preds 3531**（比 .3673 +4.96pt）。
- **更简单、无第 4 源的 3 源版本**：v3(1.0)+yolo_union5(1.4)+gdino(.15)，同样 drop 规则 → **.4142，TP 257，preds 3563**；精调版（wy1.6,wg.7,area .15%）→ **.4161，TP 260，preds 3535**。
- **只用两源 WBF（v3 + yolo_union5）**：wy=1.3 → .4023（与 `fusion-coordinator-r817` 独立结果完全一致）；wy=1.4/1.5 → **.4057，TP 261，preds 3611**。WBF 本身就比 anchor-union 的 .3673 高 +3.84pt。
- **GDINO 有没有价值**：有，但**只在 WBF 共识里**（+0.85~1.04pt）。它不是靠"补新框"：
  - 单独：AP50 .2254、TP 257（比 v3 的 180、YOLO 的 241 都多），但 **preds 16741**，precision@full 仅 **1.54%**；conf≥.1 时 TP 217 / preds 2156（10.1%）；再加相对面积≥.12% → TP 216 / preds 1714（12.6%，AP .2269）。
  - 它确实有 30 个 v3∪YOLO 都没匹配到的 GT（全 conf），但其中仅 5 个 conf≥.1、2 个≥.2、1 个≥.3。
  - 在 r808 anchor 协议下直接"只加不重复的 GDINO 框"：.3673 → **.3684（+0.11pt）**，preds 3633→5738；greedy union 下 .3668 → **.3696（+0.28pt）**。**基本没用**。
  - 在 WBF 里：GDINO-only 簇 475 个、**0 个 TP**，全是 FP；丢掉它们反而 **.4115 → .4142（+0.27pt）**。GDINO 的价值是**给已有的 v3+YOLO 簇投第三票**（`gdino+v3+yolo` 簇 282 个、164 TP、P=58.2%，远高于 `v3+yolo` 的 11.3%），而不是独立出框。
  - 配对 bootstrap（按图重采样 500 次，近似）：3 源 clean 相对两源 +0.78pt，95% CI **−0.35 ~ +2.00pt**，P(diff>0)=0.90 → **方向为正但不显著**。

## 1. 数据、源与口径

GT：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 图，439 `container`；另有 4 heat 不在本次范围）。

| 源 | 文件 | 56 张上的框数 | 单源 AP50 / TP |
|---|---|---|---|
| VLM v3（容器专项） | `reports/fusion/vlm_bbox_expand56_r800/v3_part*.json`（8 个 part，56/56 图） | 567 | .3366 / 180 |
| YOLO union5（r808 口径） | `yolo_rescue/preds56/coco_{yolo26l,26m,26x,11x,11l}_core5_640.json` → `union_nms(thr=.5)` | 3457 | .2802 / 241 |
| YOLO top5 WBF（第 4 源候选） | 同上 5 份 preds → `WBF(max, iou=.5)` | 3411 | .2877 / 241 |
| GDINO-tiny-short | `openvocab/preds56/gdino_tiny_short_800.json` | 16741 | .2254 / 257 |

- 已扫描 `reports/fusion/**` 下所有 56-item JSON：除上述外**没有**其它 56 张 openvocab 预测；`openvocab/preds/owlv2_base_default_tile2_hi.json` 等均为 pilot15（15 项），**未使用**。
- 口径与 `expand56_cross_family_r808.py` 相同：全部映射为单类 `container`，按 conf 降序贪心 IoU≥.5 匹配，全点插值 AP50（非 101 点）。
- 所有融合都是全局参数，没有逐图规则。

## 2. r808 基线精确复现

| 配置 | AP50 | TP/439 | preds |
|---|---|---|---|
| v3 | .3366 | 180 | 567 |
| yolo union5 | .2802 | 241 | 3457 |
| v3 + yolo union5，anchor w=1.0 | .3451 | 250 | 3633 |
| **v3 + yolo union5，anchor w=0.7** | **.3673** | **250** | **3633** |
| 同上 w=0.5 / w=0.3 | .3663 / .3660 | 250 | 3633 |
| greedy union v3 + yolo(.7)，NMS .5 | .3668 | 250 | 3592 |
| v3 + yoloWBF（单族 WBF 聚合），anchor w=.7 | .3724 | 251 | 3412 |

→ 复现成功，r808 报告里的 .3673 / TP250 / preds3633 与本次完全一致。

## 3. GDINO 单独：TP 多，FP 更多

| GDINO 版本 | AP50 | TP | preds | precision@full |
|---|---|---|---|---|
| 原样（conf≥.001） | .2254 | 257 | 16741 | 1.54% |
| conf≥.02 | .2254 | 256 | 11205 | 2.28% |
| conf≥.05 | .2243 | 243 | 5099 | 4.77% |
| conf≥.1 | .2202 | 217 | 2156 | 10.06% |
| conf≥.2 | .2073 | 186 | 689 | 27.0% |
| conf≥.3 | .1225 | 95 | 193 | 49.2% |
| conf≥.05 + 面积≥.10% | **.2308** | 243 | 4250 | 5.72% |
| conf≥.1 + 面积≥.12% | **.2269** | 216 | 1714 | 12.60% |
| conf≥.2 + 面积≥.10% | .2117 | 186 | 645 | 28.84% |

- GDINO 的 TP 数（257）确实最高，但 16741 框里 98.5% 是 FP；**相对面积≥.1% 的预过滤**能把 AP 从 .2202 拉到 .2258（conf≥.1），是个便宜的降 FP 手段（全局规则，非逐图）。
- 覆盖（贪心匹配）：v3 180、YOLO 241、v3∪YOLO 267、GDINO 257；GDINO 对 v3∪YOLO **新增 30 个 GT**（union 297/439）；但这 30 个新 TP 的 conf 多数极低：仅 5 个 ≥.1、2 个 ≥.2、1 个 ≥.3（最高 .3004）。

## 4. 原 r808 协议下加 GDINO：几乎没用

**A. anchor-union（v3 全保留 + yolo(.7) 去重，再 + GDINO 只加不重复框，分数=conf×w）**，th × w 网格 top：

| th | w | AP50 | TP | preds |
|---|---|---|---|---|
| .05 | .1 | **.3684** | 268 | 5738 |
| .3 | .3/.5/1.0 | .3683 | 252 | 3669 |
| .001 | .1 | .3681 | 276 | 12071 |
| .02 | .1 | .3681 | 274 | 9129 |

→ 最好 .3684，仅比 .3673 **+0.11pt**；代价是 preds 从 3633 涨到 5738。th=.3 时只多 2 个 TP。

**B. weighted greedy union（v3×1.0 + yolo×.7 + GDINO×w，NMS .5）**：基线 .3668 → 最好 **.3696**（th=.05, w=1.0；TP265，preds5323），**+0.28pt**。th=.001,w=1.0 时 TP 269 但 preds 11514。

→ 结论：在非 WBF 的加框式融合里，GDINO 的 30 个新 TP 被大量低分 FP 淹没，**AP 收益 ≤0.3pt，可视为噪声**。

## 5. 关键转折：WBF 跨源融合

`fusion-coordinator-r817` 同时发现：把 v3 与 yolo_union5 用 **WBF**（不是 anchor/greedy 并集）直接融，56 上能到 .4023。本脚本独立实现同一 WBF（ZFTurbo 式：按 raw conf 排序、与已融合框 IoU≥thr 入簇、conf=max/avg/weighted、`count_norm=True` 即 ×min(n,K)/K）复核：

**WBF 两源 v3 + yolo_union5（iou=.5, conf_type=max, count_norm=True）**

| w_yolo | AP50 | TP | preds |
|---|---|---|---|
| 1.0 | .3950 | 257 | 3604 |
| 1.2 | .4001 | 259 | 3607 |
| **1.3** | **.4023** | 259 | 3610 | ← 与 coordinator 的 .4023 完全一致 |
| **1.4** | **.4057** | 261 | 3611 |
| 1.5 | .4057 | 261 | 3612 |
| 1.6 | .4047 | 261 | 3612 |

→ 两源 WBF 的简单赢法：**.4057 / TP261 / preds3611**（比 anchor .3673 高 +3.84pt）。`conf_type=weighted` 更差（.3911 @wy1.3）；iou .45/.55 也更差。

**WBF 3 源：v3(1.0) + yolo_union5(1.4) + GDINO(wg)，GDINO 预过滤 + 是否 drop GDINO-only 簇**

| GDINO 预过滤 | wg | 不 drop AP / TP / preds | drop GDINO-only AP / TP / preds |
|---|---|---|---|
| conf≥.1, area≥.15% | .7 | .4129 / 260 / 3982 | **.4158 / 260 / 3535** |
| conf≥.1, area≥.15% | .5 | .4117 / 259 / 3985 | .4146 / 259 / 3538 |
| conf≥.1, area≥.15% | .15 | .4115 / 257 / 4014 | .4143 / 257 / 3566 |
| conf≥.1, area≥.12% | .15 | **.4115** / 257 / 4038 | **.4142** / 257 / 3563 |
| conf≥.1, area≥.12% | .7 | .4077 / 260 / 4004 | .4105 / 260 / 3530 |
| conf≥.1, area≥.10% | .15 | .4097 / 257 / 4049 | .4123 / 257 / 3557 |

（网格完整 5×5 见 `results_r817/summary_r817.json → wbf_3src_grid`。）

**命名配置一览（全部 WBF iou=.5, max, count_norm=True；除两源外均 drop GDINO-only 簇）**

| 配置 | AP50 | TP/439 | preds | vs .3673 |
|---|---|---|---|---|
| r808 复现：v3 + yolo union5 anchor w=.7 | .3673 | 250 | 3633 | — |
| WBF 两源：v3(1.0)+yoloU5(1.3) | .4023 | 259 | 3610 | +3.50pt |
| WBF 两源：v3(1.0)+yoloU5(1.4) | .4057 | 261 | 3611 | +3.84pt |
| WBF 3 源 no-drop：v3(1.0)+U5(1.4)+GDINO(.15)，th.1/area .12% | .4115 | 257 | 4038 | +4.42pt |
| **WBF 3 源 clean（drop）：**v3(1.0)+U5(1.4)+GDINO(.15)，th.1/area .12% | **.4142** | 257 | 3563 | +4.69pt |
| **WBF 3 源 refined（drop）：**v3(1.0)+U5(1.6)+GDINO(.7)，th.1/area .15% | **.4161** | 260 | 3535 | +4.88pt |
| **WBF 4 源 refined（drop）：**v3(1.0)+U5(1.8)+GDINO(1.0)+yoloWBF(.3)，th.1/area .15% | **.4169** | 262 | 3531 | **+4.96pt** |

4 源小网格 top（wy × wg × wb，全部 drop）：.4169 (1.8,1.0,.3) / .4164 (1.6,.7,.3) / .4155 (1.6,1.0,.2) / .4150 (1.8,1.0,.2) / .4149 (1.6,.5,.3)。

**非常小的增量**：3 源 clean .4142 → refined .4161（+0.19pt）→ 4 源 .4169（+0.08pt）；这些都在噪声量级（bootstrap 单配置 95% CI 约 ±18pt 绝对值）。**如果只想要一个稳妥、好解释的结论，建议报 WBF 两源 .4057（或 3 源 clean .4142）；.4169 只是"搜索到的最好"**。

## 6. 各源贡献（消融，统一 WBF max/count_norm/iou=.5；GDINO 用 conf≥.1+area≥.12% 过滤版）

| 组合 | AP50 | TP | preds |
|---|---|---|---|
| v3 单独 | .3366 | 180 | 567 |
| yolo_union5 单独 | .2802 | 241 | 3457 |
| GDINO 过滤后单独 | .2269 | 216 | 1714 |
| v3 + GDINO (wg1.5) | .3788 | 227 | 1633 |
| yolo + GDINO (wg.6) | .3084 | 247 | 3846 |
| **v3 + yolo (wy1.4)** | **.4057** | **261** | **3611** |
| v3 + yolo + GDINO (wy1.4,wg.15) no-drop | .4115 | 257 | 4038 |
| v3 + yolo + GDINO (wy1.4,wg.15) drop-GDINO-only | **.4142** | 257 | 3563 |

- 单看两两：v3+GDINO .3788 远低于 v3+yolo .4057；yolo+GDINO .3084 也低 → **GDINO 不能替代 YOLO，只能当第三票**。
- 3 源相对两源：+0.58pt（no-drop，代价 +427 preds）或 +0.85pt（drop GDINO-only，preds 少 48）。
- 4 源相对 3 源：只有 +0.08pt → yoloWBF 臂基本是重复信息，**不建议为它加复杂度**。

## 7. GDINO 到底有没有价值？（重点）

3 源 clean 配置（.4142，TP257，preds3563）的 WBF 簇来源构成（按最终贪心匹配归因）：

| 簇来源 | 簇数 | TP | precision |
|---|---|---|---|
| yolo | 2400 | 29 | 1.2% |
| gdino+yolo | 596 | 40 | 6.7% |
| **gdino+v3+yolo** | 282 | **164** | **58.2%** |
| v3 | 221 | 15 | 6.8% |
| v3+yolo | 53 | 6 | 11.3% |
| gdino+v3 | 11 | 3 | 27.3% |
| **gdino（仅 GDINO）** | **475** | **0** | **0.0%** ← 全部丢掉 |

4 源 best 同样：GDINO-only 簇 443 个、**0 TP**；`gdino+v3+yolo+yoloWBF` 264 簇 / 160 TP / 60.6%。

解读：
1. **GDINO 单独是"高召回、极低精度"**：TP 257（59% GT）但 16741 框，90%+ 的框分数 <0.05；它找到的 30 个独有 GT 几乎都在低分区。直接加框 = 引入海量 FP，收益 ≤0.3pt。
2. **GDINO 与 v3/YOLO 同时命中时，是极强的确认信号**：`gdino+v3+yolo` 簇 P=58.2%，把这类簇的 `count_norm` 从 2/3 提到 1.0，相当于给真阳簇涨分；`gdino+yolo` 的 P 也从 1.2% 升到 6.7%。这是 WBF 里 +0.85pt 的全部来源。
3. **只含 GDINO 的簇 0 TP**：所以"只把 GDINO 新框加进来"是负收益；正确用法是 **GDINO 只做 consensus / conf 加权，不出独立框**（drop 规则）。
4. **统计上不显著**：bootstrap 500 次（按图重采样，预计算 TP flag 的近似法）：两源 .4171（95% CI .261–.624），3 源 clean .4249（CI .268–.629），差值均值 **+0.78pt**，95% CI **−0.35 ~ +2.00pt**，P(diff>0)=0.90。方向一致为正，但在 56 图/439 框上只能算"值得保留的弱信号"。
5. 若要在 pilot15（用户确认 GT）上确认，需用同一 WBF 配置（wy∈[1.3,1.6]、wg∈[.15,.7]、GDINO 预过滤 + drop）复跑；**本次没有在 pilot15 上跑**（不在 56 任务范围）。

## 8. 结论与建议

- **56 张无 Kimi 最佳**：`.4169 / TP262 / preds3531`（4 源 WBF refined，drop GDINO-only；参数见 §5）。
- **推荐对外口径（保守）**：r808 基线 `.3673 / TP250`；WBF 两源 `.4057 / TP261`；如加 GDINO，3 源 `.4142 / TP257`（clean）或 `.4161 / TP260`（refined）。
- **GDINO 的价值判断**：作为独立检测器**不值**（TP257 但 1.5% 精度）；作为 **WBF 第三票/确认信号**有一点价值（+0.85~1.04pt，不显著）；**只可强化共识，不可独立新增框**（GDINO-only 簇 0 TP）。
- 所有数字都是 **AI 预标 GT + 在 56 上调参** 的探索结果，不是验收，不能写进"稳定 80%"；要验收需用户确认的 gold 与未参与调参的 holdout。
- 局限：bootstrap 用预计算 TP flag 的近似法；未做 pilot15 交叉验证；未重跑其它 openvocab（OWLv2/OWL-ViT 等只有 pilot15 预测）；未做多 seed 稳定性检验。

## 9. 复现与文件

```
cd reports/fusion/resident_optimizer/fusion
python expand56_fusion_r817.py            # 46s；输出 results_r817/
```
（用系统 python 即可；本脚本只依赖 numpy，不加载 YOLO 权重、不调 API、不写本目录外任何文件。）

| 文件 | 说明 |
|---|---|
| `expand56_fusion_r817.py` | 最终脚本：复现基线 / GDINO 单独与覆盖 / anchor+greedy+WBF 网格 / 消融 / composition / bootstrap / best preds |
| `results_r817/summary_r817.json` | 全量结果（baseline、gdino_standalone、coverage、网格、contributions、composition、bootstrap、best、named） |
| `results_r817/best_preds_r817.json` | 4 源 best 的逐图框（xyxy/conf/src），可复核 |
| `results_r817/rows_wbf_r817.json` | WBF 两源 / 3 源 / 4 源网格明细 |
| `run_r817_final.log` | 最终脚本运行日志 |
| `_stage2..8_r817.py` / `stage*.log` | 探索过程（WBF 发现、drop 规则、精调、composition、bootstrap）；可删 |
| `results_r817_nokimi/`、`fusion_nokimi_r817.py` | 由 `fusion-coordinator-r817` 写入（pilot15 无 Kimi 搜索 + 56 种子），本报告仅引用其 56 两源 .4023 并做了独立复算一致 |

**交叉验证记录**：`fusion-coordinator-r817` 的 56 两源 WBF（v3=1.0, yolo_union50=1.3, max, count_norm, iou .5）= .4023；本脚本用独立实现（`wbf_sources`）复算 = .4023（TP259, preds3610），完全一致；随后本轮把 w_y 推到 1.4 得到 .4057，并把 GDINO 作为第三票加入得到 .4142~.4169。

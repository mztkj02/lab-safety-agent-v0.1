# r844 — 框外扩 `expand_px` 三口径泛化验证 + 可选接入

- 日期：2026-12-21 · 执行：`bbox-expand-r844`
- 范围：只写 `reports/fusion/resident_optimizer/bbox_detect/expand_r844/`；小改 `src/bbox_fusion.py` + `configs/fusion_sources.json`；新增 `tests/test_bbox_expand_r844.py`。**未改 `app/server.py`、`ui/index.html`，未 commit。**
- 所有数字都是**探索性**：56 / pilot15 是已被调参用过的 in-sample 集合，fresh60 没有 gold；**都不是盲测、不是验收**。

---

## 0. 结论（TL;DR）

| 口径 | 基线 AP / TP | 该口径 in-sample 最优 k | 最优点 AP / TP | ΔAP | 稳健性判断 |
|---|---:|---:|---:|---:|---|
| 56 全量（439 GT） | .4674 / 255 | **+3** | **.4852 / 276** | **+1.78pt** | 正，但 **100% 来自 4 张 dense 图**；52 clean 持平；+4 即崩 |
| 56 → 52 clean（284 GT） | .6954 / 225 | +3 | .6956 / 225 | +0.02pt | **持平**（TP 不变） |
| pilot15（71 GT） | .8451 / 63 | **+1** | **.8543 / 64** | **+0.92pt** | 峰值在 +1；**+3 为 .8258（−1.93pt）**；+4 崩到 .7274 |
| fresh60：DS→Kimi-ref | .4434 / 343 | **+4**（+3 次之） | **.4917 / 373** | **+4.83pt** | 正；bootstrap CI 不含 0 |
| fresh60：Kimi→DS-ref | .4339 / 345 | **0** | .4339 / 345 | — | **反向全负**；+3 .3872（−4.67pt，CI<0） |

**一句话：外扩不是通用增益，没有一致的通用 k。**

1. **只在一个方向成立**：fresh60 的 DS→Kimi 大涨（+3 .4877 / +4 .4917），但完全对称的 Kimi→DS 从 +1 起就一路下跌（+3 .3872 / +4 .3666，CI 显著为负）。所以「外扩是真信号」只在**参照框比预测框更松**时成立；它是一个**跨标注风格对齐**效应，不是普适的框精度提升。
2. **56 的 +1.78pt 是 dense4 假象级集中**：52 clean 上 .6954→.6956（TP 225→225），而 4 张 dense 图 .0596→.0771（TP 30→51）；仅 `commons_245` 一张就 +19 TP。`commons_293/245/095/risk_164` 正是明列的 4 张 GT 审计问题图。+4 时 52 clean 掉到 .6422，全量掉到 .4502。
3. **pilot15 不支持 +3**：最优是 +1（.8543，TP 63→64），+2 .8463（持平），+3 .8258（−1.93pt，TP 净 0 但 1 换 1、排序变差），+4 .7274。
4. **1.03× scale 也不一致**：56 +.0014、52 −.0005、pilot15 +.0093、DS→Kimi +.0137、Kimi→DS −.0132 —— 同样不对称，救不了通用性。
5. **建议：默认关闭（`post_expand_px = 0`）。** 三个口径没有共同正向的 k。若只看 5 个 view 的等权平均，k=1 是唯一均值正（+.0045，3 正 2 负），k=3 均值 −.0007（3 正 2 负），k=4 起大幅为负（−.0414）。这点均值不足以支撑默认开启，而且 52 clean 与 Kimi→DS 明确为负。
6. **已提供 opt-in 接入（默认行为不变）**：`expand_boxes()`、`fuse_wbf/fuse_union_nms/fuse_sources(..., expand_px=, image_sizes=)`、config `defaults.post_expand_px=0.0`；新测试 11 项全过。若将来在**预注册**的「预测框系统性偏紧」场景里还想吃这口，可用 k=1（最不坏）或 k=3（56 dense / DS→Kimi 的峰值带），但必须当假设去盲测，不能写成通用后处理。

> **与 lead / sam_r838 旧数字的读数口径差异（重要）**：任务要求按原图边界 **clip**，本报告主表都是 clipped。之前 lead 的 fresh60 +3 .4852 / +4 .4877 / +5 .4809 与 sam_r838 的 56 +3 .4838 是 **不 clip** 的；对应到本报告的 clipped 数是 fresh60 DS +3 **.4877** / +4 **.4917** / +5 **.4853**，56 +3 **.4852**。不 clip 全表见 §7，完全复现旧数字，趋势结论不变（逐位对比：unclipped DS +3 .4852、+4 .4877、+5 .4809 TP 370；56 +3 .4838）。

---

## 1. 协议与数据

| 口径 | 预测（preds） | 参照 / GT | 规模 |
|---|---|---|---|
| 56 全量 | `results_kimi56_r837/best_preds_56_kimi_r837.json`（r837 含 Kimi 最佳融合，1424 框） | `independent_bbox_expand_r786/merged_boxes_r786.json`（439 container；**Kimi Code AI 预标注，非 gold**） | 56 图 |
| 52 clean | 同上，剔 `commons_293, commons_245, commons_095, risk_164` | 同上剔除 | 52 图 / 284 GT |
| pilot15 | 当前 config 默认（含 Kimi 最佳）走 `bf.fuse_sources()` 的输出：`deepseek_vlm(1.5) + owlv2(1.0,.18) + vlm_v3(.6,.45) + kimi_vlm(1.0,.45)`，wbf / max / iou .46 / count_norm | `data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`（71 container；用户确认的 Kimi 预标注） | 15 图 |
| fresh60 DS→Kimi | fresh60 `bbox_part1..4.json`（DeepSeek V4.1 Flash，600 框） | fresh60 `kimi_bbox_part1..4.json`（Kimi K3.1 Pro，647 框） | 60 图，无 gold |
| fresh60 Kimi→DS | Kimi 647 框 | DS 600 框 | 60 图，无 gold |

- **变换**：`expand_px = e` 表示**四边各外扩 e 像素**，`[x1−e, y1−e, x2+e, y2+e]`，**clip 到原图 `[0,W]×[0,H]`**；`scale s` 表示以框中心为中心、宽高各 ×s（等效于每边 `(s−1)/2` 相对量），同样 clip。原图尺寸用 GT/标注里的 `width/height`，并已用 PIL 对 56+15+60 全部 131 张实际文件核对**零不一致**。
- **指标**：与 r817/r837 相同——`bbox_fusion.compute_ap50`，class-agnostic container，conf 降序贪心匹配 IoU≥.5，all-point 插值 AP50，不设 conf 截断。基线与旧报告完全对齐：56 .4674/TP255/preds1424；52 .6954/TP225/preds759；pilot15 .8451/TP63/preds252；fresh60 DS→Kimi .4434/TP343、Kimi→DS .4339/TP345。
- **bootstrap**：图像级 paired bootstrap（同一重采样上算两配置的 AP 差），B=2000，seed=844。**它不校正「在同一批数据上挑 k」的选择偏差**，只给已选对比的抽样波动。
- **graph**：`{0,1,2,3,4,5,6,8}` px；scale `{1.01,…,1.05}`。

---

## 2. 主表（clip 到原图边界）

### 2.1 56 全量 与 52 clean

| k (px) | 56 AP | TP | ΔAP | 52 clean AP | TP | ΔAP |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | .4674 | 255 | — | .6954 | 225 | — |
| 1 | .4711 | 262 | +.0037 | .6924 | 225 | −.0030 |
| 2 | .4769 | 269 | +.0095 | .6943 | 226 | −.0011 |
| **3** | **.4852** | **276** | **+.0178** | **.6956** | **225** | **+.0002** |
| 4 | .4502 | 267 | −.0172 | .6422 | 216 | −.0532 |
| 5 | .3812 | 239 | −.0862 | .5503 | 196 | −.1451 |
| 6 | .3281 | 218 | −.1393 | .4820 | 182 | −.2134 |
| 8 | .2344 | 168 | −.2330 | .3534 | 149 | −.3420 |

**读法**：+3 的 +1.78pt 全在 4 张 dense 图（见 §4.3）；52 clean 几乎是一条平线（+3 仅 +0.02pt），k≥4 立刻显著变差。+3 与 +4 之间只差 1px，AP 却从 .4852 掉到 .4502 —— 峰值非常尖、极脆。

### 2.2 pilot15（r836 默认含 Kimi 配置）

| k (px) | AP | TP | ΔAP |
|---:|---:|---:|---:|
| 0 | .8451 | 63 | — |
| **1** | **.8543** | **64** | **+.0092** |
| 2 | .8463 | 64 | +.0012 |
| 3 | .8258 | 63 | −.0193 |
| 4 | .7274 | 59 | −.1177 |
| 5 | .7220 | 58 | −.1231 |
| 6 | .6881 | 56 | −.1570 |
| 8 | .5055 | 45 | −.3396 |

**读法**：峰值在 **+1**；+3 已明确为负（−1.93pt）。+3 时 TP 总数仍 63，但 GT 级换血 1 进 1 出、排序变差，所以 AP 降。pilot15 的 GT 与 Kimi 票同源（Kimi 预标注经用户确认），再一次支持「参照/GT 越接近 Kimi 风格，外扩越无益」。

### 2.3 fresh60 跨家族互证（两个方向）

| k (px) | DS→Kimi AP | TP | ΔAP | Kimi→DS AP | TP | ΔAP |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | .4434 | 343 | — | .4339 | 345 | — |
| 1 | .4637 | 357 | +.0203 | .4261 | 340 | −.0078 |
| 2 | .4765 | 364 | +.0331 | .4029 | 330 | −.0310 |
| 3 | .4877 | 372 | +.0443 | .3872 | 319 | −.0467 |
| **4** | **.4917** | **373** | **+.0483** | .3666 | 308 | −.0673 |
| 5 | .4853 | 370 | +.0419 | .3407 | 294 | −.0932 |
| 6 | .4836 | 368 | +.0402 | .3199 | 281 | −.1140 |
| 8 | .4604 | 351 | +.0170 | .2740 | 244 | −.1599 |

**读法**：这不是两个独立验证，而是同一批 60 张图的**镜像**：DS 框紧、Kimi 框松，外扩把 DS 推向 Kimi 就涨，把 Kimi 推向 DS 就跌。**只要有一组「GT/参照比预测松」就涨、反向就跌 → 没有无条件的通用 k。** 若只看 DS 方向会误以为「+3/+4 通用有效」。

### 2.4 中心缩放（scale）——也不行

| scale | 56 全量 | 52 clean | pilot15 | DS→Kimi | Kimi→DS |
|---:|---:|---:|---:|---:|---:|
| 1.01 | .4685 / 256 | .6954 / 225 | .8543 / 64 | .4465 / 346 | .4260 / 341 |
| 1.02 | .4666 / 256 | .6914 / 224 | .8543 / 64 | .4508 / 348 | .4207 / 337 |
| 1.03 | .4688 / 257 | .6949 / 225 | .8543 / 64 | .4571 / 351 | .4207 / 337 |
| 1.04 | .4669 / 257 | .6926 / 225 | .8543 / 64 | .4633 / 353 | .4182 / 336 |
| 1.05 | .4649 / 256 | .6893 / 224 | .8543 / 64 | .4672 / 356 | .4169 / 336 |

scale 1.03 在 56 只 +.0014、52 −.0005、pilot15 +.0093、DS→Kimi +.0137、Kimi→DS −.0132 —— 与 px 同样方向分裂不是 scale 能修的；而且对 56 的 +.0014 远小于 px+3 的 +.0178（尽管后者靠 dense4）。**不推荐用 1.03× 替代 px。**

---

## 3. Bootstrap（图像级 paired，B=2000，seed=844）

| 口径 | 对比 | ΔAP | 95% CI | p(Δ>0) |
|---|---|---:|---|---:|
| 56 全量 | px2 vs 0 | +.0095 | [−.0141, +.0286] | .801 |
| 56 全量 | px3 vs 0 | +.0178 | [−.0235, +.0641] | .760 |
| 56 全量 | px4 vs 0 | −.0172 | [−.0674, +.0350] | .239 |
| 56 全量 | px5 vs 0 | −.0862 | [−.1598, −.0168] | .006 |
| 52 clean | px2 vs 0 | −.0011 | [−.0264, +.0229] | .488 |
| 52 clean | px3 vs 0 | +.0003 | [−.0413, +.0415] | .508 |
| 52 clean | px4 vs 0 | −.0532 | [−.0980, −.0062] | .015 |
| pilot15 | px2 vs 0 | +.0013 | [−.0062, +.0044] | .580 |
| pilot15 | px3 vs 0 | −.0193 | [−.0751, +.0151] | .320 |
| pilot15 | px4 vs 0 | −.1177 | [−.2361, +.0000] | .025 |
| DS→Kimi | px2 vs 0 | +.0331 | [+.0052, +.0647] | .991 |
| DS→Kimi | px3 vs 0 | +.0444 | [+.0121, +.0795] | .997 |
| DS→Kimi | px4 vs 0 | +.0483 | [+.0091, +.0881] | .993 |
| DS→Kimi | px5 vs 0 | +.0420 | [+.0008, +.0872] | .979 |
| Kimi→DS | px2 vs 0 | −.0310 | [−.0700, +.0014] | .029 |
| Kimi→DS | px3 vs 0 | −.0467 | [−.0866, −.0108] | .005 |
| Kimi→DS | px4 vs 0 | −.0673 | [−.1131, −.0259] | .000 |
| Kimi→DS | px5 vs 0 | −.0932 | [−.1479, −.0416] | .000 |

scale 1.03 vs 0 的 CI：56 +.0014 [−.0011,+.0040]；52 −.0005 [−.0016,+.0000]；pilot15 +.0093 [+.0000,+.0187]（15 张、1 TP 换血，离散）；DS +.0137 [−.0032,+.0392]；Kimi −.0132 [−.0257,−.0035]。

**要点**：
- 56 的 px3 +.0178 **CI 跨 0**（p_gt0=.760）—— 不能称显著；它是密集坏 GT 图上 +19 TP 的集中效应。
- pilot15 px3 −.0193 CI 跨 0（仅 15 图），但已从「+3 一致有益」的反面证据：点估计明确为负，且 +4 强负。
- fresh60 两方向都「显著」：DS→Kimi 的 px2–5 CI 全 >0；Kimi→DS 的 px2–5 CI 全 <0（px2 上界刚触 0）。**同一现象在两个方向同时显著，恰恰说明它测的是标注松紧差，不是普适框质量。**
- 所有 CI 都**没有校正挑 k 的乐观偏差**；in-sample 峰值的真实泛化增益只会更小。

---

## 4. 机制诊断：为什么只在一个方向涨？

### 4.1 框大小 & 匹配对的面积比（GT/ref 面积 ÷ pred 面积）

| 集合 | n | 中位 W | 中位 H | 中位面积 | 平均面积 |
|---|---:|---:|---:|---:|---:|
| 56 GT（Kimi 预标） | 439 | 21.0 | 48.0 | 943 | 4443 |
| 56 preds | 1424 | 15.3 | 31.5 | 464 | 4157 |
| pilot15 GT（Kimi 预标） | 71 | 47.0 | 87.0 | 3995 | 37588 |
| pilot15 preds | 252 | 37.9 | 57.4 | 2231 | 27854 |
| fresh60 DS 框 | 600 | 46.0 | 90.0 | 4144 | 45817 |
| fresh60 Kimi 框 | 647 | 48.0 | 100.0 | 4788 | 46766 |

| 口径 | 基线 TP | GT/Pred 面积比 q25 / **中位** / q75 | GT 比 pred 大的对数 |
|---|---:|---|---:|
| 56 全量 | 255 | .917 / **1.036** / 1.194 | 151 / 255 |
| 52 clean | 225 | .909 / **1.022** / 1.164 | 129 / 225 |
| pilot15 | 63 | .929 / **1.020** / 1.169 | 37 / 63 |
| **DS→Kimi** | 343 | **1.018 / 1.146 / 1.342** | **269 / 343** |
| **Kimi→DS** | 345 | **.744 / .868 / .983** | **74 / 345** |

**DS 的框系统性比 Kimi 紧约 13–15%（面积）**——这与「DS 框整体中位面积 4144 vs Kimi 4788」一致。于是：
- DS 预测 → Kimi 参照：外扩是在补 DS 的「紧」→ 涨；
- Kimi 预测 → DS 参照：Kimi 本来就比 DS 松，再外扩只会更超 → 跌；
- pilot15：预测（含 Kimi 票）与 Kimi 系 GT 中位面积比 1.02，几乎已对齐 → 只有 +1 微涨，+3 起跌。
- 56：中位比 1.036 略偏松（pred 略小），但 52 clean 上这点余量不足以变成 TP；+3 的爆发来自 dense4 的坏 GT/密集场景（见 4.3）。

### 4.2 按 GT 尺寸分桶（√面积，TP 数）

| 口径 | GT 尺寸桶 | GT 数 | TP k0 | TP k3 | Δk3 | TP k4 | Δk4 |
|---|---|---:|---:|---:|---:|---:|---:|
| 56 全量 | <20 | 51 | 14 | 12 | −2 | 11 | −3 |
| 56 全量 | 20–40 | 240 | 106 | 131 | **+25** | 123 | +17 |
| 56 全量 | 40–80 | 94 | 82 | 80 | −2 | 80 | −2 |
| 56 全量 | 80+ | 54 | 53 | 53 | 0 | 53 | 0 |
| DS→Kimi | <20 | 18 | 1 | 1 | 0 | 0 | −1 |
| DS→Kimi | 20–40 | 131 | 30 | 41 | +11 | 43 | +13 |
| DS→Kimi | 40–80 | 224 | 115 | 124 | +9 | 124 | +9 |
| DS→Kimi | 80+ | 274 | 197 | 206 | +9 | 206 | +9 |
| Kimi→DS | <20 | 12 | 1 | 2 | +1 | 1 | 0 |
| Kimi→DS | 20–40 | 140 | 37 | 21 | **−16** | 15 | −22 |
| Kimi→DS | 40–80 | 192 | 113 | 105 | −8 | 102 | −11 |
| Kimi→DS | 80+ | 256 | 194 | 191 | −3 | 190 | −4 |

- 56 的净 +21 全部来自 20–40px 的 +25（`commons_245` 一张 +19，见 4.4）；<20 和 40–80 都是负，80+ 不变。**不是全局尺度收益，而是小框密集区的局部现象。**
- pilot15 在 k3 所有桶净变化都是 0（仅 20–40 的 k4 −4）。
- DS→Kimi 各尺寸都 +9~+13（全尺度松紧差）；Kimi→DS 在 20–40 最伤（−16）。

### 4.3 dense4 vs 52 clean（56 的增益来源）

| 子集 | 图数 | GT | k=0 AP / TP | k=3 AP / TP | k=4 AP / TP |
|---|---:|---:|---:|---:|---:|
| 52 clean | 52 | 284 | .6954 / 225 | .6956 / 225 | .6422 / 216 |
| dense4 | 4 | 155 | .0596 / 30 | .0771 / 51 | .0770 / 51 |
| 全 56 | 56 | 439 | .4674 / 255 | .4852 / 276 | .4502 / 267 |

dense4（`commons_245, commons_293, commons_095, risk_164`）正是 `kimi56_decomp_r828` 与 GT 审计点名的 **4 张坏 GT/难图**。56 全量 +3 的 +21 TP 中，+19 来自 `commons_245`；+3 的 AP 曲线在 52 clean 上是平的。**把 56 的 +1.78pt 当通用证据 = 把坏 GT 图上的过框当成精度提升。**

### 4.4 逐图集中度 & TP 换血（k=3）

| 口径 | 逐图净 TP：正 / 负 | 净 TP 合计 | 主要正贡献图 | 主要负贡献图 | GT 级 TP 换血（k3） |
|---|---|---:|---|---|---|
| 56 全量 | +30（9 图）/ −9（4 图） | +21 | commons_245 +19、commons_353 +3、commons_095 +2 | risk_111 −4、commons_356 −2、commons_167 −2 | +41 / −20 |
| 52 clean | — | 0 | — | — | +11 / −11 |
| pilot15 | 0 / 0 | 0 | — | — | +1 / −1 |
| DS→Kimi | +32（11 图）/ −3（2 图） | +29 | fresh_040 +9、fresh_024 +8、fresh_021 +4、fresh_019 +3 | fresh_005 −2、fresh_022 −1 | +33 / −4 |
| Kimi→DS | +4（3 图）/ −30（10 图） | −26 | fresh_005 +2、fresh_010 +1、fresh_022 +1 | fresh_019 −9、fresh_003 −5、fresh_040 −5、fresh_021 −2 | +7 / −33 |

k=4 时 DS→Kimi 更集中在 `fresh_024 +11, fresh_040 +10`；56 全量 k4 的负贡献扩到 `risk_111 −5, commons_108 −4, commons_293 −2` 等 9 图（总 +30/−18 = +12，但 AP 反而从 .4852 掉到 .4502 —— 高分 TP 被换成低分 TP）。**换血大、集中度高、峰值尖：泛化稳定性差。**

---

## 5. 建议

1. **不要默认开启。** `defaults.post_expand_px = 0`（现状不变）。任务问的「若一致增益则选一个通用 k」的答案：**不存在一致增益**，三套口径里 52 clean 持平、pilot15 在 k=3 为负、fresh60 反向为负；k=1 是唯一等权均值为正（+.0045）但仍有 2/5 view 为负；k=3 等权均值 −.0007。把 +3 或 +4 写进默认配置会在 pilot15 与 Kimi→DS 上造成 −2~−5pt 的伤害。
2. **报告口径要改**：不要再说「原框 +2~3px 外扩是真信号 / 通用有效」。准确表述是：**当标注/参照框系统性地比预测框松（56 的 20–40px 小框/dense 场景、DS 预测 vs Kimi 参照）时，轻度外扩能对齐框风格并提高 IoU≥.5 命中；当预测已经和参照一样松或更松（pilot15、Kimi→DS）时，外扩有害。**
3. **若将来仍想用（opt-in）**：把它当**需要预注册的假设**，不是默认后处理。可先试 `k=1`（最不坏）或仅在「已知预测框偏紧」的源上 `k=3`（56 dense、DS→Kimi 的峰带 3–4）；先在 gold/盲集上验证，并把方向、标注来源一起登记。
4. **更值得做的方向**：按源/标注风格做框的尺度标定（例如用互证匹配对估计家族间面积比 1.15），比全局固定 px 更有原理；或者回到真正的定位瓶颈（56 的 oracle 近失 .4–.5 有 46 个 GT、52 clean 有 16 个），而不是 dense4 的 GT 口径问题。
5. **不把 in-sample 最优当定论**：56 最优 +3、pilot15 最优 +1、DS→Kimi 最优 +4（+3 近似）、Kimi→DS 最优 0 —— 四个方向四个最优，已足够说明没有通用 k。

---

## 6. 可选接入（默认关闭）

只动了三处（未 commit）：

### 6.1 `src/bbox_fusion.py`

- 新增常量 `DEFAULT_POST_EXPAND_PX = 0.0`，`DEFAULT_DEFAULTS["post_expand_px"] = 0.0`。
- 新增公开函数 **`expand_boxes(predictions, expand_px=0.0, image_sizes=None)`**：
  - 四边各外扩 `expand_px`，保留 conf / label / attribution 等全部字段与样本顺序，不改输入；
  - `image_sizes` 给 `{sid: (W,H)}` 或 `{sid: {"width":..,"height":..}}` 时 clip 到 `[0,W]×[0,H]`；不给则只外扩不 clip（与旧实验口径一致，可复现）；
  - `expand_px < 0` / 非有限 / 非数字 → `ValueError`。
- **`fuse_wbf(...)` / `fuse_union_nms(...)`** 末尾新增可选关键字 `expand_px=0.0, image_sizes=None`；`expand_px=0` 时完全不接触输出（零行为变化）。
- **`fuse_sources(...)`** 新增关键字 `expand_px=None, image_sizes=None`：`None` → 读 `configs/fusion_sources.json:defaults.post_expand_px`（默认 0）；显式传 `expand_px=0` 可覆盖 config 强制关闭。`fuse()` 透传 kwargs 同样支持。
- 更新 `__all__`（`DEFAULT_POST_EXPAND_PX`, `expand_boxes`）。

### 6.2 `configs/fusion_sources.json`

`defaults` 新增 `"post_expand_px": 0.0`（放在 `user_model_weight` 之后）。**默认值 0 → 现有默认行为逐字节不变**；`load_config()` 对缺该字段的旧 config 也有默认 0 回退。

### 6.3 `tests/test_bbox_expand_r844.py`（新增，11 tests）

覆盖：逐边外扩 + 图像边界 clip（序列 / mapping 两种尺寸）；无尺寸不 clip；0 为拷贝且不改输入；负值/nan/inf/非数字抛错；字段与顺序保留；`fuse_wbf` 默认 no-op + opt-in + clip；`fuse_union_nms` 与 `fuse()` 透传；`fuse_sources` 读 config `post_expand_px`、显式参数覆盖、config 缺失/0 时 no-op、union_nms 也生效；**当前仓库 config 的 `post_expand_px` 必须为 0**。

### 6.4 验证结果

```
pytest tests/test_bbox_expand_r844.py tests/test_bbox_fusion_r816.py -q
  → 30 passed
pytest tests/test_bbox_expand_r844.py tests/test_bbox_fusion_r816.py \
       tests/test_gui_model_accuracy_r816.py tests/test_usermodel_flow_r839.py \
       tests/test_router_fallback_r839.py -q
  → 65 passed, 1 xfailed
pytest tests/test_gui_refresh_r838.py -q
  → 9 passed
```

运行时复现校验：
- `bf.expand_boxes(p56, 3, s56)` → **.4852 / TP276**（= 主表 56 px3）；`e=4` → .4502。
- `bf.expand_boxes(ds, 3, s60)` → **.4877**；`e=4` → .4917（= fresh60 DS 主表）。
- `bf.fuse_sources(srcs, expand_px=1, image_sizes=s15)` → **.8543 / TP64**；`expand_px=0` / 默认 → **.8451 / TP63**（旧默认未变）。
- 默认 config `load_config()["defaults"]["post_expand_px"] == 0.0`。

未改 `app/server.py`、`ui/index.html`；未改 `scripts/fusion_eval_r816.py` 或历史报告；未 commit。

---

## 7. 附：不 clip 全表（与 lead / sam_r838 旧读数对齐）

外扩不 clip 时越界坐标保留原值（旧实验口径）；其余协议相同。

| k | 56 全量 | 52 clean | pilot15 | DS→Kimi | Kimi→DS |
|---:|---:|---:|---:|---:|---:|
| 0 | .4674 / 255 | .6954 / 225 | .8451 / 63 | .4434 / 343 | .4339 / 345 |
| 1 | .4711 / 262 | .6924 / 225 | .8543 / 64 | .4637 / 357 | .4261 / 340 |
| 2 | .4764 / 268 | .6931 / 225 | .8463 / 64 | .4751 / 363 | .4029 / 330 |
| 3 | **.4838 / 275** | .6930 / 224 | .8258 / 63 | **.4852 / 370** | .3872 / 319 |
| 4 | .4435 / 265 | .6321 / 214 | .7274 / 59 | **.4877 / 370** | .3666 / 308 |
| 5 | .3777 / 238 | .5451 / 195 | .7220 / 58 | .4809 / 367 | .3392 / 293 |
| 6 | .3238 / 216 | .4750 / 180 | .6881 / 56 | .4782 / 364 | .3186 / 280 |
| 8 | .2239 / 166 | .3373 / 147 | .5055 / 45 | .4539 / 346 | .2706 / 243 |

- 旧读数核对：lead 的 fresh60 DS→Kimi `+3 .4852 → +4 .4877 → +5 .4809`（TP 343→370）与这里逐位一致；sam_r838 的 56 `+3 .4838` 一致。
- clip 与不 clip 差异很小（多数 ≤.002），只影响 56 +3/.4852 vs .4838、DS +3/.4877 vs .4852、+4/.4917 vs .4877 —— 方向与结论不变。

---

## 8. 文件 / 复现

目录 `reports/fusion/resident_optimizer/bbox_detect/expand_r844/`：

| 文件 | 内容 |
|---|---|
| `bbox_expand_r844.md` | 本报告（另有同文副本 `../bbox_expand_r844.md`） |
| `run_expand_r844.py` | 数据加载 + 5 个 view × (px 8 档 + scale 5 档) 评测 + 图像级 paired bootstrap → `expand_r844_results.json`, `expand_r844_bootstrap.json`, `expand_r844_diag.json` |
| `analyze_r844.py` | 不 clip 全表、框大小/面积比、GT 尺寸分桶、dense4、逐图 TP 变化 → `expand_r844_breakdown.json` |
| `expand_r844_results.json` | 主表原始数字（每 view 每 k 的 ap50/tp/gt/preds/recall/precision） |
| `expand_r844_bootstrap.json` | 所有 CI / p(Δ>0)（px2–5、scale 1.02–1.04 vs 0） |
| `expand_r844_breakdown.json` | 分桶 / 面积比 / 不 clip / dense4 / 等权均值 |
| `expand_r844_diag.json` | 逐图 TP 净变化（px2–5） |
| `bbox_fusion_r844.diff` | `src/bbox_fusion.py` 的完整 unified diff（相对 `bbox_fusion_before_r844.py`） |
| `bbox_fusion_before_r844.py`, `fusion_sources_before_r844.json` | 改动前快照（本 session 改前 sha256 前缀：bbox_fusion 见 log） |
| `run_expand_r844.log`, `analyze_r844.log` | 运行日志 |

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe reports\fusion\resident_optimizer\bbox_detect\expand_r844\run_expand_r844.py
.venv\Scripts\python.exe reports\fusion\resident_optimizer\bbox_detect\expand_r844\analyze_r844.py
.venv\Scripts\python.exe -m pytest tests\test_bbox_expand_r844.py tests\test_bbox_fusion_r816.py -q
```

> 改动后 sha256 前缀：`src/bbox_fusion.py` 15726771583045dc；`configs/fusion_sources.json` 412461da2b5290fc；`tests/test_bbox_expand_r844.py` 8580a9be97cd3c67（若随后有别的 agent 继续改这些共享文件，以 diff 为准）。

---

## 9. 局限

- **无 gold**：56 / pilot15 的 GT 都是 Kimi 预标注（pilot15 用户确认过）；fresh60 的「参照」是另一家族模型框，不是 GT。外扩的「收益」有相当一部分可能来自拟合标注/模型的框风格，而不是真实定位误差。
- **in-sample**：56 与 pilot15 已被多轮融合调参使用；k 网格又是在这三套上看的，最佳 k 有 selection bias；bootstrap 不校正它。
- **56 的增益被 4 张 dense 图主导**（尤其 commons_245），而那 4 张是已知 GT 审计问题图；52 clean 上不成立。
- 只测了「统一四边 px」与「中心 scale」，没测按尺寸/按源自适应外扩、没测置信度重排；scale 只到 1.05。
- fresh60 的互证只反映两家标注一致性，不是准确率；两方向不是独立样本。
- bootstrap 是图像级重采样；pilot15 只有 15 图，CI 离散且粗。

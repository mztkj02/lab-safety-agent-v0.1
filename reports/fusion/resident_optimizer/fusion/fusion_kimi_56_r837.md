# 56 张含 Kimi 多路融合：Kimi 票补齐 + 全参数搜索 + pilot15 泛化检验（r837）

> **一句话**：Kimi 56 票已补齐 **56/56、864 框、0 越界**；**Kimi-only 56 AP50 = .3157**（TP 218/439，preds 864；pilot15 .6497 已复算一致，52 图子集 .5173）。56 含 Kimi **in-sample 搜索最佳 AP50 = .4674**（TP 255/439，preds 1424），配方 `v3 0.45 + yoloWBF 0.40 + owl 0.10 + kimi 1.00`，逐源 conf_thr：v3 .47 / yoloWBF .05 / owl .17 / kimi .57，WBF `iou .38 / conf_type=avg / count_norm=true / 不 drop`。相对无 Kimi r817 锚点 `.4169` **+5.05pp**（TP 262→255，preds 3531→1424），相对 r826 rerank `.4205` **+4.69pp**，相对**同引擎同预算无 Kimi 重搜 `.4290`** **+3.84pp**；LOO 去 Kimi **.4044（−6.30pp，TP 228）**。
> **但**：pilot15 配方**不调参直搬 56 只有 .3980**（槽位补 yolo 版 .4062、2 源 `v3+kimi` .4159、旧 best 换 Kimi w=1.0 .4092），**全部低于无 Kimi 锚点 .4169**；`.4674` 是同一 56 张图上 41 个含 Kimi 源组合 + 多 seed 坐标上升 + 精修（约 24.5k 次评测）挑出的 in-sample 最大值，**是非盲探索上界，不是验收，不建议写成对外默认**（详见 §6–§7）。
>
> - 生成时间：2026-12-21 08:40（Asia/Shanghai）
> - 引擎：`expand56_fusion_r817.py` 的 `wbf_sources` / `ap50`（与 r817/r826/r836 同 runtime 口径；r817 `.4169`、r826 `.4205`、v3 `.3366`、52 图 `.4794/.6076/.6128` 全部复算一致）
> - 不改：`configs/fusion_sources.json`、`src/bbox_fusion.py`、`ui/`、`app/server.py`；不 commit。
> - 产物目录：`reports/fusion/resident_optimizer/fusion/results_kimi56_r837/`

---

## 0. 结论速览

### 0.1 56 张（439 container GT，AI 预标、非用户确认）

| 方案 | AP50 | TP/439 | preds | 配方（WBF；未注明则默认 max/CN/iou .5） |
|---|---:|---:|---:|---|
| **含 Kimi 56 best（in-sample）** | **.4674** | **255** | **1424** | `v3 .45 + yoloWBF .40 + owl .10 + kimi 1.00`；conf：v3 .47、yoloWBF .05、owl .17、kimi .57；**iou .38 / avg / CN / drop=none** |
| 无 Kimi r817 best（锚点） | .4169 | 262 | 3531 | `v3 1.0 + yolo_union5 1.8 + gdino 1.0 + yoloWBF .3`；gdino 先 conf≥.1 & 面积≥.15%；iou .5 / max / CN / drop gdino-only |
| 无 Kimi r826 rerank（锚点） | .4205 | 262 | 3531 | r817 best 簇 + OWLv2/YW 连续 support rerank（+0.36pt） |
| 无 Kimi 同引擎同预算重搜 best | .4290 | 266 | 3156 | `v3 .3 + yolo 1.6 + gdino 3 + owl 1`；conf v3 .5、gdino .22、owl .04；iou .51 / max / CN / drop=weak |
| Kimi-only（56/56，864 框） | .3157 | 218 | 864 | 单源，无融合 |
| pilot15 配方直搬 56（T1，缺 deepseek_vlm 槽） | .3980 | 244 | 1501 | `v3 .6@.45 + owl 1.0@.18 + kimi 1.0@.45`；iou .46 / max / CN / 不 drop |
| pilot15 槽位补 yolo（T5） | .4062 | 263 | 3385 | `yolo 1.5 + owl 1.0@.18 + v3 .6@.45 + kimi 1.0@.45` |
| 旧 best 换 Kimi w=1.0（A1，不重调参） | .4092 | 266 | 3609 | `v3 1.0 + yolo 1.8 + gdino 1.0 + kimi 1.0`；gdino .1、kimi .45；.5 / max / CN / drop=weak |
| （参考，>4 源不合规）旧 best + Kimi 第 5 票 | .4033 | 268 | 3619 | 5 源 WBF |

- **增益（对无 Kimi r817 .4169）**：AP50 **+0.0505（+5.05pp）**；TP 262→255（**−7**）；preds 3531→1424（**−2107，−59.7%**）；recall .5968→.5809（−1.59pp）；precision@full .0742→.1791。
- **对 r826 rerank .4205**：+0.0469（+4.69pp），TP 同样 262→255，preds 3531→1424。
- **对同引擎同预算无 Kimi 重搜 .4290**：+0.0384（+3.84pp），TP 266→255（−11），preds 3156→1424；按图 bootstrap 配对差 **+4.17pp，95% CI [0.97, 8.26]pp，P(>0)=0.997**。
- **LOO（同参数去掉单源）**：去 Kimi → **.4044（−6.30pp），TP 228（−27），preds 1283**；去 v3 → .3969（−7.05pp）；去 yoloWBF → .4216（−4.58pp）；去 owl → .4554（−1.20pp）。**Kimi 是第二大 LOO 贡献源（接近 v3）**。
- **52 图子集（剔 major4：commons_293/245/095、risk_164；284 GT，事后诊断）**：含 Kimi best **.6954（TP 225/284，preds 759）**；v3 .4794；r817 .6076；r826 .6128；同预算无 Kimi .6192。**+8.78pp vs r817；+8.26pp vs r826；+7.62pp vs 同预算无 Kimi**。
- **泛化检验**：pilot15 配方直搬 56 = .3980（TP 244 / preds 1501），**低于**无 Kimi .4169（−1.89pp）与同预算无 Kimi .4290（−3.10pp）；把 deepseek_vlm 槽换成 yolo_union5 的 T5 = .4062 也仍低于 .4169。→ **调参与“加 Kimi”对 56 的收益不可分；照抄 pilot15 配方不会在 56 上直接涨**。
- **Kimi 权重=1.0**：搜索**全程固定 kimi 权重=1.0**（WBF 内部先按均值归一，整体缩放等价）；best 的 kimi 权重就是 1.0（与 pilot15 相同），**不是额外约束**。注意在 `conf_type=avg/max` 下权重只影响融合框几何、不影响置信度（pilot15 的 max 也是）；本轮真正变化的是 **conf_type=avg + 更小 iou + 逐源 conf 门控**。
- **性质**：`.4674` 是 in-sample 探索上界（GT 是 r786 AI 预标、未用户确认；56 已被 r817/r826 调过参），**不是盲测、不是验收**。

### 0.2 52 图子集口径（剔 4 张 GT 审计 major 问题图；事后诊断，非预注册）

| 方法 | 56 AP50 | 52 AP50 | 52 TP/284 | 52 preds |
|---|---:|---:|---:|---:|
| v3-only | .3366 | **.4794** | 157 | 341 |
| r817 无 Kimi best（.4169 版） | .4169 | **.6076** | 229 | 2631 |
| r826 rerank（.4205 版） | .4205 | .6128 | 229 | 2631 |
| 同预算无 Kimi 重搜 best（.4290） | .4290 | .6192 | 227 | 2462 |
| **含 Kimi 56 best（.4674）** | **.4674** | **.6954** | **225** | **759** |

→ 剔掉 4 张问题 GT 后增益**更大**（+8.78pp vs r817），说明增益不是由那 4 张坏 GT 图撑起来的（这 4 张里恰有 2 张是 last5 补齐的 dense 图 commons_293/095）。口径与 `QA_NIGHT_r828.md §1.4` 一致：52 图 / 284 框，`commons_293 / commons_245 / commons_095 / risk_164` 剔除。

---

## 1. Kimi 56 票补齐核验

### 1.1 合并规则与覆盖（自己核对，结果：56/56、864 框、格式/边界全过）

- 输入：`kimi56_all_r827.json`（**54 张 / 690 框**，缺 `risk_111`、`commons_293`）＋ `kimi56_last5_r837.json`（5 张 / 216 框：`commons_355, risk_111, commons_293, commons_095, epa_big_piney_mercury_spill`）。
- **主口径（= 任务说的 864 框）**：保留 all 的 54 张，只把 last5 里**缺失的 2 张**补进来：`risk_111` 23 框、`commons_293` 151 框 → **690+23+151 = 864 框，56/56，sample_id 与 GT 完全一致**。
- **注意（last5 里还有 3 张重标）**：last5 也重标了 `commons_095`（旧 64 → 新 27）、`commons_355`（旧 10 → 新 5）、`epa_big_piney_mercury_spill`（旧 10 → 新 10，框不同）。若用 last5 覆盖这 3 张则总数 **822 框**。主口径按 864（保留 all 里这 3 张现有票）；822 覆盖版只作敏感性（§5.3）。
- 校验（`kimi56_merge_report_r837.json:validation`）：56/56 覆盖、864 框、缺 0 多 0；**越界 0**（x1≥0,y1≥0,x2≤w,y2≤h 全过）；退化框 0；conf 全在 [0,1]；无重复 xyxy；`box_id` 864 个全非空且唯一；width/height 与 GT 完全一致；label 全为 `container`。
- 10 张 0 框票（保持不变，非缺票）：`commons_093, risk_124, risk_163, extkimi_001, extkimi_003, extkimi_005, extkimi_009, extkimi_010, epaextra_007, epaextra_011`。
- 补齐的 2 张在 last5 里标 `uncertain=true`；`commons_355` 标 false；其余 last5 项未用于主口径。
- 规范化预测：`kimi56_boxes_r837.json`（`confidence→conf`、`label=container`、按 conf 降序；864 框，56 项）；822 覆盖版 `kimi56_boxes_alt822_r837.json`。
- 逐图 Kimi-only：`risk_111` 4/21（R .190）、`commons_293` 13/81（R .161）——**两张新补 dense 图只召回 17/102**，这是 Kimi-only 从 54 张 .4010 掉到 56 张 .3157 的主因。

### 1.2 Kimi-only 指标（同一 `ap50` 口径：类无关、conf 降序贪心 IoU≥.5、all-point AP50）

| 集合 | 图/GT | AP50 | TP | preds | recall | precision@full |
|---|---:|---:|---:|---:|---:|---:|
| **Kimi-only 56（全量，864 框）** | 56 / 439 | **.3157** | **218** | 864 | .4966 | .2523 |
| Kimi-only 52（剔 major4） | 52 / 284 | **.5173** | 194 | 414 | .6831 | .4686 |
| Kimi-only 54（旧 all 子集，对照 r827） | 54 / 337 | .4010 | 201 | 690 | .5964 | .2913 |
| Kimi-only pilot15（对照 r836，复算） | 15 / 71 | **.6497** | 57 | 164 | .8028 | .3476 |
| 备选 822 覆盖版 Kimi-only 56 | 56 / 439 | .3172 | 220 | 822 | .5011 | .2676 |
| 其他单源（56） | — | v3 .3366 / yolo .2802 / gdinoF .2254 / yoloWBF .2877 / owl .2658 / yw .2969 | | | | |

- **pilot15 .6497 复算一致**（TP 57、preds 164）；**54 子集 .4010 与 `kimi56_eval_r827.json` 逐位一致**（验证合并与口径没跑偏）。
- **56 上 Kimi-only .3157 略低于 v3 .3366**；但 **52 子集 .5173 高于 v3 .4794（+3.79pp）**，与 r828 分解（Kimi 在小目标/中景召回上有增量）一致。
- Kimi 置信度**不校准**（r828 分解，54 张）：.85+ 高分段 hit rate 仅 52.2%（v3 89.4%）、.30–.50 段 0% → **不能拿 Kimi conf 当确认门/主权重**；本轮 best 的 kimi conf_thr=.57 恰好把 0–.5 的低质段截掉，WBF 里 Kimi 通过 avg+count_norm 充当“共识票”而不是独立高分确认（§4.3）。

---

## 2. 56 含 Kimi 融合搜索

### 2.1 搜索池（7 源，实际用到的 6 个槽位 + Kimi；≤4 源）

| 源（搜索名） | 定义 / 文件 | 56 框数 | 单源 AP50 | TP |
|---|---|---:|---:|---:|
| `v3` | `vlm_bbox_expand56_r800/v3_part*.json` | 567 | .3366 | 180 |
| `yolo` | yolo_union5：`coco_{yolo26l,26m,26x,11x,11l}_core5_640` → union NMS thr .5 | 3457 | .2802 | 241 |
| `gdino` | `gdino_tiny_short_800.json`，固定 r817 预过滤 conf≥.1 & 面积≥.15% | 1584 | .2254 | 210 |
| `yoloWBF` | 同 5 个 YOLO 的 top5 单族 WBF（max / iou .5 / CN） | 3411 | .2877 | 241 |
| `owl` | `openvocab/preds56/owlv2_base_default.json` | 13647 | .2658 | 255 |
| `yw` | `openvocab/preds56/yw_l_pcoco_640.json` | 3551 | .2969 | 234 |
| **`kimi`** | `results_kimi56_r837/kimi56_boxes_r837.json`（56/56，864 框） | 864 | **.3157** | **218** |

- 锚点复算：r817 4 源 best = **.4169 / TP 262 / preds 3531**（逐位）；r826 rerank 落盘 = .4205；v3 = .3366。均与历史报告一致。
- 未纳入：GLM/MiniMax 评估票、自训 YOLO、ctg2（excluded）——与 r817/r826 同口径。`vlm_ens`（deepseek_vlm）在 56 上**没有预测文件**，这是 pilot15 配方不能字面直搬的原因（§4）。

### 2.2 搜索空间与规模（`kimi56_fusion_search_r837.py`）

- 源组合：**必须含 Kimi、≤4 源**，从 6 个非 Kimi 源里取 1–3 个 → 6 pairs + 15 triples + 20 quads = **41 个组合**（全部搜）。
- 每个组合多 seed 坐标上升（seed：flat 全 1.0；anchor=旧 best 权重；以及父层最佳配置扩展新源 w∈{0.3,1,2}，先筛选再取 top 2–3 个 seed）：
  - 权重：19 档 `{.05,.1,...,1.0,...,4.0}`（kimi 固定 1.0，其余相对权重；WBF 按均值归一）；精修 35 档。
  - 逐源 conf_thr：v3 `{0,.4,.45,.5,.55,.6}`；yolo/yoloWBF `{0,.02,.05,.08,.1,.15,.2}`；gdino `{.1,...,.3}`；owl `.02–.35` 13 档；yw `.02–.3` 9 档；kimi `{0,.4,.45,...,.97}` 15 档（精修再加密）。
  - iou：12 档 `.35–.60`（精修 26 档 `.32–.65`）；conf_type：`max / avg / weighted`（精修加 `box_and_model_avg`）；count_norm：`{T,F}`；drop：`{none, gdino, weak, veryweak}`（weak=丢“只含 gdino/owl/yw”的簇；veryweak 再含 yoloWBF）。
- 阶段与评测数（`state_search_r837.json:meta`，worker 内 cache 计数，含 seed 重复）：pairs 1,581（6 组合）＋ triples 9,030（15）＋ quads 9,654（20）＋ polish 4,219（top10 不同源组合精修）= **24,484 次评测**；墙钟约 53+191+244+106 s（12/12/12/10 进程）。
- 事后另跑**同引擎同预算无 Kimi 重搜**（6 源，不含 Kimi；50 组合；22,724 次评测 + polish，`state_search_nokimi_r837.json`）作为公平对照（§3.1）。

### 2.3 最佳配方（`best_recipe_r837.json` / `summary_final_r837.json`）

```
engine   : expand56_fusion_r817.wbf_sources (ZFTurbo WBF, max_det=300/图)
sources  : v3         0.45   conf_thr 0.47
           yoloWBF    0.40   conf_thr 0.05
           owl        0.10   conf_thr 0.17   (owlv2_base_default)
           kimi       1.00   conf_thr 0.57   (56/56, 864 框)
iou_thr  : 0.38
conf_type: avg
count_norm: true
drop     : none（不丢任何簇；drop=weak 会掉到 .4656 以下）
max_det  : 300
```

**指标**：**AP50 .4674；TP 255/439；preds 1424；FP 1169；recall .5809；precision@full .1791**。
- 落盘 `best_preds_56_kimi_r837.json`（56 项 / 1424 框，含 xyxy/conf/src）；**落盘→重读复算逐位一致（.4674/255/1424）**。
- 源顺序：canonical `[v3, yoloWBF, owl, kimi]`；4 源 24 种排列 AP50 全部 **.4674**（无顺序敏感性）。
- 最佳预测构成（`src` 归因，按最终贪心匹配）：`kimi+owl+v3+yoloWBF` 四票全中 **226 簇 / 158 TP / P=69.9%**；含 Kimi 的簇共 **755 / 1424 簇、223 / 255 TP（87.5%）**；kimi-only 193 簇 / 11 TP（P=5.7%）；owl-only 287 簇 / 7 TP；v3-only 97 / 5；yoloWBF-only 108 / 5。→ **Kimi 主要价值是给已有共识簇加票，而不是独立出框**（与 r817 对 GDINO 的结论同型）。

### 2.4 其他高质量候选（同一次搜索，按 AP50 排序；`state_search_r837.json:top_distinct_by_names`）

| AP50 | TP | preds | 源组合（kimi 权重均 1.0） | weights | conf_thr | iou / ct / CN / drop |
|---:|---:|---:|---|---|---|---|
| **.4674** | **255** | 1424 | **v3 + yoloWBF + owl + kimi** | .45/.40/.10/1 | v3 .47, yWBF .05, owl .17, kimi .57 | .38 / avg / T / none |
| .4662 | 250 | 1154 | v3 + gdino + yoloWBF + kimi | .30/.10/.30/1 | v3 .50, gdino .17, yWBF .05, kimi .57 | .38 / avg / T / weak |
| .4657 | 249 | 1199 | v3 + gdino + yw + kimi | .15/.30/.50/1 | v3 .35, gdino .18, yw .10, kimi .57 | .36 / avg / T / none |
| .4656 | 245 | 1251 | v3 + yolo + owl + kimi | .15/.55/.05/1 | v3 .52, yolo .05, owl .24, kimi .57 | .36 / avg / T / none |
| .4597 | 252 | 1270 | v3 + yoloWBF + kimi（3 源） | .35/.50/1 | v3 .45, yWBF .03, kimi .57 | .38 / avg / T / weak |
| .4571 | 245 | 1062 | v3 + gdino + owl + kimi | .50/.10/.70/1 | v3 .58, gdino .21, owl .35, kimi .50 | .42 / avg / T / none |
| .4558 | 244 | 976 | v3 + yw + kimi（3 源） | .05/.50/1 | v3 .45, yw .08, kimi .57 | .36 / avg / T / none |
| .4550 | 243 | 1245 | v3 + gdino + kimi（3 源） | .70/.15/1 | v3 .45, gdino .16, kimi .50 | .36 / weighted / T / none |
| .4549 | 259 | 1634 | v3 + yolo + yoloWBF + kimi | .50/.05/.50/1 | v3 .50, yolo .01, yWBF .07, kimi .57 | .41 / weighted / T / veryweak |
| **.4530** | **280** | 3631 | **v3 + yolo + gdino + kimi（TP 最高）** | .40/.20/.15/1 | v3 .45, gdino .21, kimi .57 | .52 / weighted / T / gdino |

- **前 10 个不同源组合全部含 Kimi**，且清一色 `avg`（前 4）或 `weighted`；`avg` 组的 iou 都在 .36–.42。→ 56 上“涨点”的机制是 **avg 置信度 + 更严的逐源 conf 门控 + Kimi 高召回的共识票**，不是简单把 Kimi 的 conf 当高分。
- **TP 权衡（重要）**：AP 最佳 `.4674` 的 **TP 255 < 锚点 262（−7）**，是靠 precision envelope 提升拿到的 AP。**若要求 TP 不低于锚点**：`v3 + yolo + gdino + kimi`（weighted / iou .52 / drop gdino，cfg 见上表）**AP .4530、TP 280（+18 vs 锚点）、preds 3631**；次选 v3+gdino+yoloWBF+kimi（.4519 / TP 267 / preds 3249）。建议报告时把“AP 最佳”和“TP 更高”两个候选并列，别把 .4674 说成召回也更高。
- 3 源最佳 `.4597`（v3+yoloWBF+kimi，252/1270）已高于所有无 Kimi 结果；2 源最佳 `v3+kimi` .4306（234/989，weighted .40）。

---

## 3. 对比无 Kimi、同预算重搜、bootstrap 与 52 子集

### 3.1 56 张（同一 GT / 同一 `ap50`）

| 方案 | AP50 | TP | preds | vs 含 Kimi best |
|---|---:|---:|---:|---:|
| **含 Kimi best** | **.4674** | **255** | **1424** | — |
| 无 Kimi r817 best（旧锚点） | .4169 | 262 | 3531 | −5.05pp |
| 无 Kimi r826 rerank | .4205 | 262 | 3531 | −4.69pp |
| 无 Kimi 同引擎同预算重搜 best | .4290 | 266 | 3156 | −3.84pp |
| pilot15 配方直搬（T1） | .3980 | 244 | 1501 | −6.94pp |

- **公平对照**：旧锚点 `.4169` 是 r817 的小网格；本轮用同一引擎/网格/多 seed 重搜无 Kimi（50 组合、22.7k 评测、含精修）能到 **.4290（TP 266，preds 3156）**，所以“相比 .4169 的 +5.05pp”里约 **+0.82pp 来自更好的搜索/avg 配方**，**Kimi 本身带来的是 +3.84pp（.4290→.4674）**。报增益时建议以 `.4290` 为无 Kimi 参照，同时保留 `.4169` 作为旧默认锚点。
- 同预算无 Kimi best 配方：`v3 .3 + yolo 1.6 + gdino 3 + owl 1`；conf v3 .5、gdino .22、owl .04；iou .51 / max / CN / drop=weak；52 子集 .6192（TP 227，preds 2462）。

### 3.2 配对 bootstrap（按图重采样，B=1000，预计算全局 conf 序 TP flag，seed 837/838/839）

| 对比 | 均值差 | 95% CI | P(diff>0) |
|---|---:|---|---:|
| best − r817 锚点 | **+5.31pp** | [1.67, 10.22]pp | 1.000 |
| best − r826 rerank | **+5.11pp** | [1.63, 9.38]pp | 0.999 |
| best − 同预算无 Kimi 重搜 | **+4.17pp** | [0.97, 8.26]pp | 0.997 |

→ 仅就“56 张图抽样方差”而言增益为正、CI 不含 0；**但 bootstrap 不含调参/选型乐观偏差**（best 是在同一 56 张上从 41 组合 × 多 seed 中挑出来的），不能当独立验收。

### 3.3 52 图子集：见 §0.2（best .6954，+8.78pp vs r817 .6076；TP 225 vs 229）。

---

## 4. 泛化检验：pilot15 配方直搬 56 / Kimi 权重=1.0 / 不重调参近似

### 4.1 为什么不能“字面直搬”

pilot15 新默认（r836）的 4 源 = `deepseek_vlm(=vlm_ens) 1.5 + owlv2 1.0@.18 + vlm_v3 0.6@.45 + kimi_vlm 1.0@.45`，WBF `iou .46 / max / CN / 无 drop`。但 **`deepseek_vlm`（vlm_ens）没有 56 预测**；56 上只有 `vlm_v3`、`owlv2`、`kimi` 和 yolo/gdino/yw。因此直搬必须做槽位映射，下面给全：

| 编号 | 56 上的映射（其余参数照抄 pilot15：iou .46 / max / CN / 不 drop） | 56 AP50 | TP | preds | 52 AP50 |
|---|---|---:|---:|---:|---:|
| T1 | **丢掉缺的 deepseek_vlm 槽**：`v3 .6@.45 + owl 1.0@.18 + kimi 1.0@.45`（3 源） | **.3980** | 244 | 1501 | .6292 |
| T2 | deepseek_vlm 槽映射给 v3（v3 1.5@.45 + owl 1.0@.18 + kimi 1.0@.45） | .3869 | 241 | 1504 | .6077 |
| T3 | T1 + 56 的 weak-only drop（只改 drop，不调权重/阈值） | .3931 | 232 | 1064 | .6211 |
| T4 | T2 + weak-only drop | .3810 | 226 | 1065 | .5964 |
| T5 | 缺的 deepseek_vlm 槽换成 56 最强非 VLM 源 yolo_union5（1.5）：`yolo 1.5 + owl 1.0@.18 + v3 .6@.45 + kimi 1.0@.45` | **.4062** | 263 | 3385 | .6365 |
| T6 | pilot15 2 源 best（`vlm_ens 1.0 + kimi 1.0`，iou .45 max CN）映射成 `v3 1 + kimi 1` | .4159 | 236 | 1096 | .6246 |
| A1 | **旧 4 源 best 只把 yoloWBF 换 Kimi（w=1.0，其余照旧：iou .5 max CN drop weak）** | .4092 | 266 | 3609 | .6184 |
| — | （参考，>4 源不合规）旧 best + Kimi 第 5 票 | .4033 | 268 | 3619 | — |

- **所有直搬/不调参版本在 56 上都低于无 Kimi 锚点 .4169**（最好 T6 .4159 也差 0.1pp）；最好的 4 源直搬 T5 .4062 也低 1.07pp。**“pilot15 加 Kimi 有效”不能外推到 56 的任何不调参配方**。
- 但同一批直搬在 **52 子集上都不差**（T1 .6292、T5 .6365、T6 .6246 均高于 r817 .6076；T2 .6077 持平）：说明 Kimi 在干净/中等图上确有信号，56 的低分主要被 dense/坏 GT 拖累。
- **这组对比是“过拟合”最直接的证据**：同一个 Kimi 源，pilot15 配方（不调参）.3980 vs 56 in-sample 最佳 .4674，**差 6.94pp**；换权重/阈值/ct/iou 的收益远大于 Kimi 源本身。

### 4.2 Kimi 权重=1.0

- 搜索固定 `kimi weight = 1.0`（所有候选），WBF 内部对权重按 mean 归一化 → 整体缩放等价，**最优配方的 Kimi 权重就是 1.0（与 pilot15 相同）**，无需另跑“约束 w=1.0”的搜索。
- `conf_type=avg` 下权重不参与置信度（只影响融合框坐标；`weighted` 才用权重）；`max` 更是如此。pilot15 用 max，所以“Kimi 权重 1.0”在 pilot15 里也不是置信度权。**56 的最佳是 avg + 逐源 conf_thr + iou .38**；如果有人把“Kimi 权重=1.0”理解为“Kimi 的 conf 直接当高分票用”，r828 分解已证明会崩（v3+Kimi anchor w=1.0 → .241）。
- 若“近似配置”指**不重调参、只把 Kimi 以 w=1.0 塞进旧 best**：即 A1 = **.4092 / TP 266 / preds 3609**（−0.77pp vs .4169）。若把 Kimi 当第 5 源（超 ≤4 源，不合规）更差：.4033。

---

## 5. Kimi 贡献：LOO、组成、敏感性

### 5.1 LOO（固定最佳配方，只去掉一个源，不重新调参）

| 去掉的源 | 剩余 AP50 | ΔAP50 | TP（去掉后） | ΔTP | preds（去掉后） |
|---|---:|---:|---:|---:|---:|
| **kimi** | **.4044** | **−.0630** | 228 | −27 | 1283 |
| v3 | .3969 | −.0705 | 240 | −15 | 1323 |
| yoloWBF | .4216 | −.0458 | 241 | −14 | 1314 |
| owl | .4554 | −.0120 | 248 | −7 | 1159 |

- **去 Kimi：AP50 .4674→.4044（−6.30pp），TP 255→228（−27），preds 1424→1283**。Kimi 的 LOO 贡献仅次于 v3，是把 56 最佳从“无 Kimi 搜索上界 .4290”再往上拉的主因。
- LOO 是“固定调好的参数去掉 Kimi”（.4044 低于无 Kimi 锚点 .4169），**不能当无 Kimi 可达指标**；无 Kimi 可达上界用同预算重搜 .4290。

### 5.2 组成（best 1424 簇的来源归因）

| 簇来源（src 集合） | 簇数 | TP | precision |
|---|---:|---:|---:|
| **kimi+owl+v3+yoloWBF** | **226** | **158** | **69.9%** |
| owl-only | 287 | 7 | 2.4% |
| kimi-only | 193 | 11 | 5.7% |
| owl+yoloWBF | 127 | 6 | 4.7% |
| yoloWBF-only | 108 | 5 | 4.6% |
| v3-only | 97 | 5 | 5.2% |
| kimi+owl | 89 | 6 | 6.7% |
| kimi+owl+yoloWBF | 87 | 11 | 12.6% |
| kimi+owl+v3 | 73 | 16 | 21.9% |
| kimi+yoloWBF | 49 | 4 | 8.2% |
| kimi+v3 | 30 | 10 | 33.3% |
| owl+v3+yoloWBF | 30 | 7 | 23.3% |
| kimi+v3+yoloWBF | 8 | 7 | 87.5% |
| 其余 | — | — | — |

- **含 Kimi 簇：755/1424 簇、223/255 TP（87.5%）**；四源全中 226 簇贡献 158 TP（P 69.9%）；**kimi-only 193 簇仅 11 TP（5.7%）** → Kimi 是共识放大器，不是独立出框器；`drop=none` 保留了 owl-only/kimi-only 的低分簇（低权重排序靠后，AP 上仍最优）。
- 与 r828 分解一致：Kimi 在 20–40px 小目标上相对 v3 有 ~2× 覆盖（32.6% vs 15.1%），独有覆盖 61 个 GT；但高 conf 框 hit 率仅 52.2% → 只能当低权重/共识票，不能当自动确认。

### 5.3 敏感性

- **last5 覆盖版（822 框）**：Kimi-only .3172（≈）；含 Kimi best **.4716 / TP 257 / preds 1412**（52 子集 .6977）→ 主结论不变（甚至略高）。
- **源顺序**：24 种排列 AP50 全部 .4674（min=max）→ 无顺序敏感。
- **对比 52 子集**：见 §0.2。**逐图**（best vs r817 锚点）：25 张 AP 上升、5 张下降、12 张持平；最大增益 `commons_353` +.3451、`commons_335` +.3212、`commons_167` +.2833、`commons_109` +.2401、`commons_357` +.2000；最大回退 `risk_104` −.1104、`risk_210` −.0909、`commons_099` −.0400、`commons_177` −.0232、`commons_245` −.0020。TP 变化：`commons_353` 4→5、`commons_357` 2→3、`commons_108` 17→18、`labshield_164_head` 23→24；`risk_111` 16→12、`commons_095` 10→8、`risk_104` 6→5。

---

## 6. 过拟合与可信度（务必随数字一起引用）

1. **in-sample 搜索上界**：`.4674` 是在同一 56 图 / 439 GT 上从 41 个含 Kimi 源组合、多 seed 坐标上升 + 精修（约 24.5k 次评测，`avg/weighted`、iou、逐源 conf_thr 全部同集选择）挑出的最大值；56 只有 56 图，1 个 GT ≈ 0.23pp recall，best-of-search 的乐观偏差不可忽略。**不能对外称“含 Kimi 56 达到 46.7%”或“提升 5pp”。**
2. **GT 性质**：`merged_boxes_r786` 是 **AI 预标，非用户确认、非金标**；`commons_293/245/095/risk_164` 4 张 GT 有明显问题（剔除后 52 图 284 框）。56 在 r817/r826/r828 已多轮调参使用 → **非盲**。Kimi 票是 Kimi 自己标的容器，但 GT 不是 Kimi 票（是 r786 另一路 AI 预标），仍非人审。
3. **调参与加源不可分**：直搬 pilot15 配方 .3980（甚至低于旧锚点）、不调参换 Kimi .4092；而 `.4674` 的收益里有很大一分来自 `avg + iou .38 + 逐源 conf` 的重新调参。同预算无 Kimi 重搜证明“换搜索/换 conf_type”本身能从 .4169 推到 .4290（+0.82pp）；**Kimi 的净增量按公平对照是 +3.84pp（.4290→.4674），不是 +5.05pp**。
4. **增益的稳健性（有限）**：
   - 同预算无 Kimi 对照 +3.84pp；bootstrap 95% CI [+0.97, +8.26]pp（仅图抽样方差，P=.997），CI 下限较薄；
   - 52 子集 .6954 vs .6076（+8.78pp）/ vs 同预算无 Kimi .6192（+7.62pp），方向一致；
   - 822 覆盖版 .4716、源序 24 排列稳定 .4674 → 不是单点偶然；
   - 但 top-10 源组合都换来换去（.453–.467 平台），说明**“含 Kimi + avg + 小 iou”这一族**在 56 上有效，而不是某个精确配方；**换数据后具体阈值（v3 .47 / owl .17 / kimi .57 / iou .38）大概率要重调，不能当固定推荐**。
5. **TP 下降**：AP best 的 TP 255 < 锚点 262，precision@full .1791（仍远称不上准）。若业务更看召回，应看 §2.4 的 `.4530/TP 280` 或 `.4519/TP 267` 候选，而不是 `.4674`。
6. **数字口径**：52 子集里 v3 .4794 用 `load_v3` 内存复算；r817/r826 用各自落盘 `best_preds_*.json` 复算（与 `QA_NIGHT_r828` 的 .6076/.6128 一致）；best 用落盘 `best_preds_56_kimi_r837.json` 复算 .6954。r817 内存重算为 .6075（±.0001 的落盘舍入差）。其余 56 数字均内存直算；best 落盘重读逐位一致。

---

## 7. 是否建议把 Kimi 写进 56 / 默认推荐

- **默认配置（pilot15）**：`configs/fusion_sources.json` 已在 r836 把 `kimi_vlm` 写入默认（用户授权；pilot15 探索 .8451，`no_kimi_anchors .7918/.7951` 保留）。**本轮不改 config**（任务要求），也不建议回退。
- **56 推荐 / 对外口径**：**不要把 `.4674` 的 56 配方写成“推荐默认”或“56 验收成绩”**。它是在 56 AI 预标 GT 上 in-sample 调出来的探索上界；直搬 pilot15 配方只有 .3980，说明换数据集后参数不泛化。
- **可写进 56 内部诊断/候选清单**：`v3 .45 + yoloWBF .40 + owl .10 + kimi 1.00`（conf v3 .47 / yWBF .05 / owl .17 / kimi .57，iou .38 avg CN drop none）→ AP .4674 / TP 255 / preds 1424，标注 **exploratory in-sample 56 best**；并注明“对同预算无 Kimi 重搜 +3.84pp；LOO 去 Kimi −6.30pp；52 子集 .6954”。如果下游更重召回，附上 `.4530 / TP 280 / preds 3631`（v3+yolo+gdino+kimi，weighted .52 drop gdino）。
- **要升级为“推荐/验收”**：用 **fresh60 或新的用户确认 GT** 做**零调参预注册复验**（把上面配方原样套上，不再改阈值；最好盲评）；若通过再写入 56/默认推荐。本轮证据只到“Kimi 在 56 的探索性搜索中方向为正向、值得预注册复验”，**不到“可宣称/可默认”**。
- **一句话**：**默认维持 r836（含 Kimi，pilot15 探索）；56 只报 exploratory best + 直搬 .3980 的泛化警告；不建议把 56 的 .4674 配方写进默认。**

---

## 8. 产物与复现（全部在 `results_kimi56_r837/` 下；未 commit）

| 路径（相对 `fusion/`） | 说明 |
|---|---|
| `fusion_kimi_56_r837.md` | 本报告 |
| `results_kimi56_r837/kimi56_merge_eval_r837.py` | 56 票合并（864/822 两版）＋覆盖/边界/格式校验＋Kimi-only 56/52/54 |
| `results_kimi56_r837/kimi56_boxes_r837.json` | **主口径 Kimi 56 预测**（runtime 规范：xyxy+conf，56 项 864 框，`confidence→conf`） |
| `results_kimi56_r837/kimi56_boxes_alt822_r837.json` | 822 覆盖版（敏感性） |
| `results_kimi56_r837/kimi56_merge_report_r837.json` | 校验字典（覆盖/越界/0 框/逐图 Kimi TP/两版合并） |
| `results_kimi56_r837/kimi56_fusion_search_r837.py` | 含 Kimi 搜索（41 组合 + 精修）；`--no-kimi` 为同预算无 Kimi 重搜 |
| `results_kimi56_r837/kimi56_finalize_r837.py` | best 落盘/重读、LOO、52 子集、直搬、bootstrap、逐图 delta |
| `results_kimi56_r837/kimi56_nokimi_compare_r837.py` | 同预算无 Kimi 重搜对比 + bootstrap |
| `results_kimi56_r837/state_search_r837.json` / `state_search_nokimi_r837.json` | 各阶段全部组合的 best / seed 结果 / 元数据 |
| `results_kimi56_r837/rows_top5000_r837.json` / `rows_top5000_nokimi_r837.json` | 收集到的 top 配置（含 cfg_line） |
| `results_kimi56_r837/best_recipe_r837.json` | 最佳配方（机读） |
| `results_kimi56_r837/best_preds_56_kimi_r837.json` | 最佳 56 逐图预测（1424 框，xyxy/conf/src） |
| `results_kimi56_r837/summary_final_r837.json` | 最终汇总（LOO/52/直搬/bootstrap/逐图/同预算对照） |
| `results_kimi56_r837/*.log` | merge/finalize/search 运行日志 |

复跑（仓库根目录）：
```
python reports\fusion\resident_optimizer\fusion\results_kimi56_r837\kimi56_merge_eval_r837.py
python reports\fusion\resident_optimizer\fusion\results_kimi56_r837\kimi56_fusion_search_r837.py --workers 12 --stages pairs,triples,quads,polish
python reports\fusion\resident_optimizer\fusion\results_kimi56_r837\kimi56_finalize_r837.py
python reports\fusion\resident_optimizer\fusion\results_kimi56_r837\kimi56_fusion_search_r837.py --workers 12 --stages pairs,triples,quads,polish --no-kimi
python reports\fusion\resident_optimizer\fusion\results_kimi56_r837\kimi56_nokimi_compare_r837.py
```
（搜索无随机源、坐标上升确定性；`state_search*_r837.json` 可作为增量断点。注意 `kimi56_all_r827.json` 若被后续再改（当前 54 项/690 框、missing `risk_111,commons_293`），合并脚本会按同一规则重算。）

未改动：`configs/fusion_sources.json`、`src/bbox_fusion.py`、`ui/index.html`、`app/server.py`、GT、其他既有 preds；未 commit。

---

## 9. 给 lead 的 ≤8 行摘要

- **Kimi 票**：56/56、**864 框**（all 54 张 690 框 + last5 的 `risk_111` 23 + `commons_293` 151）；0 越界/0 退化/0 重框、box_id 864 唯一、全部 `container`；10 张 0 框票。last5 另重标 3 张 → 若覆盖为 822 框（敏感性：best .4716、Kimi-only .3172，结论不变）。
- **Kimi-only 56 = AP50 .3157，TP 218/439，preds 864**（R .4966，P@full .2523）；52 子集 .5173（TP194/284）；54 子集 .4010 与 r827 逐位一致；**pilot15 .6497 复算一致**。两张新补 dense 图只召回 17/102 → 从 .4010 掉到 .3157。
- **含 Kimi 56 best（in-sample，exploratory）= AP50 .4674，TP 255/439，preds 1424，FP 1169**。配方：`v3 0.45 + yoloWBF 0.40 + owl 0.10 + kimi 1.00`；conf v3 .47 / yoloWBF .05 / owl .17 / kimi .57；WBF **iou .38 / avg / count_norm=true / drop=none**；24 种源序全 .4674；落盘重读一致。
- **对比**：vs 无 Kimi r817 `.4169` **+5.05pp**（TP −7，preds −2107）；vs r826 rerank `.4205` **+4.69pp**；**vs 同引擎同预算无 Kimi 重搜 `.4290` +3.84pp**（bootstrap +4.17pp，CI [0.97,8.26]）→ 公平口径的 Kimi 净增益约 **+3.8pp**（+.4169 里的 +0.8pp 来自搜索/avg 配方本身）。
- **LOO 去 Kimi**：.4674→**.4044（−6.30pp，TP 228，−27）**；去 v3 −7.05pp、去 yoloWBF −4.58pp、去 owl −1.20pp。含 Kimi 簇 755/1424、TP 223/255（87.5%）；四源全中共识 226 簇/158TP/P69.9%；kimi-only 193 簇仅 11 TP → Kimi 是共识放大器不是独立出框器。
- **52 子集（剔 major4，284 GT）**：含 Kimi best **.6954（TP225，preds759）**；v3 .4794 / r817 .6076 / r826 .6128 / 同预算无 Kimi .6192 → **+8.78pp vs r817，+7.62pp vs 同预算**。
- **pilot15 配方直搬 56（不调参）**：**T1 .3980 / TP244 / preds1501**（缺 deepseek_vlm 槽，3 源 v3 .6@.45 + owl 1.0@.18 + kimi 1.0@.45，iou .46 max CN）；槽位补 yolo T5 .4062；2 源 v3+kimi .4159；旧 best 换 Kimi w=1.0（A1）.4092 —— **全部低于 .4169**。→ 调参与加源不可分：best `.4674` 是同 56 图 in-sample 搜索上界，**不是验收**。
- **建议**：config 不改（默认已含 kimi_vlm，pilot15 探索 .8451）；**不要把 .4674 写成 56 默认/对外成绩**，只标 exploratory 56 best；要升级用 fresh60/新确认 GT 做**零调参预注册复验**。若要 TP≥锚点：`v3+yolo+gdino+kimi`（weighted .52，drop gdino）**.4530 / TP280 / preds3631**。产物：`fusion_kimi_56_r837.md` + `results_kimi56_r837/`。

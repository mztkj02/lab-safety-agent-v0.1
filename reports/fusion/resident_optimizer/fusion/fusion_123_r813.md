# 融合 123 最终报告：无 Kimi 多源容器框融合（r813 → r817）

> 生成：2026-12-21 02:20（Asia/Shanghai）｜范围：`reports/fusion/resident_optimizer/fusion/`（本目录）及引用的 preds/GT/配置；未 commit。
> 本文件是 r813 的最终收尾（r817 重搜 + 56 交叉验证 + 说明），**取代** r813 的中间结果。
> ⚠️ 两个重要历史口径：`results_r813_fast` 的 **.8155 含 Kimi**，按用户决定"多路融合不用 Kimi"**已剔除，不是推荐配置**；`special/*`（CTG2.0 微调、自训 YOLO）经用户拍板"太垃圾可不用"，**已排除**。

## 0. TL;DR（先看这张表）

| 口径 | AP50 | TP/GT | preds | 配置（全部 ≤4 源、全局固定、无逐图逻辑） |
|---|---:|---:|---:|---|
| **pilot15 无 Kimi 最佳（runtime 逐源置信门控，config 默认）** | **0.7918** | 61/71 | 904 | WBF avg(=逐源权重加权均值), count_norm=True, iou_thr=.46；`deepseek_vlm` 1.0 + `coco_yolo_ens` 0.4 + `owlv2` 0.7 (conf_thr .19) + `grounding_dino` 0.5 (conf_thr .33) |
| pilot15 同上搜索上界（仅 GDINO 权重 1.5） | 0.7951 | 61/71 | 904 | 同上，`grounding_dino` 1.5（**in-sample 探索上界**；config 默认压到 0.5 得 .7918） |
| pilot15 无 Kimi 严格"全局统一"（不给逐源 conf 预过滤，conf_thr 全 0；≤4 源） | **0.7579** | 61/71 | 2834 | WBF max, count_norm=True, iou_thr=.50；`vlm_ens` 1.0 + `world_l__P_coco` 1.3 + `grounding_dino` 0.3 + `vlm_v3` 1.0（world LOO 仅 +.0011，实际≈ `vlm_ens+vlm_v3+gdino`） |
| pilot15 无 Kimi 最简强基线（等权 3 源） | 0.7568 | 61/71 | 3041 | WBF max, count_norm=True, iou_thr=.55, 等权 1.0；`vlm_ens` + `vlm_v3` + `grounding_dino`（LOO：gdino +.0664、vlm_ens +.0225、vlm_v3 +.0063） |
| **56 张无 Kimi 搜索最佳（expand56 定稿，含 GDINO 过滤/丢簇）** | **0.4169** | 262/439 | 3531 | WBF：`vlm_v3` 1.0 + `yolo_union50` 1.6 + GDINO(filtered) 0.7 + `yolo_wbf` 0.3；详见 §6 |
| 56 张：三源 clean（去掉仅 GDINO 簇） | 0.4142 | 257/439 | 3563 | `vlm_v3` 1.0 + `yolo_union50` 1.4 + GDINO(conf≥.1 & area≥.12%) 0.15，WBF max/CN/iou .50 |
| 56 张：保守两源（我独立复算） | 0.4057 | 261/439 | 3612 | `vlm_v3` 0.9 + `yolo_union50` 1.3，WBF max/CN/iou .50 |
| 参考：含 Kimi 历史（**已剔除，不推荐**） | 0.8155 | 61/71 | 195 | `vlm_ens` 1.0 + `kimi` 1.0，WBF max/CN/iou .45（`results_r813_fast/`） |

**推荐默认配置 = 上表第二行**（与已落盘的 `configs/fusion_sources.json` 完全一致；`runtime` 为 `src/bbox_fusion.py`，`fuse_sources` 实测 .7918 / .7951 与我 r813 同协议复算一致）。两句话：
- **pilot15（用户确认 GT）推荐**：WBF avg + count_norm + iou .46；VLM 1.0、COCO YOLO 集成 0.4、OWLv2 0.7（仅 conf≥.19）、GroundingDINO 0.5（仅 conf≥.33）；YOLO-World 默认关闭，CTG2 YOLO11s 排除。
- **56 张（AI 预标 GT，诊断）**：pilot15 默认配置直接搬过去只有 .3906；56 上要 `vlm_v3 + yolo_union50` 两源 WBF（≈.4057），GDINO 只在"高置信 + 面积过滤 + 只做第三票（丢掉仅 GDINO 簇）"后 +0.6~0.9pp（.4142–.4169，bootstrap 不显著）。**56 远未到 80；当前源组合的 oracle 覆盖上限只有 67.65%（3 源）/68.56%（+yolo WBF）——.80 在覆盖上就不可达。**

---

## 1. 决策、数据与协议

### 1.1 用户决定（必须遵守）
- **Kimi 剔除**：用户决定"多路融合不用 Kimi"→ 所有含 `kimi` 的组合从推荐/默认/搜索池剔除。历史 `results_r813_fast` 的 .8155（vlm_ens+kimi）只作为"含 Kimi 上界"留档，**不得**写进默认配置或对外报数当作可达指标。
- **自训源剔除**：用户拍板"自训太垃圾可不用"→ `special/ft_*`（CTG2.0 微调）、自训 YOLO 不进搜索/推荐（数据见 §1.4）。
- 允许的源家族：**DeepSeek VLM**（`vlm_ens` / `vlm_v3` / `vlm_v2`）、**COCO YOLO 集成**、**YOLO-World**、**GroundingDINO**、可选 **OWLv2**。

### 1.2 数据与 GT
| 集合 | 图片 | `container` GT | GT 性质 | 用途 |
|---|---:|---:|---|---|
| pilot15 | 15 | 71 | **用户已确认**（`data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`，原 Kimi 预标、人工确认） | 主指标/选型（exploratory，n 很小） |
| 56 | 56 | 439 | **AI 预标，未用户确认**（`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`） | 独立确认集的诊断，不是验收 |

> 56 的 GT 是 AI 预标不是金标；56 上还做过参数选择（expand56 的网格）→ 56 数字**只能当诊断/相对比较**，不能当验收；不从 blind_v1/blind_v2 调参（本轮未触碰）。

### 1.3 评测协议（与 r805/r813/r816 完全一致）
- 类别无关 `container`；**AP50**：所有预测按 conf 降序，贪心匹配 IoU≥0.5（每 GT 至多一次），**all-point 插值 AP**；默认**不按 conf 截断**（只有配置里显式设定的逐源 `conf_thr` 才过滤，如 OWLv2≥.19 / GDINO≥.33 / 56 的 GDINO≥.1+面积≥.12%）。
- 融合方法（r813 定义，`fusion_123_r813.py`）：
  - `wbf`：ZFTurbo 式加权框融合；`conf_type=max`（簇内最大原始 conf）/ `weighted`（= 逐源权重加权均值；**runtime 叫 `avg`**）/ `avg`（无权均值）；`count_norm=True`：`conf *= min(n_boxes,K)/K`，**奖励跨源一致**；
  - `union_nms`：所有框池化，score=conf×weight，贪心 NMS；
  - `greedy_union`：按源优先级依次追加（与已保留框 IoU<thr 才加），score=conf×weight；
  - `wbf_tail`（两阶段）在 r813 fast 上试过，本轮未进 top；不推荐。
- **"全局统一"**：整个数据集用同一套 method / iou_thr / 权重 / 逐源 conf 门控，**没有逐图、逐类逻辑**；每个组合 **≤4 源**。
- 过拟合声明：pilot15 只有 15 图 71 框，所有阈值/权重都在同一 pilot 上选；本文数字是 **exploratory/in-sample**，不是独立验收。image-level bootstrap（按图重采样）给出不确定性区间（§5/§6）。56 只做诊断/交叉验证，不参与"默认配置"的最终选择。

### 1.4 被排除的自训源（实测为什么不用）
- **CTG2.0 微调 YOLO11s**（`special_model/`）：val mAP50 从 epoch5 .6878 训到 epoch15 .8874（best=epoch15），但 **pilot15 container AP50：epoch5 .1531 → epoch10 .1838 → epoch15/best .2517 @640；960 推理最好 .3078；640+TTA .2721**（`special_model/results/ft_*`）。作者零样本 best.pt 更差：vessels-only AP50 **.1434@640 / .1729@768**（全部类别并集 .1259/.1510）。原因（推断）：CTG2.0 是透明玻璃器皿的相界面分割数据，转包围框后只学到玻璃容器；pilot15 是真实 EHS 场景，域差大。
  融合探针（`special_model/results/ctg2_fusion_probe.json`）：`ens_top5+CTG2(640) unionNMS55` = .5733（较 ens .5665 仅 +.68pp，preds 981→1953 翻倍），WBF 大多掉点；不配进默认。
- **自训 YOLO11n**：pilot15 AP50 ≈ **.2199**（`flow_integration/gui_ai_transparency_r810.md`）；远低于 COCO YOLO26l .5210 / COCO YOLO top5 集成 .5665。
- **GLM-4V-flash 的 56 张 bbox 票**（`alt_vlm/glm56/glm56_bbox_r819.md`，独立评估）：GLM-only AP50 **0.0000 / TP1 / 140 框**（同协议 v3 .3366 / TP180 / 567）；56/56 HTTP 成功但 77.9% 框 best IoU<0.1（等距网格假框/空图误报）；融合全部无增益（v3+GLM 仍 .3366；v3+YOLO+GLM .3673 仅 +0 TP；WBF .3346）→ **不能当 56 的融合票，不进 bbox 融合**（仅适合非定位的语义审计）。
- 结论：**自训已试、太差、不纳入**（当前 `configs/fusion_sources.json` 已把 `ctg2_yolo11s` 标 `enabled=false, excluded=true`）；GLM-4V-flash 56 框票同样不纳入。

---

## 2. pilot15 单源基线（无 Kimi 候选 + 上下文参照）

| 源（r813 名 / config 名） | 家族 | boxes | AP50 | TP/71 | preds | precision@full | oracle 覆盖 | 仅此源覆盖 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `vlm_ens` / deepseek_vlm | DeepSeek VLM 三路集成 | 94 | **0.6923** | 53 | 94 | .5638 | 53 (74.65%) | 0 |
| `vlm_v3` | DeepSeek VLM v3 单路 | 69 | 0.6480 | 48 | 69 | .6957 | 48 (67.61%) | 0 |
| `vlm_v2` | DeepSeek VLM v2 单路 | 63 | 0.5781 | 43 | 63 | .6825 | — | 0 |
| `yolo_ens` / coco_yolo_ens | COCO YOLO top5 WBF(max,iou.5) | 981 | 0.5665 | 58 | 981 | .0591 | 58 (81.69%) | 1 |
| `vzoo/world_l__P_coco__full640` / yolo_world | YOLO-World l，P_coco prompt @640 | 1110 | 0.5340 | 55 | 1110 | .0495 | 55 (77.46%) | 0 |
| `openvocab/gdino_tiny_short_800` / grounding_dino | GroundingDINO-tiny short prompt @800 | 4415 | 0.5334 | 60 | 4415 | .0136 | 60 (84.51%) | 1 |
| `openvocab/owlv2_base_default` / owlv2 | OWLv2-base default prompt | 4110 | 0.4761 | 58 | 4110 | .0141 | 58 (81.69%) | 0（ext 内） |
| `kimi`（**已剔除，仅参照**） | Kimi 标框 | 164 | 0.6497 | 57 | 164 | .3476 | 57 | 2（6-set 时） |

> 其他扫描过的 openvocab 源都更弱：gdino_tiny_default .3476、gdino_tiny_core .5018、gdino_tiny_ext .4829、yw_l_640 .4544、owlv2_base_short .4680、yoloe_l .4336、vlm_v1 .5461…（完整列表见 `fusion_123_r813.py --list` / `openvocab/results/openvocab_rows.json`、`vision_zoo/openvocab/rows.json`）。**OWLv2 单源看只有 .4761，但它的高置信头（conf≥.19，约 160 框）是强互补**，见 §5.3。

---

## 3. Oracle coverage 上限（为什么 .80 不是"再调调参"能到的）

### 3.1 pilot15（71 GT）
- **core5**（vlm_ens, vlm_v3, yolo_ens, gdino_tiny_short, world_l_P_coco）= **63/71 = 88.73%**；只算这几个源，任何排序/权重/阈值下 AP50 ≤ 0.8873（oracle 完美排序上限）。
- 加 vlm_v2 / owlv2（ext7）仍是 **63/71**（不增加覆盖）。
- 全量 54 个非 Kimi、非自训已发现源并集 = **66/71 = 92.96%**（+3 GT：`commons_092:8`、`commons_317:3`、`commons_326:4`）。
- 实际用到的组合：严格全局 best（vlm_ens+vlm_v3+gdino+world_l，不含 yolo）= 62/71（87.32%）；runtime 3 源配方（vlm_ens+yolo+owlv2）= 61/71（85.92%）；config 默认 4 源（+gdino）= 63/71（88.73%）。
- core5 未覆盖的 8 个 GT：`commons_092`×6（gi 3,4,8,9,12,13）、`commons_317:3`、`commons_326:4`。
- 因此：**无 Kimi 的 pilot15 理论上限 .8873**；实际最高 .7951（runtime 门控）离上限约 9.2pp（主要是未覆盖 GT + 低置信框排序）。要想 >.80 必须：① 覆盖那 8 个 GT（现有 54 源可再加 3 个）② 极高 precision 排序。Kimi 历史 .8155 正是靠补齐 GT / 更准的框把 recall 拉到 .859 且 AP 过 .80；剔除后最高 .7951，**< .80**。

### 3.2 56 张（439 GT，AI 预标）
- 单源 / 并集：v3 180（41.0%）、yolo_union50 241（54.9%）、yolo_wbf 241、gdino 257（58.5%）；v3∪yolo=267；v3∪yolo∪gdino=**297/439 = 67.65%**（gdino 新增 30 个）；再加 yolo_wbf 源 = 301/439 = 68.56%。
- **3 源 oracle AP50 上限 = .6765**；要 .80 至少需覆盖 351 GT，当前 3 源差 ~54 个 GT（12.3pp）。**56 未过 80 是覆盖不足 + 域差/预标噪声决定的结构性结果，不是在 .41 附近换权重能解决的。**

---

## 4. 搜索设计（可复现）
脚本：`fusion_nokimi_r817.py`（新，复用 `fusion_123_r813.py` 的 `evaluate_fusion / fuse_wbf / fuse_union_nms / fuse_greedy_union / compute_metrics`）、`fusion_nokimi_post_r817.py`（后处理/转移/运行时对齐/parity）。
输出：`results_r817_nokimi/`（`rows_pilot15_nokimi_r817.json`、`summary_pilot15_nokimi_r817.json`、`rows_56_nokimi_r817.json`、`summary_56_nokimi_r817.json`、`best_preds_*`、`post_r817.json`、`meta_*`）；日志 `nokimi_pilot15_r817.log`、`nokimi_56_r817.log`。

- **pilot15 pool（7）**：core5 = {vlm_ens, vlm_v3, yolo_ens, gdino_tiny_short, world_l_P_coco}；extra2 = {vlm_v2, owlv2}。只搜 2–4 源组合（≤4 源）。
  - 阶段：① 全部 C(7,2)=21 对做全网格（union_nms 5 权重×5 iou；greedy_union 两个方向×5 权重×5 iou；WBF 5 权重×5 iou×{max,weighted}，count_norm=True）② 每对最佳 + top7 对做坐标上升微调（权重×iou×conf_type）③ 从 top 对 beam 加第 3、4 源（权重 {0.4,0.6,0.8,1.0}）④ 全部 3/4 源子集等权筛查（WBF max/weighted、union_nms、greedy_union @.50/.55）⑤ top 不同 (method,源集) 候选坐标上升 ⑥ 围绕 core5 最好组合加 vlm_v2/owlv2 扩展臂。共 **4589** 次唯一评测（缓存命中不计）；耗时 370s。
- **56 pool（3）**：`vlm_v3`、`yolo_ens_union50`、`gdino_tiny_short_800`；主臂 = yolo union5（.2802，与 r808 一致）；另一臂把 yolo 换成 WBF yolo_ens（.2877）。同网格 + 坐标上升（pair/triple），共 **1679** 次；耗时 564s。
- **后处理**：对 best 做 LOO（同参数去掉一源重算）、attribution（融合框来源）、oracle coverage（该组合并集）、image-level bootstrap（B=1000，seed 817；按图有放回重采样，重算 AP50；配对差给 95% CI 与 P(diff>0)）；pilot15↔56 的迁移验证；runtime `src/bbox_fusion.py` 数值 parity。
- **搜索规模/多重比较**：pilot15 共 4k+ 配置在 71 个框上比较 → 最高分有乐观偏差；因此报告同时给"等权最简"、"runtime 默认"与 bootstrap 区间，而不是只报 argmax。

---

## 5. pilot15 无 Kimi 结果

### 5.1 严格"全局统一"（逐源 conf 全 0，无逐源预过滤；≤4 源）

**best = AP50 0.7579，TP 61/71，preds 2834（recall .8592，precision@full .0215）**
`vlm_ens` 1.0 + `vzoo/world_l__P_coco__full640` 1.3 + `openvocab/gdino_tiny_short_800` 0.3 + `vlm_v3` 1.0；**WBF `conf_type=max`, `count_norm=True`, `iou_thr=.50`**；该组合 oracle 覆盖 62/71（87.32%）。
→ 但 **world_l 的 LOO 只有 +0.0011**（去掉它 .7568），它出现在 best 里基本是网格噪声；**实际等价于 `vlm_ens+vlm_v3+gdino`**。

**Top 不同组合**（同 combo 只列最佳；完整 4589 行见 `results_r817_nokimi/rows_pilot15_nokimi_r817.json`）

| AP50 | TP | preds | 方法/参数 | 源组合（权重） |
|---:|---:|---:|---|---|
| **0.7579** | 61 | 2834 | WBF max, CN, iou .50 | vlm_ens 1.0 + world_l 1.3 + gdino 0.3 + vlm_v3 1.0 |
| 0.7570 | 61 | 979 | WBF weighted, CN, iou .55 | vlm_ens 1.2 + yolo_ens 0.6 + vlm_v2 0.2（旧 r813_test 锚的细化版） |
| 0.7569 | 61 | 3043 | WBF max, CN, iou .55 | vlm_ens 1.3 + vlm_v3 1.0 + gdino 1.0 |
| 0.7568 | 61 | 3041 | WBF **等权 1.0**, max, CN, iou .55 | vlm_ens + vlm_v3 + gdino（**最简强基线**） |
| 0.7557 | 61 | 3044 | WBF weighted, CN, iou .55 | vlm_ens 1.5 + gdino 1.3 + vlm_v2 0.4 |
| 0.7541 | 61 | 980 | WBF weighted, CN, iou .55 | vlm_ens 0.9 + yolo 1.0 + vlm_v2 0.2 + vlm_v3 0.9 |
| 0.7540 | 61 | 978 | WBF weighted, CN, iou .55 | vlm_v3 1.5 + yolo 0.7 + vlm_v2 0.3 |
| 0.7505 | 61 | 3041 | WBF max, CN, iou .55 | **最佳两源**：vlm_ens 1.0 + gdino 1.3（w=0.8/1.0 亦 .7505） |
| 0.7440 | 61 | 980 | WBF weighted(=avg), CN, iou .55 | 最佳 VLM+YOLO 两源：vlm_ens 1.0 + yolo 0.6 |
| 0.7411 | 61 | 980 | WBF avg(=weighted), CN, iou .55 | 历史锚：vlm_ens 1.0 + yolo 0.5 |
| 0.7411 | — | — | 旧 `r813_test` no-Kimi best（旧池） | vlm_ens 1.0 + yolo 0.5 + vlm_v2 0.3, WBF weighted .55（本轮细化到 .7570） |

**best 的 LOO（同参数去掉一源）**

| 去掉 | 去掉后 AP50 | ΔAP50 | ΔTP | 解读 |
|---|---:|---:|---:|---|
| `vlm_ens` | 0.7059 | **+0.0520** | +2 | 最大锚点 |
| `vlm_v3` | 0.7226 | +0.0353 | +2 | 第二 VLM 精度互补 |
| `gdino_tiny_short` | 0.7329 | +0.0250 | +4 | 提 recall（TP 57→61）但 preds 741→2834 噪声大 |
| `world_l__P_coco` | 0.7568 | **+0.0011** | +1 | 几乎无用（可删） |

**best 的融合框归属**（`F.attribution`，按融合后 `src` 簇统计 TP/FP）——**TP 绝大多数来自共识簇**：
- 4 源共识（gdino+vlm_ens+vlm_v3+world_l）：**46 TP / 9 FP**
- gdino+vlm_ens+vlm_v3：3 TP / 0 FP；gdino+vlm_ens+world_l：4 TP / 5 FP；gdino+world_l：3 TP / 512 FP
- 仅 gdino：1 TP / **2062 FP**；仅 world_l：1 TP / 162 FP；仅 vlm_ens：0 TP / 12 FP；vlm_ens+vlm_v3：1 TP / 9 FP
→ 开放词表源的"单独出框"几乎是纯噪声；WBF `count_norm` 的跨源一致奖励把 46 个 TP 集中在 4 源共识簇，才有 .758。

**等权 3 源（最简强基线）**：`vlm_ens+vlm_v3+gdino` 等权、WBF max/CN/iou .55 → **.7568**，TP 61/preds 3041；LOO：gdino **+.0664**（TP 53→61）、vlm_ens +.0225、vlm_v3 +.0063。
→ 如果只想要"少调参、可解释"的配置：用这个（3 源等权，无逐源 conf 门控）。它和 best .7579 的差 .0011 完全在噪声内。

**Bootstrap（B=1000，按图重采样，seed 817）**
- best .7579：均值 .7908，95% CI **[.5477, .9938]**（15 图方差极大）
- best vs 等权三源 .7568：Δ均值 **−0.0031**，95% CI [−0.0308, +0.0317]，P(better)=.383 → **分不出高低**
- best vs 单源 vlm_ens .6923：Δ **+0.0834**，95% CI [+0.0381, +0.1346]，P(better)=1.000 → **融合相对单源的真实增益**

### 5.2 runtime 逐源 conf 门控（**推荐默认**；对齐 `configs/fusion_sources.json`）

> 额外杠杆：逐源 `conf_thr`（固定全局配置，不是逐图逻辑）。它把 OWLv2 4110 框截到 conf≥.19 的 **178 框**（单源 AP .4578, TP45）、GDINO 4415 框截到 conf≥.33 的 **39 框**（单源 AP .3874, TP29）；两个高置信头 + VLM/YOLO 主导，是把 .7579 → .7918 的关键。

| 版本 | 源、权重、逐源门控 | 方法/参数 | AP50 | TP | preds | bootstrap 均值 [95% CI] |
|---|---|---|---:|---:|---:|---|
| **config 默认（推荐）** | deepseek_vlm 1.0；coco_yolo_ens 0.4；owlv2 0.7 @conf≥.19；grounding_dino 0.5 @conf≥.33 | WBF avg(=weighted), CN, iou .46 | **0.7918** | 61 | 904 | .8019 [.6086, .9578] |
| 搜索上界（in-sample） | 同上，grounding_dino 1.5 | 同上 | 0.7951 | 61 | 904 | .8056 [.6107, .9607] |
| 3 源版（r816 首版） | vlm_ens 1.0；yolo_ens 0.4；owlv2 0.7 @conf≥.20 | WBF weighted(=avg), CN, iou .45 | 0.7782 | 61 | 875 | .7942 [.6033, .9604] |
| config 去掉 GDINO（3 源） | vlm_ens 1.0；yolo_ens 0.4；owlv2 0.7 @conf≥.19 | iou .46 | 0.7797 | 61 | 904 | — |

**config 默认的 LOO**

| 去掉 | 去掉后 AP50 | ΔAP50 | ΔTP |
|---|---:|---:|---:|
| deepseek_vlm (vlm_ens) | 0.6119 | **+0.1799** | +5 |
| coco_yolo_ens | 0.7285 | +0.0633 | +6 |
| owlv2（带 .19 门控） | 0.7348 | +0.0570 | +3 |
| grounding_dino（带 .33 门控） | 0.7797 | +0.0121 | 0 |

**config 默认的归属**（`F.attribution`）：4 源共识（gdino+owlv2+vlm_ens+yolo）**27 TP / 0 FP**；owlv2+vlm_ens+yolo 15 TP / 7 FP；vlm_ens+yolo 11 TP / 11 FP；仅 yolo 2 TP / 690 FP；仅 vlm 1 TP / 17 FP；owlv2-only 0 TP / 34 FP；gdino-only 0 TP / 1 FP。→ 27 个 TP 是 4 源全票，15 个是 OWLv2 第三票补的；**GDINO 没有任何独有 TP**（gdino-only 0 TP / 1 FP；含 gdino 的 29 个 TP 全在多源簇里）——它只在"与 VLM/YOLO 共识"时贡献。**GDINO 的价值在一致票，不是独有框**。
**3 源 .7782 版 LOO**：vlm_ens +.1806、owlv2 +.0595、yolo_ens +.0559；bootstrap 均值 .7942 [.6033,.9604]。

**Bootstrap 配对比较（config 默认 .7918）**
- vs 严格全局 best .7579：Δ **+0.0111**，95% CI [−0.0678, +0.0748]，P=.647 → 不显著（15 图下 .79 与 .76 分不开）
- vs 3 源 .7782：Δ +0.0078，95% CI [−0.0166, +0.0351]，P=.718
- vs 单源 vlm_ens .6923：Δ **+0.0946**，95% CI [+0.0281, +0.1585]，P=.995 → 显著
- 搜索上界 .7951 vs config 默认：Δ +0.0036，95% CI [−0.0009, +0.0134]，P=.884 → GDINO 1.5 只是把共识簇的排序微调，收益在噪声内；**config 默认压到 0.5 更稳**。
- 搜索上界 .7951 vs 严格全局 best .7579：Δ +0.0147，CI [−0.0575, +0.0762]，P=.68 → 不显著。

### 5.3 源贡献小结（pilot15）
- **vlm_ens 绝对核心**：所有配置 LOO 最大（+.052 ~ +.180）；单源 .6923 已是最高。
- **vlm_v3**：精度 .6957 最高；等权三源 / 严格 best 里贡献 +.035 / +.006；属于"锦上添花"。
- **gdino（高置信头）**：严格 best LOO +.025、等权三源 LOO +.066；门控默认里 +.012（TP 不变，改排序）；raw 全量 .5334 但 4415 框是噪声源。
- **owlv2（高置信头）**：raw .4761 最弱单源之一；门控 .19 后 LOO +.057，是 .7782→.7918 的关键补位；raw 全量加进组合基本无益。
- **yolo_ens (coco_yolo_ens)**：严格全局 top 里出现较少（最佳 .7440 两源、.7570 三源等价），但在 56 上是主力（权重 1.3~1.4）；门控默认里 LOO +.063（去 yolo 后 preds 211, TP55）。属于"跨家族 recall 补位"。
- **world_l**：严格 best 里的 LOO 仅 +.0011；门控配置启用反而掉（r816 实测 .7833<.7918）；**默认关**是对的。
- **vlm_v2**：只带来 .7570 这一并列（与 .7568/.7569 同水平），不进默认。

### 5.4 锚点/历史对照（同协议）
- 旧 `results_r813_fast`（**含 Kimi**）：.8155 TP61 preds195（vlm_ens 1.0 + kimi 1.0, WBF max/CN/iou .45；LOO vlm_ens +.1647、kimi +.1361）；含 Kimi 的 oracle 覆盖 64/71=90.14%。→ 用户已决定剔除；**不是 no-Kimi 可达指标**。
- 旧 `results_r813_test`（无 Kimi、旧池无 GDINO-short/YOLO-World）：.7551（vlm_ens 1.0 + yolo .5 + vlm_v2 .3, WBF weighted .55）→ 本轮同组合细化到 .7570。
- 复现锚点：union VLM1.0+YOLO0.3 iou.50 = .7229；union VLM1.0+YOLO0.7 iou.55 = .7246；WBF avg V1+Y.5 iou.55 = .7411；WBF max V1+Y.7 iou.55 = .7272、iou.60 = .7229；WBF avg V1+Y.6 iou.55 = .7440（pair best）。全部与 r816 runtime 复现一致。
- **Kimi 贡献（仅留档）**：vlm_ens+kimi .8155 比 vlm_ens+yolo 等 .72-.74 高 7-9pp，是唯一过 .80 的路线；剔除 Kimi 后 pilot15 最高 .7951（in-sample）/ .7918（默认），**明确低于 .80**。

---

## 6. 56 张无 Kimi 融合（与 `expand56-fusion-r817` 交叉验证）

> 56 GT = `merged_boxes_r786`，439 `container` AI 预标，**未用户确认**；以下均为诊断/exploratory；参数在 56 上选过，不是验收。与 expand56 的 `expand56_fusion_r817.py` / `results_r817/summary_r817.json` / `expand56_fusion_r817.md` 对齐，并独立复算关键数。

### 6.1 单源
| 源 | AP50 | TP/439 | preds |
|---|---:|---:|---:|
| `vlm_v3` | 0.3366 | 180 | 567 |
| `yolo_ens`（top5 WBF max iou.50） | 0.2877 | 241 | 3411 |
| `yolo_ens_union50`（r808 union5，**主臂**） | 0.2802 | 241 | 3457 |
| `gdino_tiny_short_800` | 0.2254 | 257 | 16741 |

### 6.2 结果阶梯（无 Kimi、无自训）
| 配方 | AP50 | TP/439 | preds | 备注 |
|---|---:|---:|---:|---|
| r808 anchor union：v3 全保留 + yolo_union5 w=.7 去重并集 | 0.3673 | 250 | 3633 | 复现 r808；同协议 greedy 版 .3668→+GDINO .3696 |
| **WBF 两源**：v3 1.0 + yolo_union50 1.3，max/CN/iou .50 | **0.4023** | 259 | 3610 | 我独立复算 = .4023（与 expand56 一致） |
| **WBF 两源**：v3 0.9 + yolo_union50 1.3（≈1.0/1.4），max/CN/iou .50 | **0.4057** | 261 | 3612 | 我的搜索 best（refine）；1.0/1.4 同为 .4057 |
| WBF 两源：v3 1.0 + yolo_wbf(.2877) 1.4，max/CN/iou .50 | 0.3909 | 258 | 3411 | 换 WBF yolo 反而更差；WBF 臂最好 .3954（weighted,w 1.1/.4） |
| WBF 3 源（未过滤 GDINO）：v3 + yoloU5 + GDINO | 0.3914 | — | — | 加全量 GDINO 掉点（yoloU5+gdino+v3 refine，best） |
| WBF 3 源 + **GDINO 过滤**（conf≥.1 & 相对面积≥.12%，w .15），不去簇 | 0.4115 | 257 | 4038 | expand56 定稿；我独立复算 = .4115 |
| 同上，**丢掉"仅 GDINO"簇**（clean） | **0.4142** | 257 | 3563 | expand56；我复算 = .4142（GDINO-only 簇 475 个 0 TP） |
| 改用面积≥.15% + yolo 1.6 + gdino .7 | 0.4161 | 260 | 3535 | expand56 定稿 |
| 4 源：再 + yolo_wbf 臂 0.3 | **0.4169** | 262 | 3531 | expand56 搜索最佳（仅 +0.08pt，噪声） |

- **GAIN 显著性**（expand56 B=500 按图 bootstrap；我 B=500 独立复算一致）：3 源 best vs 两源（1.4）**+0.0055~+0.0078，95% CI ≈ [−0.007, +0.018]，P(diff>0)≈.81–.83 → 不显著**。
- **GDINO 在 56 的正确用法**：raw/低阈加进 WBF 掉点；只有 conf≥.1 且相对面积≥.12% 过滤后的 ~1714 框、且**只作为第三票**（丢掉 475 个仅 GDINO 簇）才有 +0.6~0.9pp；它独有的 30 个 GT 中仅 5 个 conf≥.1 → "高召回但排序差"。
- **56 上的推荐**：保守报 **.4057（两源 WBF v3 0.9 + yoloU5 1.3）**；要更高可报 **.4142（3 源 clean）**；搜索最佳 **.4169（4 源，56 上调参，非验收）**。pilot15 的 .7918 配方不能照搬：见 §6.3。

### 6.3 pilot15 ↔ 56 迁移（说明两边权重不可互换）
| 方向 | 配方 | AP50 | 结论 |
|---|---|---:|---|
| **p15 config 默认 → 56** | v3 1.0 + yoloU5 0.4 + gdino 0.5@conf≥.33，WBF avg/CN/iou .46（owlv2 56 无 preds） | **0.3906** | 差于 56 两源 .4057；OWLv2 缺环 + 56 需更高 yolo 权重 |
| p15 上界（gdino 1.5）→ 56 | 同上 gdino 1.5 | 0.3941 | 同上 |
| p15 3 源 .7782 版 → 56 | v3 1.0 + yoloU5 0.4，WBF weighted/CN/iou .45（owlv2 丢） | 0.3918 | 同上 |
| p15 3 源 + gdino .7 → 56 | v3 1.0 + yolo .4 + gdino .7（未过滤 GDINO） | 0.3318 | 坏 |
| p15 严格全局 best → 56 | v3 2.0 + gdino 0.3，WBF max/CN/iou .50（world_l 无 56 preds 被丢） | 0.3755 | 迁移差 |
| p15 最佳 pair（vlm_ens+gdino .7505）→ 56 | v3 1.0 + gdino 1.3，max/CN/iou .55 | 0.3808 | 迁移差 |
| 56 两源 best → pilot15（vlm_ens 代 v3） | vlm_ens 0.9 + yolo_ens 1.3，max/CN/iou .50 | 0.7125 (TP59) | 远低于 p15 best .7579/.7951 |
| 56 两源 best → pilot15（vlm_v3） | vlm_v3 0.9 + yolo_ens 1.3，max/CN/iou .50 | 0.7003 (TP59) | 同上 |
| 56 clean 3 源 → pilot15 | vlm_ens 1.0 + yolo_ens 1.4 + gdino(.1/.12%) .15，max/CN/iou .50 | 0.7101 | 远低于 p15 best |
| 56 clean 3 源 → pilot15（v3 替 vlm_ens） | vlm_v3 1.0 + yolo_ens 1.4 + gdino .15 | 0.7014 | 同上 |

→ **数据集不同，最优权重/门控明显不同**：pilot15 靠 VLM 主导 + OWLv2/GDINO 高置信头；56 靠 yolo 权重大（1.3~1.4）+ VLM 辅助 + GDINO 共识票。**不要**把 56 调出的权重写进默认配置；56 的权重只作该集合的诊断。

### 6.4 "56 张未过 80"的结论
- 56 无 Kimi 最高 **.4169**（搜索最佳，4 源）/ .4142（3 源 clean）/ .4057（两源）；离 .80 差 **38pp**。
- 原因不在调参：**oracle 覆盖上限 67.65%（3 源）/68.56%（4 源）**，即使完美排序也到不了 .80；单源 recall：v3 41.0%、yolo 54.9%、GDINO 58.5%；再加 GDINO 的 30 个新增 GT 几乎都是低置信框（排序差），WBF 下只在"共识簇"里贡献，纯 GDINO 簇 475 个 0 TP。
- 56 GT 是 AI 预标，未用户确认，本身有噪声；56 还用于挑参 → 只能诊断不能验收。**结论：当前无 Kimi、无自训可得源下，56 张 AP50 目标 .80 不可达；需要新增覆盖或更强模型，而不是继续在 .4 附近调权。**
- 若要 56 接近 .80：至少需要把覆盖从 297/439 提到 ≥351/439（补 54 个 GT 的源），同时把排序质量（尤其开放词表源）从当前 .41 提上去；可补 OWLv2@56（未跑）、更强 GDINO（base 权重已在 `openvocab/weights/hf/IDEA-Research__grounding-dino-base`，未评测）、或更好的 VLM 框模型（v3.1）。

---

## 7. 推荐配置（与 `configs/fusion_sources.json` 对齐）

`configs/fusion_sources.json`（runtime 侧已落盘）默认值与我复算一致；`src/bbox_fusion.py::fuse_sources` 实跑 .7918（config 默认）/ .7951（GDINO 1.5）与 r813 同协议复算 **逐位一致**（`post_r817.json.runtime_parity`）。建议以该 config 默认作为 **无 Kimi 多路融合默认**：

```jsonc
// 摘自 configs/fusion_sources.json（默认段 + 关键源；全文以该文件为准）
"defaults": {"method": "wbf", "iou_thr": 0.46, "conf_thr": 0.0,
             "conf_type": "avg",          // runtime avg == r813 weighted（逐源权重加权均值）
             "count_norm": true, "max_det": 300, "user_model_weight": 0.3},
"sources": [
  {"name": "deepseek_vlm",   "weight": 1.0, "enabled": true,  "conf_thr": 0.0},
  {"name": "coco_yolo_ens",  "weight": 0.4, "enabled": true,  "conf_thr": 0.0},
  {"name": "grounding_dino", "weight": 0.5, "enabled": true,  "conf_thr": 0.33},  // 仅高置信头
  {"name": "owlv2",          "weight": 0.7, "enabled": true,  "conf_thr": 0.19},  // 仅高置信头
  {"name": "yolo_world",     "weight": 0.15,"enabled": false, "conf_thr": 0.40, "accept_any_label": true},  // 默认关；raw label=cup/bottle…，accept_any_label 放行；开启会掉 (.7833<.7918)
  {"name": "ctg2_yolo11s",   "weight": 0.3, "enabled": false, "excluded": true}   // 自训，已排除
]
```

- **为什么不是"纯 WBF 等权"**：conf 门控是关键。去掉逐源 conf 门控、严格全局统一的 ≤4 源最佳只有 **.7579**（`vlm_ens 1.0 + world_l 1.3 + gdino .3 + vlm_v3 1.0`，WBF max/CN/iou .50）；而 runtime 门控后 **.7918**（默认）/.7951（GDINO 1.5）。逐源门控的作用：OWLv2 从 4110 框（单源 AP .4761）截到 conf≥.19 的 **178 框**（单源 AP .4578，TP45，precision .253）；GDINO 从 4415 框（.5334）截到 conf≥.33 的 **39 框**（单源 AP .3874，TP29，precision .744）。**若部署环境不允许逐源 conf_thr**，退回 .7579 配方（或等权三源 vlm_ens+vlm_v3+gdino .7568）。
- **config 的 `iou_thr=.46`** 也是 pilot15 调出来的（.45→.46 小幅）；`iou_thr` 敏感：.45 时开 OWLv2 的 3 源 .7782；配 GDINO 后 .46→.7918。属于 in-sample 细节，报告标注。
- **map（r813 预测名 → config/registry 名）**：`vlm_ens→deepseek_vlm`（pilot15）/ `vlm_v3→deepseek_vlm`（56）；`yolo_ens→coco_yolo_ens`；`openvocab/gdino_tiny_short_800→grounding_dino`；`openvocab/owlv2_base_default→owlv2`；`vzoo/world_l__P_coco__full640→yolo_world`（默认关）；`ctg2_yolo11s`（自训，excluded）；`kimi` 不在 config/registry（剔除）。
- 历史锚点（复现用，均 pilot15）：union_nms VLM1.0+YOLO0.3 iou.50 = .7229；union VLM1.0+YOLO0.7 iou.55 = .7246；WBF avg VLM1.0+YOLO0.5 iou.55 CN = .7411；WBF max VLM1.0+YOLO0.7 iou.55 = .7272 / iou.60 = .7229；WBF avg VLM1.0+YOLO0.6 iou.55 CN = .7440（pair best）。`r813_test` 旧池无 Kimi 最佳 = .7551（vlm_ens1.0+yolo.5+vlm_v2.3, WBF weighted .55）→ 本轮已被 .7579/.7918 超过。
- **使用注意**：
  - `src/bbox_fusion.py` 的相对路径以**仓库根**解析；传临时 config 时用绝对路径或仓库根相对路径（否则 `load_sources` 读不到源会回落空配置 → 例如 AP 掉到 .69）。
  - `fuse_sources` 现在 explicit `conf_thr/iou_thr` 会覆盖逐源配置——不要随手传全局 `conf_thr`，否则会抹掉 .19/.33 门控。
  - **`yolo_world` 的 preds 的 `label` 仍是 COCO 原类名**（`cup`/`bottle`/`bowl`/`wine glass`…），而 runtime `fuse_wbf(label='container')` 原先按 label 过滤 → **会整源丢掉**。实测（补丁前）：严格全局 best 用 runtime 算只有 **.7509**（=3 源，无 world）；传 `label=None` 后 = **.7579**（与 r813 一致）。**fusion-runtime-r816 已修（02:23）**：`src/bbox_fusion.py` 支持逐源 `label=None`，config 的 `yolo_world` 新增 `"accept_any_label": true`，`fuse_sources` 自动放开该源标签过滤并把输出 label 归一为 `container`；加回归测试（启用 yolo_world 后 raw world 30 框 conf≥.4 可通过且全为 container）。默认关闭 → .7918/.7951 不变（r816 已重跑全 eval all True；19 passed）。启用 yolo_world 时保持 `accept_any_label: true` 即可。
  - `configs/fusion_sources.json` 归 fusion-runtime-r816 维护，本报告只读对齐，未改；最近一次更新 02:23 仅加 `yolo_world.accept_any_label=true`（`defaults` 仍 wbf/avg/CN/iou .46，权重未变，.7918/.7951 不变）。

---

## 8. 哪些源有用 / 没用（结论）

**有用（进默认）**
- `vlm_ens`（deepseek_vlm）：pilot15 最强单源 .6923（TP53/preds94，precision .5638）；WBF 的锚点；LOO 贡献最大（§5）。
- `coco_yolo_ens`：recall 补位（TP 58，.8169），与 VLM 跨家族互补；pilot15 pair .7440；56 上 yolo 权重拉到 1.3~1.4 后是主力（56 两源 .4057）。
- `owlv2`（**仅 conf≥.19 高置信头**）：原始 .4761/4110 框是噪声；高置信头与 VLM/YOLO 互补，是把 pilot15 从 .7797 推到 .7918 的关键之一；去掉它或把门控放掉，pilot15 掉回 .73-.78。
- `grounding_dino`（**仅 conf≥.33 高置信头**）：原始 .5334/4415 框高召回低精度；高置信头给 pilot15 +1.2pp（.7797→.7918）；56 上只在"高置信+面积过滤+只做共识票"后 +0.6~0.9pp（不显著）。

**有条件有用**
- `vlm_v3`：pilot15 上是精度最高的单路（.6480，precision .6957），等权三源 .7568、严格全局 best .7579 都含它；但和 vlm_ens 同家族（相关性高），默认可不单列（vlm_ens 已是三路集成）；56 上它是唯一 VLM，必用。
- `vlm_v2`：pilot15 上单源 .5781，只在部分组合里 +0.1~0.5pp 边缘（.7570 vs .7569），不进默认。
- `yolo_world`（world_l P_coco .5340）：严格全局 best .7579 里权重 1.3 有一点贡献（但 LOO 仅 +.0011，可忽略），**在 runtime 门控配置下启用会掉**（r816 实测 .7833<.7918）→ 默认关；只在"不搞逐源门控"的 fallback 配方里可用。

**没用 / 有害 / 剔除**
- `kimi`：用户决定剔除（历史 .8155 不推荐）。
- 自训 `ctg2_yolo11s`（.2517 best@640 / .3078@960 / 作者 .1434-.1729 / 自训 YOLO11n .2199）：太差，不纳入；融合只 +.68pp 且框数翻倍。
- 全量 GDINO / OWLv2（不门控）加进等权组合会掉点（等权 4 源 .7482 < 三源 .7568；vlm_ens+yolo+gdino 等权不如 pair）；规范是"高置信门控/共识票"而不是"全量倒进去"。
- 56 上 `yolo_ens` WBF 版（.2877）当第二源不如 `yolo_union50`（.2802）：WBF 臂最好只 .3954 vs union50 臂 .4057；yolo 版本固定用 union5。

---

## 9. 下一步（含：CTG2.0 微调模型如果变好，怎么加）

### 9.1 如果 CTG2.0 / 自训 YOLO 后续版本有提升（准入门槛 + 接入流程）
**现状**：CTG2.0 微调 epoch15/best 在 pilot15 只有 .2517（640）/ .3078（960），作者权重 .1434-.1729，自训 YOLO11n .2199 → 远低于候选单源（GDINO .5334、YOLO 集成 .5665、VLM .6923），**已排除**。若未来重训/换数据后有提升，按以下门槛与步骤**再加**：

1. **单源准入（先不融合）**：同 r805 协议在 pilot15 与 56 上出单源 AP50/TP/recall/oracle 覆盖，并算 unique GT。建议门槛：pilot15 单源 AP50 **≥ .50**（至少到 GDINO 水平）且 unique GT ≥2；或 56 单源 AP50 ≥ .30 且新增覆盖 ≥20 GT。达不到 → 只进"候选/实验源"，不进默认（`enabled=false`）。
2. **小权重进池（≤4 源）**：只作为第 3/4 源加进当前最佳 WBF，权重网格 {0.3,0.5,0.7,1.0}，保持全局 method/iou/conf 门控；先 pilot15 网格，再 56 复核。**接受条件**：pilot15 AP50 提升 ≥0.01 且在 56 上不降（或降 ≤.005）；bootstrap 差值 95% CI 不跨 0（或至少 P>0.9）。不满足 → 不入默认。
3. **配置接入**：把新源作为新条目加进 `configs/fusion_sources.json`（`enabled:false` 起步；`family`、`tier`、`tested_on_pilot15_ap50`、`conf_thr`、`weight`），同时 `configs/model_registry.json` 加 `fusion_source:true` 条目；`src/bbox_fusion.py` 自动读取。**不要**改 `ctg2_yolo11s` 的 `excluded` 去硬塞；新增独立 id（如 `ctg2_yolo11s_r818`）以便回溯。
4. **防重复计数**：CTG2.0 训练数据/标签与 COCO YOLO 或 VLM 伪标可能相关；给 ≤0.5 权重，依赖 `count_norm` 奖励跨源共识；若与某现有源框高度重合（同一 GT 的 IoU 匹配重合度高），先降权或去重再评。
5. **回归/记录**：更新 `configs/fusion_sources.json` → 跑 `scripts/fusion_eval_r816.py`（或把新源 preds 加进 `fusion_nokimi_r817.py` 的 pool 后重跑）→ 重算 pilot15/56、LOO、bootstrap、oracle；不碰 blind_v1/blind_v2；在报告里写"新源单源 AP、融合 Δ、是否显著、是否入默认"。
6. **若只到 56 可用（无 pilot15）**：只作 56 诊断源，先别进默认（pilot15 是用户确认 GT 的主指标）。

### 9.2 其他更高优先级的下一步（比继续调权更可能提升）
- **补 OWLv2 的 56 预测**：当前 .7918 配方依赖 OWLv2 高置信头，但 56 没跑 OWLv2 → 无法验证 .79 配方能否迁移；补齐后重测 56（56 上 yolo 权重大，可能还要改 iou/权重）。
- **抬高 recall 天花板**：pilot15 core5 缺 8 个 GT；56 3 源只覆盖 297/439。可试已下载未评测的 `grounding-dino-base`（`openvocab/weights/hf/IDEA-Research__grounding-dino-base`，933MB）与更多 YOLO-World prompt/尺寸；或 56 上漏的 142 GT 做人工/主动学习。
- **更强 VLM 框模型**（v3.1 / 新视觉模型）：vlm_ens 是 pilot15 单源 .6923 的锚；比继续加弱 open-vocab 源更直接。
- **收紧评估**：若要对外报 .79，需要用户确认的独立集（不是 56 的 AI 预标、不是 pilot15 上选的参）；否则统一口径写"pilot15 exploratory in-sample .7918（默认）/.7951（上界）"。

---

## 10. 产物 / 复现

**本目录新增（r817）**
- `fusion_nokimi_r817.py` — 无 Kimi ≤4 源搜索（pilot15 7 源 + 56 3 源），写 `results_r817_nokimi/`
- `fusion_nokimi_post_r817.py` — runtime 配方复算/LOO/bootstrap、oracle 上限、p15↔56 迁移、`bbox_fusion` parity
- `results_r817_nokimi/`：`rows_pilot15_nokimi_r817.json`（全量 4589 rows）、`summary_pilot15_nokimi_r817.json`、`rows_56_nokimi_r817.json`、`summary_56_nokimi_r817.json`、`best_preds_pilot15_nokimi_r817.json`（严格全局 best .7579）、`best_preds_pilot15_core5_r817.json`、`best_preds_pilot15_runtime7782_r817.json`（3 源 .7782 配方留档）、`best_preds_56_nokimi_r817.json`（56 两源 .4057）、`post_r817.json`（含 config 默认 .7918/.7951 的 LOO/bootstrap/parity）、`meta_*_nokimi_r817.json`
- 日志：`nokimi_pilot15_r817.log`、`nokimi_56_r817.log`
- 本报告：`fusion_123_r813.md`

**同目录/相关引用（他人在写，未改）**
- 共享评测/融合原语：`fusion_123_r813.py`（未改；`results_r813_fast/` 含 Kimi 旧结果仅留档；`results_r813_test/` 旧池 .7551）
- 56 融合（expand56）：`expand56_fusion_r817.py`、`results_r817/summary_r817.json`、`expand56_fusion_r817.md`
- 融合 runtime：`src/bbox_fusion.py`、`configs/fusion_sources.json`、`scripts/fusion_eval_r816.py`、`tests/test_bbox_fusion*`、`runtime_r816_results.json`（fusion-runtime-r816）
- CTG2.0：`special_model/special_dataset_r817.md`、`special_model/results/ft_*.json`、`special_model/results/ctg2_fusion_probe.json`
- GT：`data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`、`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`

**复现命令**（cwd = 本目录；用项目 `.venv`）
```powershell
$py = 'D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe'
& $py -u fusion_nokimi_r817.py --suite pilot15 --boot 1000   # ~6-7 min；写 summary/rows/best_preds
& $py -u fusion_nokimi_r817.py --suite 56      --boot 1000   # ~9 min；两臂（yolo union5 / yolo WBF）
& $py -u fusion_nokimi_post_r817.py                         # 后处理：.7918/.7951 LOO/CI/迁移/parity
```
（pilot15 与 56 可并行；共享 `results_r817_nokimi/`，输出文件名按套件区分，只有 `_tmp_cfg.json` 会互相覆盖、无影响。）

**主要数字的复核路径**：`summary_pilot15_nokimi_r817.json`（best / discovery / bootstrap / transfer）→ `post_r817.json`（runtime .7918/.7951、LOO、CI、迁移、parity）→ `summary_56_nokimi_r817.json`（56 两臂）→ `expand56` 的 `results_r817/summary_r817.json`（GDINO 过滤/丢簇的 .4115/.4142/.4161/.4169）。

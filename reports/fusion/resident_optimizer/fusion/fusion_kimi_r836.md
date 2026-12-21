# 把 Kimi 重新纳入多路融合：pilot15 重搜 + 配置更新（r836）

> **一句话**：用户 2026-12-21 07:40 授权 Kimi Code 可用于识图、可加进多路融合后，在 8 个候选源、≤4 源、WBF 全参数搜索（74,637 次评测）中得到**含 Kimi 新最佳 pilot15 AP50 = 0.8451**（TP 63/71，preds 252，FP 189），配方为
> `deepseek_vlm(vlm_ens) 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0`，逐源 `conf_thr`：owlv2 ≥.18、vlm_v3 ≥.45、kimi_vlm ≥.45，WBF `conf_type=max`、`count_norm=true`、`iou_thr=.46`。
> 相对无 Kimi 旧 config 默认（.7918）**+5.33pp**，相对无 Kimi 搜索上界（.7951）**+5.00pp**；同参数 LOO 去掉 Kimi 后掉 **−12.27pp**（AP50 .7224，TP 56）。**全部为 pilot15 同集 in-sample 探索，不是独立验收。**
>
> 56 张：Kimi 票在任务下发时约 27/56；r827 后台补票在 r836 工作期间从 37 涨到 50、重试中到 **51/56（快照 2026-12-21 07:56:03 +08:00）**，仍缺 5 张 + 10 张 0 框票，**因此 r836 不计算「56 含 Kimi 融合」**（缺口与补票计划见 §6）。

- 生成时间：2026-12-21 07:56（Asia/Shanghai）
- 引擎：`src/bbox_fusion.py` → `fuse_wbf` / `fuse_sources` + `compute_ap50`（与 r816/r817 同 runtime 口径；`scripts/fusion_eval_r816.py` 的 `.7918/.7951` 复算一致）
- 本轮不改：`ui/index.html`、`app/server.py`、`src/bbox_fusion.py`；不 commit。
- 产物目录：`reports/fusion/resident_optimizer/fusion/results_kimi_r836/`

---

## 0. 结论速览

| 方案 | AP50 | TP/71 | preds | 配方（WBF；未注明则 conf_thr=0） |
|---|---:|---:|---:|---|
| **r836 含 Kimi 最佳 = 新 config 默认** | **0.8451** | **63** | **252** | `vlm_ens 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi 1.0`；conf：owlv2 .18、vlm_v3 .45、kimi .45；**max / CN / iou .46** |
| 无 Kimi 旧 config 默认（r816 锚点） | 0.7918 | 61 | 904 | `vlm_ens 1.0 + yolo_ens 0.4 + owlv2 0.7 + gdino 0.5`；conf：owlv2 .19、gdino .33；**avg / CN / iou .46** |
| 无 Kimi 搜索上界（r816 锚点） | 0.7951 | 61 | 904 | 同上但 gdino 1.5 |
| 历史含 Kimi 2 源（r813_fast） | 0.8155 | 61 | 195 | `vlm_ens 1.0 + kimi 1.0`；max / CN / iou .45 |
| r836 2 源最佳 | 0.8203 | 61 | 116 | `vlm_ens 1.0 + kimi 1.2`；kimi conf .45；max / CN / iou .44 |
| r836 3 源最佳 | 0.8332 | 62 | 217 | `vlm_ens 1.0 + owlv2 0.4 + kimi 1.5`；conf：owlv2 .20、kimi .45；max / CN / iou .55 |
| **r836 4 源最佳** | **0.8451** | **63** | **252** | 见第一行 |
| r836 4 源最高 TP（次优 AP） | 0.8338 | 64 | 299 | `owlv2 0.5 + vlm_v3 1.2 + vlm_v2 0.1 + kimi 1.0`；conf：.15/.45/.35/.45；mean / CN / iou .44 |

- **相对无 Kimi `.7918` 增益：AP50 +0.0533（+5.33pp），TP 61→63（+2），preds 904→252（−652，−72.1%）。** 相对无 Kimi 搜索上界 `.7951` 增益 +0.0500。相对历史含 Kimi `.8155` 增益 +0.0296。
- **LOO（同参数去掉单源，不重新调参）：去 Kimi → AP50 0.7224（−0.1227，TP 56，preds 229）；去 vlm_ens → 0.7836（−0.0615）；去 owlv2 → 0.8103（−0.0348）；去 vlm_v3 → 0.8339（−0.0112）。** Kimi 是贡献最大的单源。
- 逐图 TP 变化（旧默认 → 新最佳）：`commons_092` **8/15 → 11/15（+3）**，`extheat_015` 6/6 → 5/6（−1），其余 13 张不变；总 TP 61→63。见 §2.2。
- 24 种源顺序扰动下 `fuse_sources` AP50 仅 0.8451–0.8452，config 默认与搜索最佳**逐字复算一致**（`config_check_r836.json`，`all_ok=true`）。

---

## 1. 搜索设置与覆盖

### 1.1 搜索池（8 源，≤4 源组合）

搜索用 r813 的 legacy 名称，与 config 名称的映射如下（`config_sources` 字段在 `summary_kimi_r836.json` 每一行都有）：

| legacy（r813/r817 名） | config `name` | preds 文件 | 单源 AP50 | TP/71 | 框数 |
|---|---|---|---:|---:|---:|
| `vlm_ens` | `deepseek_vlm` | `reports/fusion/vlm_bbox_pilot15_r798/ensemble_boxes_pilot15.json` | 0.6923 | 53 | 94 |
| `kimi` | `kimi_vlm` | `results_kimi_r836/kimi_boxes_pilot15_r836.json`（由 r813 原文件转格式） | 0.6497 | 57 | 164 |
| `vlm_v3` | `vlm_v3`（本轮补注册） | `reports/fusion/vlm_bbox_pilot15_r798/boxes_v3_container.json` | 0.6480 | 48 | 69 |
| `vlm_v2` | （未注册，仅在搜索池） | `reports/fusion/vlm_bbox_pilot15_r798/boxes_v2.json` | 0.5781 | 43 | 63 |
| `yolo_ens` | `coco_yolo_ens` | `reports/fusion/resident_optimizer/yolo_rescue/preds/ens_top5_WBF_max_iou50.json` | 0.5665 | 58 | 981 |
| `yolo_world` | `yolo_world`（accept_any_label） | `reports/fusion/resident_optimizer/vision_zoo/openvocab/preds/world_l__P_coco__full640.json` | 0.5340 | 55 | 1110 |
| `gdino` | `grounding_dino` | `reports/fusion/resident_optimizer/openvocab/preds/gdino_tiny_short_800.json` | 0.5334 | 60 | 4415 |
| `owlv2` | `owlv2` | `reports/fusion/resident_optimizer/openvocab/preds/owlv2_base_default.json` | 0.4761 | 58 | 4110 |

- 全部单源数字用 `bbox_fusion.compute_ap50` 复算，与 r813/r816 一致；Kimi-only 0.6497 与 r813 报告一致。
- 未纳入搜索：`ctg2_yolo11s`（用户已拍板 excluded）、自训 YOLO11n、GLM/MiniMax（仅评估票，非容器 bbox 融合源）。
- 协议：pilot15 15 张 / 71 个 container GT（**用户确认的 Kimi 预标注框，非人画**）；全量预测不截断，按 conf 降序贪心匹配 IoU≥0.5，all-point 插值 AP50（与 r813/r816/r817 相同）。

### 1.2 搜索阶段与规模

| 阶段 | 内容 | 评测数 |
|---|---|---:|
| stage1 pair | 28 个源对 × 权重 `{0.05,0.1,0.15,0.2,0.25,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1.0,1.2,1.5,2.0,3.0}` × iou `{.35,.40,.42,.44,.45,.46,.48,.50,.52,.55,.58,.60,.65,.70}` × conf_type `{max,avg}` × count_norm `{T,F}` | 26,656 |
| stage2 add3 | 40 个 pair 种子（每对最佳 + 前 12 对次佳）→ 加第 3 源：权重 14 档 × 逐源 conf_thr 8–12 档 | 32,088 |
| stage3 sweep3 | 3 源 top 配置扫 iou × conf_type `{max,avg,mean}` × count_norm | 2,940 |
| stage3 refine3 | 10 个 3 源组合坐标上升（权重/iou/conf_type/count_norm/逐源 conf_thr） | 2,387 |
| stage4 add4 | 8 个 3 源种子 → 加第 4 源（权重 × conf_thr） | 5,544 |
| stage4 sweep4 | 4 源 top 配置扫 iou × conf_type × count_norm | 2,520 |
| stage4 refine4 | 8 个 4 源组合坐标上升 | 1,938 |
| stage5 refine2 | 4 个 2 源组合坐标上升（含 `vlm_ens+kimi`） | 564 |
| **合计** | **评测调用 74,637 次；入排序行 69,770** | **74,637** |

- 权重搜索在 pair 阶段锚定一个源为 1.0（优先级 `vlm_ens > kimi > vlm_v3 > vlm_v2 > yolo_ens > yolo_world > gdino > owlv2`），其余为相对权重；refine 阶段固定锚点为 1.0、其他源在 19 档权重里坐标上升，避免整体缩放冗余。
- 逐源 conf_thr 是搜索的一部分：小源 `{0,.05,.1,...,.8}`，大源（yolo_ens/gdino/owlv2/yolo_world）`{0,.02,.05,.08,.1,.12,.15,.18,.19,.2,.22,.25,.28,.3,.32,.33,.35,.38,.4,.42,.45,.48,.5,.55,.6}`；这沿用 r816 无 Kimi 默认（gdino .33 / owlv2 .19）的口径，并未额外引入新的后处理。
- 搜索是**启发式**（穷举 pair + 前向加源 + 局部 refine），不构成全局最优证明；完整 69,770 行（按 AP50 降序）见 `rows_top5000_kimi_r836.json`（前 5000 行），汇总见 `summary_kimi_r836.json`。

### 1.3 锚点复算（先验证引擎，再看新结果）

| 锚点 | 期望 | 本脚本复算 |
|---|---:|---:|
| 历史 `vlm_ens+kimi` 1.0/1.0，iou .45，max，CN | 0.8155（TP61，preds195） | **0.8155 / 61 / 195** |
| 无 Kimi 旧 config 默认 | 0.7918（TP61，preds904） | **0.7918 / 61 / 904** |
| 无 Kimi 搜索上界 | 0.7951（TP61，preds904） | **0.7951 / 61 / 904** |

`summary_kimi_r836.json:anchor_checks` 与 `config_check_r836.json:pre_change` 均有记录。说明：lead 任务消息里 `.8155` 的权重记为「似为 vlm_ens 1.0 + kimi ?」；本轮由 `results_r813_fast/rows_pilot15_r813.json` 与 runtime 复算确认 **vlm_ens 1.0 + kimi 1.0**（r813 的 `fuse_wbf` 权重按均值归一，`max` 下不影响置信度，仅影响框坐标；runtime 直接权重亦复现同一 AP）。

---

## 2. 新最佳配方（pilot15）

### 2.1 配方

```
engine      : src/bbox_fusion.py  fuse_wbf（等价 fuse_sources 默认）
sources     : deepseek_vlm(=vlm_ens) 1.5
              owlv2                  1.0   conf_thr >= 0.18
              vlm_v3                 0.6   conf_thr >= 0.45
              kimi_vlm(=kimi)        1.0   conf_thr >= 0.45
              deepseek_vlm conf_thr 0.0（不截断）
method      : wbf
iou_thr     : 0.46
conf_type   : max
count_norm  : true
max_det     : 300
```
来源顺序（影响 WBF 平局与 `fuse_sources` 传入 predictions 键顺序）：`deepseek_vlm, owlv2, vlm_v3, kimi_vlm`（= config 启用顺序）。24 种排列 AP50 0.8451–0.8452。

**指标**：AP50 **0.8451**；TP **63/71**；preds **252**；FP 189；recall **0.8873**；precision_at_full **0.2500**。

- 原始最佳行：`summary_kimi_r836.json:best`；最佳预测：`results_kimi_r836/best_preds_pilot15_kimi_r836.json`（15 张、252 框，含每框 sources/conf/xyxy）。
- 搜索最佳 = config 默认（`config_default_ap50 = search_best_ap50 = 0.8451`），由 `fuse_sources` 独立复算一致。

### 2.2 相对无 Kimi 旧默认的逐图变化

| sample_id | 旧默认 TP/GT（框数） | 新最佳 TP/GT（框数） | ΔTP |
|---|---:|---:|---:|
| commons_092 | 8/15（287） | **11/15（107）** | **+3** |
| extheat_015 | 6/6（82） | 5/6（11） | −1 |
| 其余 13 张 | 合计 47/50 | 合计 47/50 | 0 |
| **合计** | **61/71（904）** | **63/71（252）** | **+2** |

即：新最佳多召回了 `commons_092` 的 3 个密集瓶架容器，代价是 `extheat_015` 少 1 个；总框数从 904 降到 252，AP 从 .7918 升到 .8451。主要提升既来自 Kimi 补回 `commons_092` 的召回，也来自 `owlv2`/`vlm_v3` 与逐源置信门控压掉大量低分 FP 后的排序改善（`fuse_wbf` 的 `max` + `count_norm` 让高一致簇更靠前）。

### 2.3 其他高质量候选（同搜索，按 AP50 排序，取每个源组合的最佳行）

| AP50 | TP | preds | 源组合 | 权重 | conf_thr | iou / ct / CN |
|---:|---:|---:|---|---|---|---|
| **0.8451** | **63** | 252 | **vlm_ens + owlv2 + vlm_v3 + kimi** | 1.5 / 1.0 / 0.6 / 1.0 | owl .18, v3 .45, kimi .45 | .46 / max / T |
| 0.8340 | 62 | 217 | vlm_ens + owlv2 + vlm_v2 + kimi | 1.0 / 0.4 / 0.05 / 1.5 | owl .20, v2 .60, kimi .45 | .55 / max / T |
| 0.8338 | **64** | 299 | owlv2 + vlm_v3 + vlm_v2 + kimi | 0.5 / 1.2 / 0.1 / 1.0 | owl .15, v3 .45, v2 .35, kimi .45 | .44 / mean / T |
| 0.8332 | 62 | 217 | vlm_ens + owlv2 + kimi | 1.0 / 0.4 / 1.5 | owl .20, kimi .45 | .55 / max / T |
| 0.8332 | 62 | 217 | vlm_ens + gdino + owlv2 + kimi | 1.0 / 1.5 / 0.4 / 1.5 | gdino .40, owl .20, kimi .45 | .55 / max / T |
| 0.8325 | 62 | 217 | vlm_ens + owlv2 + yolo_world + kimi | 1.0 / 0.4 / 0.6 / 1.5 | owl .20, yw .60, kimi .45 | .55 / max / T |
| 0.8320 | 62 | 219 | vlm_ens + yolo_ens + owlv2 + kimi | 1.0 / 0.25 / 0.4 / 1.5 | yolo .60, owl .20, kimi .45 | .58 / max / T |
| 0.8211 | 62 | 183 | owlv2 + vlm_v3 + kimi | 1.0 / 0.6 / 1.0 | owl .20, v3 .45, kimi .45 | .46 / max / T |
| 0.8203 | 61 | 116 | vlm_ens + kimi | 1.0 / 1.2 | kimi .45 | .44 / max / T |
| 0.8155 | 61 | 195 | vlm_ens + kimi（历史） | 1.0 / 1.0 | — | .45 / max / T |

- 前 20 个不同组合见 `summary_kimi_r836.json:top_kimi_distinct` / `top_distinct`。
- 值得注意：`owlv2 + vlm_v3 + vlm_v2 + kimi` 达到 **TP 64**（最高召回），但 AP 0.8338 低于第一行——更多 TP 被低分 FP 拖累了 precision envelope；**按 AP50 选型仍是 4 源第一名**。
- 若要求更简单/更稳：3 源 `vlm_ens + owlv2 + kimi` = 0.8332（62/217），2 源 `vlm_ens + kimi` = 0.8203（61/116）。三者都比无 Kimi 旧默认高，也都来自同一次 in-sample 搜索。
- 本轮搜索里“不含 Kimi”的子集最佳只有 0.7727（`vlm_ens+gdino+owlv2`，add3 阶段），**低于** r816 的 .7918/.7951——因为本轮搜索树重点在含 Kimi 的路径，且没有复跑 r816 的 `avg` + 逐源门控配方的完整邻域。**对比无 Kimi 请用 r816 锚点 .7918 / .7951（已复算一致），不要用 .7727。**

---

## 3. LOO（同参数去掉单源；不重新调参）

| 去掉的源 | 剩余 AP50 | ΔAP50（最佳−去掉） | TP（去掉后） | preds（去掉后） | ΔTP |
|---|---:|---:|---:|---:|---:|
| **kimi** | **0.7224** | **−0.1227** | 56 | 229 | −7 |
| vlm_ens | 0.7836 | −0.0615 | 61 | 228 | −2 |
| owlv2 | 0.8103 | −0.0348 | 61 | 118 | −2 |
| vlm_v3 | 0.8339 | −0.0112 | 62 | 251 | −1 |

- **去 Kimi：AP50 .8451 → .7224，掉 12.27pp；TP 63→56（−7），preds 252→229。** Kimi 是四个源里 LOO 贡献最大的（是第二名的两倍）。
- 注意 LOO 是“固定最优配方、只去掉一个源”，不是“无 Kimi 最优”：去掉 Kimi 后 `.7224` 低于 r816 无 Kimi 默认 `.7918`，因为权重/门控/iou 都是为含 Kimi 配方调的（例如 vlm_v3 权重 .6、kimi conf .45 在无 Kimi 时不再最优），**不应把 .7224 当作无 Kimi 可达指标**；无 Kimi 可达指标仍是 .7918 / .7951。
- 原始 LOO：`summary_kimi_r836.json:loo`。

---

## 4. 过拟合与可信度备注（务必随数字一起引用）

1. **in-sample 搜索上界**：`0.8451` 是在 **同一组 15 张图 / 71 个 GT** 上从 74,637 次评测里挑出的最大值；4 个源的权重、3 个逐源 conf_thr、iou、conf_type、count_norm 全部在同一 pilot15 上选。pilot15 只有 15 张，71 个 GT（1 个 GT ≈ 1.4pp recall），这类小样本 best-of-search 天然乐观，**不能当作独立验收、不能对外宣称“达到 84.5%”**。
2. **GT 来源偏差**：pilot15 GT 是**用户确认的 Kimi 预标注框**（非人画；r785/r813 口径）。Kimi 既参与融合又是 GT 来源，Kimi 的贡献可能被高估；56 的 GT 更是 AI 预标注（`merged_boxes_r786`），未经用户确认。
3. **与旧默认的增益含“重新调参”成分**：`.7918` 本身也是 r816 在 pilot15 调出来的旧默认（含逐源门控），`+.0533` 是“新搜索最佳 vs 旧默认”，不是纯净的“单加 Kimi 的边际增益”。纯净的加票 LOO 为 `−0.1227`（固定新配方去 Kimi）。两者不矛盾：一个衡量替换配方，一个衡量单源贡献。
4. **对复杂度与搜索噪声的敏感性**：相对 2 源 `vlm_ens+kimi`（.8203）只高 2.48pp、相对 3 源（.8332）只高 1.19pp；换一个 4 源组合 AP 可掉 1.1–3.8pp。`owlv2`/`vlm_v3` 的 conf_thr 是细粒度扫出来的（.18/.45），换数据后未必稳。建议把 `.8451` 标注为 **exploratory in-sample search best**，在上线/对外前用独立新集（最好盲测）复核；**不要继续在 pilot15 上细调**（与 r813 报告的建议一致）。
5. **顺序敏感性**：`fuse_sources` 按传入 predictions 的键顺序评估（进入 WBF 的平局次序）；config 启用顺序 `[deepseek_vlm, owlv2, vlm_v3, kimi_vlm]` 下为 `.8451`，24 种排列 0.8451–0.8452，可忽略，但复现时请保持 config 顺序。
6. **数字口径**：`precision_at_full = 0.25` 是按全部 252 框算的；AP 由 all-point 插值 envelope 决定，不能用 precision_at_full 代替。`.8451` 与 r816 的 `.7918/.7951` 都是 runtime `compute_ap50` 直接复算，不是抄旧表。

---

## 5. config 变更（`configs/fusion_sources.json`）

变更前快照已留档：`results_kimi_r836/configs_fusion_sources_pre_r836.json`（sha16 `98daf430992b38e0`，旧默认复算 `.7918`）。变更后 `config_check_r836.json:all_ok=true`（sha16 `d2101ef52ca8329f`，写入 `updated_at 2026-12-21T07:56:03+08:00`）。

### 5.1 新增源 `kimi_vlm`

| 字段 | 值 |
|---|---|
| `name` | `kimi_vlm` |
| `family` | `kimi` |
| `kind` | `api`（VLM 缓存预测；本 runtime 不发请求） |
| `tier` | `③` |
| `weight` | **1.0**（按 r836 最佳配方） |
| `enabled` / `excluded` / `tested` | `true` / `false` / `true` |
| `tested_on_pilot15_ap50` | **0.6497**（TP 57/71，164 框） |
| `conf_thr` | **0.45** |
| `iou_thr` | `null`（用全局 .46） |
| `notes` | `Kimi Code; 用户2026-12-21授权纳入融合。…`（保留要求的原句，后附 pilot15 数字/格式转换/56 缺口说明） |
| `weights_paths` | `[]`（无本地权重；靠缓存 preds） |
| `preds_path` | `reports/fusion/resident_optimizer/fusion/results_kimi_r836/kimi_boxes_pilot15_r836.json`（**runtime 规范格式**，见下） |
| `raw_preds_path` | `reports/fusion/resident_optimizer/bbox_detect/kimi_boxes_pilot15_r813.json`（原始 Kimi 输出） |
| `local` / `status` | `false` / `ready` |
| `available_sources()['kimi_vlm']` | `true`（`preds_path` 存在；无 weights 也能用） |

**Kimi 格式转换**：原始 `kimi_boxes_pilot15_r813.json` 的 box 是 `{box_id, label, xyxy, type, desc, confidence}`，与 `vlm_ens` 的 `{label, xyxy, confidence}` 基本同构但键名为 `confidence`；`bbox_fusion._clean_box` 认 `conf/confidence/score`，但 `scripts/fusion_eval_r816.py` 的 loader 只认 `conf`，为统一并防踩坑，r836 生成**规范化的 runtime 格式**：

```json
{"schema":"fusion-source-preds-v1","source":"kimi_vlm","suite":"pilot15",
 "converted_from":"reports/fusion/resident_optimizer/bbox_detect/kimi_boxes_pilot15_r813.json",
 "n_boxes":164,"items":[{"sample_id":"extheat_004","width":1280,"height":1707,
 "boxes":[{"xyxy":[341,193,628,751],"conf":0.98,"label":"container"}]}]}
```
- 164 个 container 框、15 张；`confidence→conf`，`label` 保留 `"container"`，按 conf 降序；丢弃 `box_id/type/desc` 等非 runtime 字段（原始文件不动）。
- 没有把 preds 写进 config（只放路径）；新文件在 `results_kimi_r836/` 下（属 `fusion/` 子目录），已写清路径。
- 已确认 `src/bbox_fusion.load_sources()` 能读出 `kimi_vlm` 归一化条目（`family=kimi, kind=api, weight=1.0, enabled=True, tested_on_pilot15_ap50=0.6497`），`available_sources()` 为 True；`fuse_sources` 用 config 启用源调用复算 `.8451`。

### 5.2 新增源 `vlm_v3`（为复现最佳配方的必要补注册）

- 旧 config 只有 `deepseek_vlm`（=vlm_ens）等 6 个源，**没有** r813 搜索池里的 `vlm_v3`；而 r836 最佳配方使用 `vlm_v3`（权重 0.6、conf_thr .45）。为了 `fuse_sources` 的 config 默认能复现 `.8451`，本轮把 `vlm_v3` 补注册为源并 `enabled=true`：`family=vlm_deepseek, kind=api, weight=0.6, conf_thr=.45, tested_on_pilot15_ap50=0.6480, preds_path=reports/fusion/vlm_bbox_pilot15_r798/boxes_v3_container.json`。
- `vlm_v2` 未进最终配方，**没有**注册进 config（只在搜索池里）；`yolo_ens`→`coco_yolo_ens`、`gdino`→`grounding_dino`、`kimi`→`kimi_vlm` 为已有/新增映射。

### 5.3 默认配置（defaults）与启用源

| 项 | 变更前 | 变更后 |
|---|---|---|
| `defaults.method` | wbf | wbf |
| `defaults.iou_thr` | 0.46 | 0.46 |
| `defaults.conf_type` | avg | **max** |
| `defaults.count_norm` | true | true |
| `defaults.conf_thr` / `max_det` | 0.0 / 300 | 0.0 / 300 |

启用状态与权重（`configs/fusion_sources.json`，按源顺序）：

| 源 | 权重 | conf_thr | enabled | 说明 |
|---|---:|---:|---|---|
| `deepseek_vlm` | **1.5**（原 1.0） | 0.0 | ✅ | 配方主源 |
| `coco_yolo_ens` | 0.4 | 0.0 | ❌（原 true） | 保留权重/preds 供探索；不在 ≤4 源新最佳里 |
| `grounding_dino` | 0.5 | 0.33 | ❌（原 true） | 同上 |
| `owlv2` | **1.0**（原 0.7） | **0.18**（原 0.19） | ✅ | 配方源 |
| `yolo_world` | 0.15 | 0.40 | ❌（原 false） | 不变 |
| `ctg2_yolo11s` | 0.3 | 0.0 | ❌（excluded 原样） | 不变 |
| `vlm_v3` | **0.6** | **0.45** | ✅（新增） | 配方源 |
| `kimi_vlm` | **1.0** | **0.45** | ✅（新增） | 配方源；用户授权纳入 |

> 为了让 `config 默认 == 含 Kimi 最佳`，本轮把不在新最佳配方里的 `coco_yolo_ens`、`grounding_dino` 改成 `enabled=false`（`yolo_world` 本就 false）；它们没有被删除，权重、preds、说明都在，运行时想回到旧/探索配方可改回 `enabled=true`。旧无 Kimi 默认的完整配方/数字保留在 `exploratory_pilot15.no_kimi_anchors`（`config_default_recipe`、`search_best_recipe`、`.7918/.7951`、TP61/preds904）。

### 5.4 `exploratory_pilot15` 更新

- `config_default_ap50`: `0.7918` → **`0.8451`**；`search_best_ap50`: `0.7951` → **`0.8451`**。
- `config_default`: 新配方、weights、conf_thrs、TP63/preds252/FP189/recall .8873、`gain_vs_no_kimi_config_default: 0.0533`。
- `search_best_recipe`: 新配方 + `loo`（4 源）+ `kimi_loo_delta_ap50: 0.1227` + 增益 + `note`（in-sample 搜索上界）；`sources` 用 config 名，`legacy_sources` 保留 r813 名。
- `no_kimi_anchors`: **保留** `.7918`（config 默认）/ `.7951`（搜索上界）及两套无 Kimi 配方、TP/preds、说明。
- `singles`: 保留原 6 项 + `kimi_vlm: 0.6497` + `vlm_v3: 0.648`；另加 `search_pool_singles_r836`（8 源 legacy 名）。
- `r813_anchors` / `base_pair_best`: 原样保留（历史无 Kimi 锚点）。
- `r836_kimi_search`: 脚本/汇总/最佳 preds/配置校验/报告路径、`rows_ranked=69770`、`total_eval_calls=74637`、`counts`、顺序说明。
- `kimi_56_gap`: `status=incomplete`、`can_compute_56_kimi_fusion=false`、`gt_images=56`、`snapshot_at=2026-12-21T07:56:03+08:00`、`covered=51`、`nonempty=41`、`zero_box=10`、`boxes=606`、`missing=[commons_355, risk_111, commons_293, commons_095, epa_big_piney_mercury_spill]`。
- `description` / `updated_at` 同步更新（写明 Kimi 授权、默认配方、禁用源、旧锚点保留、56 未算）。
- 注意：`config_default_ap50` 与 `search_best_ap50` 的值现在相同（本轮最佳即默认）；想看“无 Kimi 默认”请读 `no_kimi_anchors.config_default_ap50`。

### 5.5 复算 / 校验结果（`config_check_r836.json`）

| 检查 | 结果 |
|---|---|
| 旧快照 → `fuse_sources`（无 Kimi 默认） | AP50 0.7918 / TP61 / preds904 ✅（与旧 `config_default_ap50` 一致） |
| 新 config → `load_sources()` | 8 源：`deepseek_vlm, coco_yolo_ens, grounding_dino, owlv2, yolo_world, ctg2_yolo11s, vlm_v3, kimi_vlm` |
| 新 config → `active_sources()` | `[deepseek_vlm, owlv2, vlm_v3, kimi_vlm]` |
| 新 config → `fuse_sources(...)`（按启用源顺序） | **AP50 0.8451 / TP63 / preds252**；期望 0.8451/63/252 → `ap50_tp_preds_ok=true` |
| `kimi_vlm` 字段 | family=kimi、kind=api、weight=1.0、enabled=true、tested_ap50=0.6497、conf_thr .45、preds_path 存在、available=true、notes 含指定原句 → `kimi_fields_ok=true` |
| 启用源集合 | = 配方 4 源 → `active_sources_ok=true` |
| 4 源 24 种顺序扰动 | AP50 0.8451–0.8452 |
| **`all_ok`** | **true** |

复跑命令（PowerShell，仓库根目录）：
```
python reports\fusion\resident_optimizer\fusion\results_kimi_r836\fusion_kimi_search_r836.py   # ~400s，22 进程
python reports\fusion\resident_optimizer\fusion\results_kimi_r836\fusion_kimi_config_r836.py   # 幂等；写 config + config_check
```
搜索脚本固定随机性（无随机）；坐标上升确定性；两次运行应得同一 `.8451`。`fusion_kimi_config_r836.py` 可重复运行（幂等，pre 快照只在首次生成）。

---

## 6. 56 张：Kimi 票缺口与补票计划

### 6.1 当前缺口（快照 `2026-12-21T07:56:03+08:00`，来自 config `kimi_56_gap` 与 `kimi56_rest_r827.json`）

- **56 GT**：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 张 / 439 container + 4 heat；**AI 预标注，非用户确认，非金标**）。注意：56 张此前已被多轮融合调参使用，**不是盲集**；`kimi56_eval_r827.py` 自己也标 `warning: diagnostic, NOT blind, NOT acceptance`。
- **Kimi 56 票文件**：`reports/fusion/resident_optimizer/bbox_detect/kimi56_part1.json`、`kimi56_part2.json`、`kimi56_part4.json`（早期 12 张）＋ `kimi56_rest_r827.json`（r827 续跑/重试，原子增量写；截至快照 51 张，含早先 12 张）。合并快照 `kimi56_all_r827.json` 是 07:49:50 的 **50/56** 版本，**落后于**当前 rest（51/56），补完需重生成。
- **快照进度**：
  - 任务下发时（约 07:38）：~27/56（`kimi56_finish_r827.log`：`done_pre 13 todo 43` 在 12 + ~15 张时）；
  - 07:41: 37/56（rest 37）；
  - 07:49:43 首轮 r827 结束：**50/56**（`DONE ok 37 of 43 total items 50`；2 张 HTTP504：`commons_355`、`epa_big_piney_mercury_spill`）；
  - 07:53:42 重试补上 `commons_177`（17 框）→ **51/56**（`kimi56_finish_r827_retry.log`）；随后重试的 `commons_355`、`risk_111` 又各 HTTP504（07:55 log），重试仍在跑其余 3 张；
  - 注：`kimi56_finish_r827_retry.log` 文件名带 retry，但它的 `done_pre 50` 是**重试开始前**的覆盖数（50），重试后以 `kimi56_rest_r827.json` 的 51 为准；`kimi56_all_r827.json`/`kimi56_eval_r827.json` 尚未按 51 重新生成。
- **截至 07:56:03：covered 51/56，nonempty 41，zero-box 10，总 606 框；missing 5 张**。
- **还缺的 sample（5 张）**：
  1. `commons_355`（首轮 HTTP504 超时）
  2. `epa_big_piney_mercury_spill`（首轮 HTTP504 超时）
  3. `risk_111`
  4. `commons_293`
  5. `commons_095`
- **0 框票（10 张，已覆盖但 boxes=[]；不是缺票，但需抽检）**：`commons_093`、`risk_124`、`risk_163`、`extkimi_001`、`extkimi_003`、`extkimi_005`、`extkimi_009`、`extkimi_010`、`epaextra_007`、`epaextra_011`。
- 另有 `reports/fusion/fresh60_r835/kimi_bbox_part1/2.json`（fresh60 的 Kimi 票，截至 ~07:44 仅 ~11/60，仍在补）——那是**另一个 fresh60 集合**，不能当 56 票；当前也不能用。

### 6.2 为什么现在不能算「56 含 Kimi 融合」

1. **覆盖不全**：51/56（缺 5 张）。若只对已有 51 张算，GT 分母会变成 300（而不是 56 全量 439），AP 与任何 56 全量数字（如无 Kimi 的 r817 `.4169`、r826 `.4205`）**不可比**；缺的 5 张里还有 `commons_293`（r826 标为 MAJOR4 之一）这类大样本，偏差不会小。
2. **GT 性质不同**：56 GT 是 AI 预标注（非用户确认），且 56 已被多轮调参，结果只能作诊断；不能用它声称验收或“超过 80%”。
3. **口径不同**：pilot15（71 GT、用户确认）与 56（439 GT、AI 预标）不能混比；r836 的所有 `.8451` 数字都只属于 pilot15。
4. **仅 50/56 子集诊断（非 56 结果，勿引用为 56 AP）**：`kimi56_eval_r827.json`（07:49:50，n_available=50，GT=300）给的是 Kimi-only AP50 **0.4480**（TP184，preds589，recall .6133）、同 50 张 v3-only **0.4301**、v3+kimi w=.5 **0.4721**（TP181，preds728，recall .6033）。这些只是**不完整子集**的诊断信号，**不是** 56 含 Kimi 融合数；且该 eval 还基于旧 50 张快照，需要补完重跑。

### 6.3 补票计划（给 lead / 下一班，按优先级）

1. **补完 5 张**（先 `commons_355`、`epa_big_piney_mercury_spill` 这两张 HTTP504；再 `risk_111`、`commons_293`、`commons_095`）：沿用 `kimi56_finish_r827.py`（r827 的续跑/重试逻辑，原子写入 `kimi56_rest_r827.json`）；重试日志 `kimi56_finish_r827_retry.log` 在跑，等它结束或手动补。额度/时限：Kimi Code 走额度，注意 429/5h 与 504，分批 + 退避；本机 off-peak 时段更稳。
2. **抽检 10 张 0 框票**：确认 `commons_093`、`risk_124`、`risk_163`、`extkimi_001/003/005/009/010`、`epaextra_007/011` 确实没有 container（避免把“模型超时/解析失败/漏看”当 0 框票）。若有漏，补二轮或标 uncertain；`kimi56_all_r827.json` 的 0 框样本可与首轮日志对照（如 `commons_093` 日志 OK boxes 0）。
3. **56/56 齐后重生成**：重跑 `eval_kimi56_r827.py`（或等价的 r836 版），合并 `kimi56_all_r827.json`（56 items）→ 转 runtime 规范格式（同 `kimi_boxes_pilot15_r836.json`：`confidence→conf`、`label=container`、按 conf 降序；建议放 `results_kimi_r836/kimi56_boxes_r836.json`）；先算 **Kimi-only 56 AP50**，再把它加入 56 融合。
4. **56 含 Kimi 融合的正确做法**：56 的无 Kimi 现有锚点：r817 4 源 `.4169`（TP262，preds3531）、r826 重排 `.4205`（TP262）；把 Kimi 作为第 5 源加入会超 ≤4 源约束，需重新做 ≤4 源搜索（例如在 `vlm_v3 + yolo_union5 + gdino(filtered) + yoloWBF_top5` 里替入 Kimi，或允许 Kimi 替代 GDINO/YW 的某一源），**不要直接把 pilot15 的 `.8451` 配方照搬到 56**（56 的源/yolo 口径不同，且 pilot15 配方在 56 上从未验证；r816 曾记录 pilot15 默认照搬到 56 只有 .3906）。
5. **报告与边界**：无论 56 结果如何，都标注 `exploratory / AI prelabel GT / 非盲 / 非验收`；不可与 pilot15 直接比，也不要对外称“56 含 Kimi 提升 X”。要验收需要独立新集（用户确认 GT）或盲测；56 即使补齐，也只解决了“数据完整”，解决不了“非盲”。
6. **Kimi 56 的成本/风险**：本轮的 `kimi56_finish_r827` 已出现 2 个 HTTP504、约 1.5–20 分钟/张的长尾；补票优先用已成功模板的续跑逻辑，不要重复全量；不要打印/写 Key。

---

## 7. 产物与复现

全部新文件（均在 `reports/fusion/resident_optimizer/fusion/` 下；未 commit）：

| 路径 | 说明 |
|---|---|
| `fusion_kimi_r836.md` | 本报告 |
| `results_kimi_r836/fusion_kimi_search_r836.py` | pilot15 含 Kimi 重搜脚本（8 源 / ≤4 源 / WBF 全参数；结果可复现） |
| `results_kimi_r836/fusion_kimi_config_r836.py` | config 更新 + runtime 校验脚本（幂等） |
| `results_kimi_r836/summary_kimi_r836.json` | 搜索汇总：singles、anchors、search_space、counts、best、LOO、top_distinct、no-Kimi 子集最佳 |
| `results_kimi_r836/rows_top5000_kimi_r836.json` | 69,770 行按 AP50 降序的前 5000 行（含每行 sources/weights/conf_thrs/iou/ct/cn/TP/preds） |
| `results_kimi_r836/best_preds_pilot15_kimi_r836.json` | 新最佳 15 张 / 252 框的融合预测（含 sources/conf 归因） |
| `results_kimi_r836/kimi_boxes_pilot15_r836.json` | Kimi pilot15 预测的 runtime 规范格式（164 框，`confidence→conf`） |
| `results_kimi_r836/configs_fusion_sources_pre_r836.json` | 变更前 config 快照（旧默认，sha16 `98daf430992b38e0`） |
| `results_kimi_r836/config_check_r836.json` | config 复算校验（pre .7918 → post .8451，`all_ok=true`，24 顺序扰动） |
| `results_kimi_r836/search_r836.log` | 搜索运行日志（含各阶段耗时、best、LOO） |
| `configs/fusion_sources.json` | **唯一改动的仓库文件**：新增 `kimi_vlm` + `vlm_v3`、默认配比、`exploratory_pilot15` 更新、无 Kimi 锚点保留 |

未改动：`ui/index.html`、`app/server.py`、`src/bbox_fusion.py`、GT、既有 preds、旧结果目录。未 commit。

---

## 8. 给 lead 的 8 行以内摘要

- 含 Kimi 新最佳 pilot15：**AP50 0.8451，TP 63/71，preds 252**（无 Kimi 旧默认 .7918/61/904 → **+5.33pp、+2 TP、−652 preds**；vs 无 Kimi 搜索上界 .7951 +5.00pp）。
- 配方：`deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0`，conf_thr owlv2 .18 / vlm_v3 .45 / kimi_vlm .45，WBF `max` + `count_norm=true` + `iou_thr=.46`。
- LOO 去 Kimi：AP50 .7224（**−0.1227**，TP 56/71，preds 229）；去 vlm_ens −.0615、去 owlv2 −.0348、去 vlm_v3 −.0112。
- 其余候选：2 源 best .8203、3 源 best .8332、4 源最高 TP=.8338（TP64）；`.8451` 为同 pilot15 in-sample 搜索上界，非独立验收（GT 为 Kimi 预标注/用户确认）。
- config 已更新并复算：`kimi_vlm`（family kimi、kind api、weight 1.0、enabled、tested .6497、notes 指定句）+ 补注册 `vlm_v3`；默认 conf_type→max；`coco_yolo_ens`/`grounding_dino` 暂 enabled=false；旧无 Kimi 锚点 .7918/.7951 保留在 `no_kimi_anchors`；`fuse_sources` 复算 .8451，`all_ok=true`。
- Kimi preds 规范格式：`results_kimi_r836/kimi_boxes_pilot15_r836.json`（confidence→conf，164 框）；原文件不动。
- **56 缺口（快照 07:56:03）**：Kimi 票 **51/56**（41 非空、10 张 0 框、606 框）；缺 `commons_355, risk_111, commons_293, commons_095, epa_big_piney_mercury_spill`；r827 重试仍在跑 → **不能算 56 含 Kimi 融合**；补票计划见报告 §6.3。
- 产物：`reports/fusion/resident_optimizer/fusion/fusion_kimi_r836.md` + `results_kimi_r836/`；未改 ui/server/bbox_fusion，未 commit。

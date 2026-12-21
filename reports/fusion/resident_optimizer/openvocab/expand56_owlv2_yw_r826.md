# 56 张补 OWLv2-base / YOLO-World-large 预测与重融合（r826）

> 作者：`expand56-owlv2-yw-r826`｜时间：2026-12-21 03:50（Asia/Shanghai）
> 作用域：`reports/fusion/resident_optimizer/openvocab/`（新预测/脚本/本报告）与 `fusion/`（重融合脚本与 `results_r826/`）。
> **性质：诊断 / 探索，不是验收。** GT = `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 图、439 个 `container`，AI 预标、**未用户确认、非人画、非 gold**）；所有阈值/权重都是在这 56 张上选的 → 数字偏乐观，不能当 holdout 成绩。

## 0. 一句话结论（TL;DR）

- **OWLv2-base（default prompts，960）on 56：AP50 .2658，TP 255/439，preds 13647**；pilot15 的 .4761 在 56 上没有迁移（−21.0pt）。
- **YOLO-World large（P_coco，640）on 56：AP50 .2969，TP 234/439，preds 3551**；pilot15 的 .534 同样没有迁移（−23.7pt）。变体 P_bottle .3232、P_wide .2816；OWLv2-short .2687。
- **Oracle 覆盖**：基线 v3∪yolo∪GDINO = **297/439 = 67.65%**；+OWLv2 = 307（69.93%）；+YW = 302（68.79%）；**全 5 源 = 309/439 = 70.39%（+12 GT）**；含所有变体 313（71.30%）。
- **把 OWLv2/YW 当 WBF voter 全部掉点**：4 源换入 .3956/.4109；5 源 .3913/.4056；6 源 .3883；都不如 r817 的 **.4169**。
- **新融合 best 只靠 rerank**：保留 r817 4 源 WBF 的框与分数，再用 OWLv2/YW 的 IoU≥.5 支持度给簇分数乘 `1 + 0.3·owl_support + 0.05·yw_support`（门槛 .15/.10）→ **.4205，TP 262，preds 3531**，比 .4169 **+0.36pt**（TP/框数不变，纯排序）。OWLv2 单源 rerank .4202；YW 单源 .4175；二元 OWL rerank .4201。
- **统计上站不住**：按图 bootstrap B=300，diff 均值 +0.49pt，95% CI **−0.04 ~ +1.22pt**，P(diff>0)=.963 → 不显著，且是 ~700 组搜索里的最大值。
- **建议**：**不纳入默认多源 WBF**（当 voter 稳定掉点；当 rerank 只是 +0.36pt 的噪声级、TP 零新增，且 prompt 排名跨集反转：56 上 P_bottle > P_coco）；预测留在 `preds56/` 供诊断/后续 holdout 验证。**只在密集、低召回图上有 oracle 增量**（commons_293 / commons_245 / commons_095 / risk_164 等 9 张图，47/56 无新 GT）。

## 1. 数据、口径与新预测

- GT：`merged_boxes_r786`，56 图 439 container（AI 预标；14 张图 0 GT，42 张有 GT）。
- 口径与 r817/r808 完全相同：所有 prompt/类别映射为单类 `container`；conf≥0.001；类无关 NMS IoU 0.7、max_det 300；按 conf 降序贪心 IoU≥0.5 匹配；全点插值 AP50（非 101 点）。
- 新跑（`openvocab/run_owl_yw56_r826.py`，`D:\XHHinfo\venvs\lab-yolo`，RTX 5070 Laptop 8GB，HF 离线权重，未调 API）：

| run_id | 模型 / 配置 | 推理耗时(56图) | 结果文件 |
|---|---|---|---|
| `owlv2_base_default` | `google/owlv2-base-patch16-ensemble`，`common.PROMPTS` 8 词，fp32，processor 默认 960×960 | 15.1s | `preds56/owlv2_base_default.json` |
| `owlv2_base_short` | 同上，short 8 词 | 15.1s | `preds56/owlv2_base_short.json` |
| `yw_l_pcoco_640` | `yolov8l-worldv2.pt`，`P_coco = [bottle, wine glass, cup, vase, bowl]`，imgsz 640，agnostic NMS | 3.8s | `preds56/yw_l_pcoco_640.json` |
| `yw_l_pbottle_640` | 同上，`P_bottle = [bottle]` | 3.4s | `preds56/yw_l_pbottle_640.json` |
| `yw_l_pwide_640` | 同上，`P_wide` 11 词 | 2.9s | `preds56/yw_l_pwide_640.json` |

- 主报配置按任务要求：**OWLv2-base = pilot15 最佳 `default` prompt**；**YOLO-World large = pilot15 最佳 `P_coco` prompt @640**。其余 3 个为廉价变体（56 上 OWL 15s / YW 4s，顺手跑），仅作对照。
- 原始（NMS 前）框在 `infer_raw56/`，单源指标 upsert 进 `results56/rows56.json`。

## 2. 单源 AP50（56 张，439 GT）

| 源 | 配置 | AP50 | TP/439 | preds | precision@full |
|---|---|---:|---:|---:|---:|
| v3（VLM） | r800 容器专项（既有） | .3366 | 180 | 567 | 31.7% |
| yolo_union5 | r808 口径 union NMS .5（既有） | .2802 | 241 | 3457 | 7.0% |
| yoloWBF_top5 | 5 个 YOLO WBF（既有） | .2877 | 241 | 3411 | 7.1% |
| GDINO-tiny-short | 既有 raw | .2254 | 257 | 16741 | 1.5% |
| GDINO 过滤 | conf≥.1 & 面积≥.15% | .2254 | 210 | 1584 | 13.3% |
| **OWLv2-base default** | 本报告主配置 | **.2658** | **255** | **13647** | 1.9% |
| OWLv2-base short | 变体 | .2687 | 254 | 13827 | 1.8% |
| **YOLO-World-l P_coco** | 本报告主配置 | **.2969** | **234** | **3551** | 6.6% |
| YOLO-World-l P_bottle | 变体 | .3232 | 238 | 2905 | 8.2% |
| YOLO-World-l P_wide | 变体 | .2816 | 207 | 1345 | 15.4% |

- 两者都是「高召回、低精度」：OWLv2 TP 255 与 GDINO raw 257 相当但框数更少（13.6k vs 16.7k）；YW P_coco TP 234、仅 3.5k 框，但 precision 仍只有 6.6%。
- 与 pilot15 对比：OWLv2 .4761→.2658，YW-l P_coco .534→.2969（GDINO .5334→.2254 也一样掉）。**56 明显更难，pilot15 上的 prompt 排序不迁移**：56 上 YW 的 P_bottle(.3232) > P_coco(.2969)，而 pilot15 相反。

**Conf 阈值扫描（无面积过滤）**

| conf≥ | OWLv2 AP50 / TP / preds | YW-l P_coco AP50 / TP / preds |
|---:|---|---|
| .001 | .2658 / 255 / 13647 | .2969 / 234 / 3551 |
| .01 | .2655 / 250 / 8204 | .2890 / 202 / 1288 |
| .02 | .2655 / 250 / 5536 | .2855 / 194 / 900 |
| .05 | .2644 / 242 / 3236 | .2718 / 172 / 499 |
| .1 | .2603 / 223 / 1994 | .2550 / 155 / 301 |
| .2 | .2486 / 189 / 905 | .2118 / 122 / 186 |
| .3 | .2271 / 156 / 424 | .1673 / 93 / 134 |
| .4 | .1663 / 98 / 169 | .1102 / 58 / 84 |
| .5 | .0808 / 45 / 60 | .0964 / 50 / 65 |

面积预过滤（相对图面积）：OWL conf≥.05&area≥.10% → .2720（241/2676）；conf≥.10&area≥.12% → .2645（218/1528）；YW conf≥.02&area≥.10% → .2887（194/801）；conf≥.05&area≥.10% → .2738（172/468）。除 OWL 的 `.2720` 比 raw `.2658` 高 +0.62pt（但 TP 少 14 个、只是 241 TP 的重排，量级仍是噪声）外，其余都低于各自 raw AP。

## 3. Oracle 覆盖（有多少 GT 被至少一个源 IoU≥.5 覆盖）

按「每源贪心匹配到的 GT 集合取并集」（与 r817 的 297/439=67.65% 同口径）：

| 源集合 | 覆盖 GT | 覆盖率 | vs 基线 |
|---|---:|---:|---:|
| v3 | 180 | 41.00% | — |
| yolo_union5 | 241 | 54.90% | — |
| GDINO raw | 257 | 58.54% | — |
| OWLv2-base default | 255（any-box 256） | 58.09% | — |
| YW-l P_coco | 234 | 53.30% | — |
| v3 ∪ yolo | 267 | 60.82% | — |
| **v3 ∪ yolo ∪ GDINO（r817 基线）** | **297** | **67.65%** | — |
| v3 ∪ yolo ∪ GDINO ∪ OWLv2 | 307 | 69.93% | +10 |
| v3 ∪ yolo ∪ GDINO ∪ YW | 302 | 68.79% | +5 |
| **全 5 源（+OWLv2 +YW）** | **309** | **70.39%** | **+12** |
| 全 5 源 + 3 个变体（owl-short / yw-bottle / yw-wide） | 313 | 71.30% | +16 |

- OWLv2 独有命中 **10 个 GT**，YW 独有 **5 个**，两者独有集合重叠 3 个 → 合计 **+12 个**新 GT。
- 独有 GT 的置信度（取命中框 conf）：
  - OWLv2：`.2502, .2397, .2190, .1960, .1826, .1327, .1276, .0521, .0398, .0233`（7/10 ≥ .12，5/10 ≥ .18）；
  - YW：`.0124, .0049, .0043, .0018, .0013`（**全部 ≤.0124**，在排序里基本不可用）。
- OWLv2 独有命中集中在：`risk_164`(×2)、`commons_293`(×2)、`commons_245`、`commons_095`、`risk_057`、`commons_108`、`commons_345`、`commons_141`；YW 独有：`commons_095`(×2)、`commons_245`、`commons_293`、`commons_321`。
- 这 9 张图正好是基线低召回/高密度图：commons_293（81 GT，base3 21→23）、commons_245（39 GT，5→6）、commons_095（24 GT，14→16）、risk_164（11 GT，4→6）、risk_057（40 GT，38→39）等；**47/56 图无新增覆盖**。
- 注：oracle 是「每源贪心匹配取并」的上界，不是任何融合能达到的值；r817 的 .4169 实际只匹配 262/439。

## 4. 融合：把 OWLv2 / YW 当 WBF voter → 全面掉点

先精确复现 r817（同脚本同权重）：pair wy1.4 **.4057/261/3611**；3src clean **.4142/257/3563**；3src refined **.4161/260/3535**；4src **.4169/262/3531**（逐位一致）。

在 r817 同一 WBF（iou=.5、conf_type=max、count_norm=True、drop 无锚簇）下加新源，**全局统一参数、无逐图规则**，网格搜索取最优：

| 尝试 | 配置（best） | AP50 | TP | preds | vs .4169 |
|---|---|---:|---:|---:|---:|
| 4 源换入 OWL | v3+yolo+gdino+owl，wy1.4/wg.5/wa.5 | .3956 | 257 | 3156 | −2.13pt |
| 4 源换入 YW | v3+yolo+gdino+yw，wy1.6/wg1.0/wj.1 | .4109 | 257 | 3461 | −0.60pt |
| 3 源 v3+yolo+OWL | wy1.4/wa.1 | .3868 | 254 | 3217 | −3.01pt |
| 3 源 v3+yolo+YW | wy1.3/wj.5 | .4021 | 259 | 3485 | −1.48pt |
| 5 源 base4+OWL（K=5） | wa.5 | .3913 | 257 | 3207 | −2.56pt |
| 5 源 base4+YW（K=5） | wj.05 | .4056 | 259 | 3505 | −1.13pt |
| 6 源 base4+OWL+YW（K=6） | wa.5/wj.5 | .3883 | 260 | 3203 | −2.86pt |
| 6 源 + 固定 count K=4 | wa.5/wj.5 | .3895 | 260 | 3202 | −2.74pt |
| 6 源 + count_norm=False | wa.5/wj.5 | .3875 | 260 | 3180 | −2.94pt |
| base4 单独 count_norm=False | — | .3855 | 262 | 3531 | −3.14pt |

（另有 probe 网格：5 源固定 K=4 → .3890/.3891；5 源 count_norm=False → .3869/.3862；无 GDINO + OWL → .3839。完整网格在 `fusion/results_r826/probe*_*.json`。）

**为什么加源反而掉点**：r817 的 WBF 是 `conf_type=max` + `count_norm=min(n,K)/K` 的投票计分。新源 raw precision 仅 1.9%（OWL）/6.6%（YW），它们的低分框会并入大量 FP 簇、给 FP 涨票；同时源数 K 从 4 变成 5/6 后分母变化，原来的 TP 共识簇（v3+yolo+gdino+yoloWBF 4/4）相对降权。固定 K=4 / 关 count_norm 都救不回来（见上表）。**结论：OWLv2/YW 不能作为独立 WBF 源，也替代不了 yoloWBF 或 GDINO 的票。**

## 5. 唯一的小增益：OWLv2/YW 支持度 rerank（.4169 → .4205）

**做法（不改框、不加框、不加源）**：取 r817 4 源 best 的 3531 个簇，对每个簇计算
`owl_support = max{conf | OWLv2 box IoU≥.5}`、`yw_support = max{conf | YW box IoU≥.5}`，然后
`conf' = conf × (1 + 0.3·owl_support [若≥.15] + 0.05·yw_support [若≥.10])`，再按 conf' 重排（仍取前 300/图）。

| 配置 | AP50 | TP | preds |
|---|---:|---:|---:|
| r817 4src best（基线） | .4169 | 262 | 3531 |
| + 连续 OWL rerank（th .15, β .3） | .4202 | 262 | 3531 |
| + 连续 YW rerank（th .10, β .10） | .4175 | 262 | 3531 |
| **+ 连续 OWL+YW rerank（th .15/.10, β .30/.05）** | **.4205** | **262** | **3531** |
| 保守组合（β .20/.05） | .4204 | 262 | 3531 |
| 二元 OWL rerank（support≥.22 则 ×1.2） | .4201 | 262 | 3531 |
| （对照）3src refined + OWL rerank | .4188 | 260 | 3535 |
| （对照）两源 pair + OWL rerank | .4071 | 261 | 3611 |

- **+0.36pt / TP 262 不变 / 框数 3531 不变**：没有把任何新 GT 变成 TP，AP 提升**完全来自排序**（把有 OWL/YW 支持的簇在名次上进位）。
- **Bootstrap（按图有放回重采样 B=300，精确重算）**：base4 均值 .4316（95% CI .2576–.6377），best 均值 .4365（.2601–.6426）；差值均值 **+0.49pt，95% CI −0.04 ~ +1.22pt，P(diff>0)=.963** → 95% 水平不显著。
- 逐图 delta：42 张有 GT 的图里 16 张 AP 变化（10 升 6 降），26 张不变（另 14 张 0 GT 不参与）。升：commons_167 .667→.917（+0.25）、commons_335 .079→.212、risk_057 .531→.583、commons_353 .280→.322、risk_111 .226→.262、commons_115 .766→.797；降：risk_104 .477→.446、commons_109 .170→.156、labshield_055_head .950→.947 等。TP 总数不变。
- 搜索规模：rerank 网格（二元/连续/support 门槛 × β、OWL/YW/组合、base4/3src/pair）约 300 组；加源 WBF 网格约 380 组；**都在同一 56 张上选** → .4205 是「搜到的最大值」，选择偏差大，只能当上界参考。

## 6. 哪些图有用？（不是全图均匀有用）

- **覆盖增量只在 9/56 张图**（47 张无新增 GT），集中在密集/低召回图：commons_293（81 GT）、commons_245（39 GT）、commons_095（24 GT）、risk_164（11 GT）、risk_057（40 GT）、commons_108、commons_141、commons_345、commons_321。
- 原因：这些图 base3 覆盖率低（commons_293 21/81、commons_245 5/39、commons_095 14/24、risk_164 4/11），OWLv2 的独有命中 conf 又有 7/10 ≥.12；但**这些图上单源 AP 仍很低**（commons_293 OWL .008 / YW .005；commons_245 .004/.010）——新源只是「多捞几个 GT」，远没到能独立出框。
- 单图 AP50（42 张有 GT 图，逐图算）：OWLv2 在 26/42 图 AP≥.5（pilot15 同类的简单图多），YW 21/42；但在 13 张 gt≥10 的密集图均值：OWL .429、YW .417、yolo .428、v3 .388、base4 .475、best .483 → OWLv2 在密集图上并不比 YOLO 差，但也**没有单独超过 base4**。
- 易图/小图（1–2 个 GT）OWLv2/YW 单图 AP 可以拿 1.0（risk_044/052/068 等），但它们的总 TP 已在 v3/yolo/GDINO 的盘子里，对融合没有增量。
- 其余 5 个变体里：YW P_bottle 独有 8 个 GT（conf 最高 .0755，其余 ≤.0105；与 P_coco 独有集合重叠 4），OWL-short 独有集合与 default 完全相同（10/10 重合），YW P_wide 无独有 GT（覆盖最低 207）。

## 7. 结论与建议

1. **单源**：OWLv2-base .2658、YW-l P_coco .2969，都低于 v3 .3366；只能当高召回候选/投票信号，不能当主检测器。
2. **融合**：把两者当 WBF voter 会**稳定掉点**（最好也只有 .4109，仍 < .4169）；用它们对 r817 4 源 best 做支持度 rerank 可到 **.4205（+0.36pt，TP 不变）**，但 bootstrap CI 跨 0、纯排序、参数在 56 上搜出 → **不构成纳入默认多源的理由**。
3. **默认多源建议：不纳入**。保留 r817 的 v3 + yolo_union5 + GDINO + yoloWBF 4 源 WBF（.4169）作为 56 诊断口径即可；OWLv2/YW 预测留在 `preds56/` 作诊断/后续 holdout 用。若要再试，应该：①在用户确认的 gold/holdout 上先验；②试更合理的用法（按 OWLv2 的 .12+ 高分段只做 rerank/确认，而不是当 WBF 票）；③不要在同一 56 上再调参。
4. **它只对少数密集图有点用**：oracle +12 GT（297→309），集中在 commons_293 / commons_245 / commons_095 / risk_164 等 9 张图；但 YW 的独有命中全在 conf≤.012，实际排序里用不上，OWLv2 的 10 个独有命中里 7 个 conf≥.12 更值得关注。

## 8. 复现与文件

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\resident_optimizer\openvocab
$py='D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe'
$env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'
& $py -X utf8 run_owl_yw56_r826.py --kind owl   --run-id owlv2_base_default --prompts default
& $py -X utf8 run_owl_yw56_r826.py --kind owl   --run-id owlv2_base_short   --prompts short
& $py -X utf8 run_owl_yw56_r826.py --kind world --run-id yw_l_pcoco_640    --prompts P_coco   --imgsz 640
& $py -X utf8 run_owl_yw56_r826.py --kind world --run-id yw_l_pbottle_640  --prompts P_bottle --imgsz 640
& $py -X utf8 run_owl_yw56_r826.py --kind world --run-id yw_l_pwide_640    --prompts P_wide   --imgsz 640

cd ..\fusion
& $py -X utf8 expand56_refusion_r826.py     # ~26s；输出 results_r826/
```

| 文件 | 说明 |
|---|---|
| `openvocab/run_owl_yw56_r826.py` | 56 张 OWLv2/YW-l 推理脚本（OWLv2 走 transformers，YW 走 ultralytics；离线权重在 `openvocab/weights/`） |
| `openvocab/preds56/owlv2_base_default.json` 等 5 份 | 56 张 post-NMS 预测（items 含 xyxy+conf+"container"） |
| `openvocab/infer_raw56/…` / `results56/rows56.json` | NMS 前原始框 / 单源指标（upsert，含 conf sweep） |
| `fusion/expand56_refusion_r826.py` | 复现 r817、单源/覆盖/oracle、加源 WBF 网格、rerank、bootstrap、逐图 AP；输出 `results_r826/` |
| `fusion/results_r826/summary_r826.json` | 全量结果（standalone / coverage / wbf_extensions / rerank / best / per_image_ap / bootstrap） |
| `fusion/results_r826/best_preds_r826.json` | best（.4205）逐图框（xyxy/conf/src），可复核 |
| `fusion/results_r826/rows_r826.json`、`probe*_*.json` | 摘要行 / 探索网格（probe1–5） |
| `fusion/run_r826_refusion.log`、`_probe*_r826.log` | 运行日志 |

**复算记录**：r817 named 配置逐位复现（.4057/.4142/.4161/.4169）；OWLv2 default 255 TP、YW P_coco 234 TP 与 `rows56.json` 一致；best .4205 由 `expand56_refusion_r826.py` 重算。

## 9. 局限

- GT 是 AI 预标（merged_boxes_r786），非用户确认；所有数字只是 56 张诊断。
- 所有阈值/权重在同一 56 张上选（~700 组），且是搜索最大值 → 只能当上界参考；.4205 的 bootstrap CI 跨 0。
- 只跑了 1 个主 prompt 配置（按任务要求）＋少量变体；未做 pilot15 交叉验证、未跑其他分辨率/tile（pilot15 的 tile 更差，未在 56 复验）。
- bootstrap 是按图重采样，样本仅 56 图；CI 很宽。
- 未加载 Kimi 框；未改任何 src / 配置 / 默认融合逻辑；未 commit。

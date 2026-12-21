# 大开源检测源补漏验证：GDINO-base / Florence-2-base / OWLv2-ensemble on 56（r853）

> 作者：`openvocab-big-r853`｜时间：2026-12-21 11:40（Asia/Shanghai）
> 作用域：只写 `reports/fusion/resident_optimizer/openvocab/`（脚本 / preds56 / infer_raw56 / results56 / results_r853 / 本报告）；未 commit。
> **性质：in-sample 诊断 / 探索，不是验收。** GT = `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 图、439 个 `container`，AI 预标、**未用户确认、非 gold**）。所有阈值/权重都在同一 56 张上选 → 乐观偏差，不能当 holdout 成绩。

## 0. 一句话结论（TL;DR）

- **GDINO-base（short prompt，800/1333）on 56：AP50 = .2773，TP 253/439，preds 16761**（load 2.0s + infer 43.5s，本地 GPU，0 API）。对比 **GDINO-tiny .2254（TP 257）→ +5.19pp**，TP −4；52 clean 子集 .4713 vs tiny .3401（+13.1pp）。**单源确实更强，但 TP 没变多**（union tiny∪base=273，base 独有 16 / tiny 独有 20）。
- **OWLv2-ensemble**：就是 r826 已跑过的 `google__owlv2-base-patch16-ensemble`（`owlv2_base_default` 56 = **.2658**，short .2687；pilot15 .4761）→ 已覆盖，无新数字。
- **Florence-2-base-ft on 56：不可行。** 逗号列表会被它当成一个短语、只回 1 个框；必须逐类单独 query + 合并（8 次/图）。跑完 3 个配置：short **.0005（TP 6/439，289 框）**、default **.0005（6/314）**、bottle-only **.0008（6/177）**；GT best-IoU 中位数仅 .004 → 框本身就不对（不是置信度排序问题）。**不建议继续投入**。环境上需把 transformers 4.46.3 装到 `openvocab/.tf446`（全局 5.27 的原生 Florence2 与 checkpoint 不匹配，会随机初始化新参数）。
- **oracle 覆盖**：题述 74.3% 对应「核心 8 源并集」= **326/439 = 74.26%**（v3 + 5 YOLO + GDINO-tiny + OWLv2-default + YW-coco + Kimi）。**+GDINO-base → 327（74.49%，+1）**；含已有 3 个变体（owl-short / yw-bottle / yw-wide）为 327 → **+GDINO-base 328（74.72%，+1）**；**再加 Florence → 330（75.17%，+3，但只是巧合框，无实用价值）**。
- **v3+Kimi 漏掉的 188 个 GT**：旧核心并集已覆盖 75/188（含变体 76）；**GDINO-base 独立覆盖 44/188**，但其中 43 个旧源已覆盖 → **净新增仅 1 个**（`commons_293` gi14，conf .27）；GDINO-base 命中 44 的 conf 中位 .095（≥.1 21 / ≥.2 12 / ≥.3 1）。
- **融合（对 r837 含 Kimi best .4674/255/1424）**：
  - 把 GDINO-base 当 **第 5 个 WBF voter**：360 组网格 best **.4657**（TP 255，1448 框）→ **掉点**。
  - 用 GDINO-base 支持度 **rerank** .4674 best：192 组 best **.4675**（TP 255 不变）→ 噪声级，无意义。
  - 用 GDINO-base **替换 top 配方里的 GDINO-tiny**：12 个含 gdino 的 top 配方里 **11 个变差**（如 .4583→.4547、.4530→.4435、TP 280→279；唯一例外 yolo+gdino+yw+kimi .4222→.4272，仍远低）；精修最好 .4589（vs tiny .4583）→ **不能替代 tiny**。
  - **唯一涨点：anchor-union 低权重补框** —— 保留 .4674 best 全部 1424 框，把 GDINO-base(raw) 中 conf≥.05 且与现有框 IoU<.5 的框按 `conf×0.3` 追加（预 cap 1586 个；per-image max_det 300 后 1370 个）→ **AP .4700，TP 265（+10），preds 2794（+1370）**，recall .6036，precision@full .1791→.0948；**无丢 TP，10 个新 TP 中 9 个在 v3+Kimi 的 188 漏检里**。按图 paired bootstrap B=1000：**+0.25pp，95% CI [+0.06,+0.48]pp，P(>0)=.993**；52 clean .6954→.6982（TP 225→233）。**但这是 56 组网格里选出的最大值 + 同 56 多轮调参，且 AP 仍低于 r844 的 +3px 外扩 .4852** → 只算 **exploratory 候选**。
- **建议**：**不纳入默认 / 不改 config**；GDINO-base 也不是 tiny 的替代品。若下游要召回优先的 56 诊断候选，可保留 `best_preds_56_r853.json`（.4700/TP265/2794）并注明 in-sample、低精度；否则维持 r837 .4674。Florence 放弃，OWLv2 已有结论。

## 1. 数据、口径与新增文件

- GT / 口径与 r817/r826/r837 完全一致：class-agnostic `container`；conf 降序贪心匹配 IoU≥.5；all-point 插值 AP50；post-NMS 预处理 IoU .7、max_det 300；不设 conf 截断。
- 56 图：439 container（14 图 0 GT，42 图有 GT）；52 clean 子集 = 剔 `commons_293/245/095/risk_164`（284 GT，事后诊断口径）。
- 新跑：

| run_id | 模型 / 配置 | load (s) | infer (s) | AP50 | TP/439 | preds |
|---|---|---:|---:|---:|---:|---:|
| `gdino_base_short_800` | `grounding-dino-base`，short 8 词，800/1333，conf/text .001，NMS .7 | 2.01 | 43.51 | **.2773** | 253 | 16761 |
| `florence2_base_short` | `Florence-2-base-ft`，8 类逐类 query，beam3，NMS .7 | 1.07 | 55.87 | .0005 | 6 | 289 |
| `florence2_base_default` | 同上，`common.PROMPTS` 8 词逐类 | 1.61 | 62.65 | .0005 | 6 | 314 |
| `florence2_base_bottle` | 同上，仅 `bottle` | 1.82 | 12.37 | .0008 | 6 | 177 |
| （既有）`gdino_tiny_short_800` | tiny，同 short 配置 | 5.97 | 106.78 | .2254 | 257 | 16741 |
| （既有）`owlv2_base_default` | OWLv2-base-patch16-**ensemble**，default 8 词，960 | 3.67 | 15.09 | .2658 | 255 | 13647 |

- 环境：`D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe`（torch 2.11+cu128，RTX 5070 Laptop 8GB，GPU 空）；HF 离线权重在 `openvocab/weights/hf/`。GDINO-base 沿用 r817 的 `run_gdino56.py` 零改动（只换 `--model/--run-id`）。
- 新文件：`run_florence56.py`（56 版 Florence，逐类 query）、`fusion_r853.py`、`finalize_r853.py`、`coverage_check_r853.py`、`miss188_r853.py`、`_probe_florence_formats.py`、`_probe_florence_single.py`；预测 `preds56/gdino_base_short_800.json`、`preds56/florence2_base_{short,default,bottle}.json`；raw `infer_raw56/`；单源指标已 upsert 进 `results56/rows56.json`；融合/覆盖产物在 `results_r853/`。

## 2. GDINO-base 56：比 tiny 强，但 TP 没变多

**主表（56，post-NMS，max_det 300）**

| 源 | AP50 | TP/439 | preds | recall | precision@full |
|---|---:|---:|---:|---:|---:|
| GDINO-tiny-short（既有） | .2254 | 257 | 16741 | .5854 | .0154 |
| **GDINO-base-short** | **.2773** | **253** | **16761** | .5763 | .0151 |
| Δ | **+5.19pp** | −4 | +20 | −0.91pp | — |
| GDINO-tiny 过滤（conf≥.1 & area≥.15%） | .2254 | 210 | 1584 | .4784 | .1326 |
| GDINO-base 过滤（conf≥.1 & area≥.15%） | .2704 | 203 | 1072 | .4624 | .1894 |

- 置信度扫描（base）：conf≥.02 → 250/6357；≥.05 → 240/2840；≥.1 → 213/1459；≥.15 → 191/936；≥.2 → 170/627；≥.3 → 108/185；≥.5 → 2/4。tiny 对应为 .02 256/11205、.05 243/5099、.1 217/2156、.15 202/1129、.2 186/689、.3 95/193、.5 3/7。
- → base 在中高 conf（.05–.3）TP 更少但 precision 更高，AP 提升来自**排序/高分段质量**；全阈值 TP（253 vs 257）反而 −4。
- 覆盖互补：base∪tiny 的 matched GT = **273**（both 237 / base-only 16 / tiny-only 20）→ 两代不是包含关系，但 union 也只比 tiny 的 257 多 16。
- 52 clean：base raw **.4713 / TP 230** vs tiny raw .3401 / TP 234；base filtered .4491/192/810。
- 逐图 TP 变化（tiny→base）：+4 `risk_057`(32→36)、+1 `commons_095`(7→8)、+1 `commons_356`(4→5)；−2 `commons_353`、−2 `commons_357`、−2 `commons_335`、−1 `commons_141`、−1 `commons_245`、−1 `risk_104`、−1 `labshield_164_head`。
- 耗时 / 成本：56 图 **load 2.0s + infer 43.5s**（≈0.78 s/图，fp32，本地 GPU），**无 API 费用**；权重 891MB 已有。比 tiny 记录的 106.8s 更快（tiny 那次应受并行/预热影响）。

## 3. OWLv2-ensemble：已在 r826 跑过，无新数字

- 权重 `google__owlv2-base-patch16-ensemble` 就是 r826 的 `owlv2_base_default`（局部权重路径同名）：**56 AP50 .2658 / TP 255 / 13647 框**（short .2687 / 254 / 13827）；pilot15 `.4761`。**已覆盖，本轮不重复跑**。
- `owlvit-base-patch32` 本地也有权重（pilot15 只 .2176），既非任务要求且 pilot 已低，本轮未跑 56。

## 4. Florence-2-base-ft：不可行（结论 + 证据）

**关键发现**

1. **逗号列表失效**：`<OPEN_VOCABULARY_DETECTION>bottle, beaker, ...` 时模型把整串当 1 个 phrase，只回 1 个 box（且把输入原样 echo 出来）；`bottle, beaker` 同样只回 1 框。只有**单类 query**（`<OPEN_VOCABULARY_DETECTION>bottle`）才按物体出多框（`commons_293` 上 `bottle` 回 12 框，`beaker/flask/jar/vial/...` 各回 1 个整图/垃圾框）。→ 56 版按 8 类逐类生成再合并 NMS。
2. **框质量本身差**：short 配置 289 框中，439 个 GT 的 best-IoU **≥.5 仅 6 个**、≥.3 29 个、≥.1 69 个，**中位数 .004**（bottle-only 中位 0.0）。把 conf 全部设为 1 的 AP 仍 .0006 → 不是排序/置信度 proxy 的问题，是**框不在 GT 上**（多在标签/小部件上，或整图大框）。
3. **环境**：全局 transformers 5.27 的 native Florence2 加载该 checkpoint 会缺 `language_model.*` 约 231M 参数（随机初始化）；`Florence2Processor` 因 tokenizer 无 `image_token` 报错。解决：`pip install --target .tf446 transformers==4.46.3 tokenizers==0.20.3 huggingface-hub==0.26.2 timm==1.0.11 --no-deps`，`trust_remote_code=True` 用本地权重里的 `modeling_florence2.py`，fp16 + `pixel_values.half()`。**这段依赖只适合 Florence 这个一次性实验，不进入主环境**。
4. 置信度 proxy = 4 个 `<loc_*>` token 的平均 logprob 取 exp（无校准分数）；本次实验用它排序。
5. 对 oracle 的“贡献”：short 在核心并集上多 2 个 GT（`commons_293` gi18、gi40），但属低质量巧合框（整套 best-IoU 中位 .004）→ **不能算有效覆盖**。

**结论**：Florence-2-base-ft 的 `<OPEN_VOCABULARY_DETECTION>` 在这套密集玻璃器皿图上不能当检测源；需要逐类 query（8×成本）+ 框质量差 → **不建议纳入，也不必在 56 上再调**。若以后要试，应换 Florence-2-large 或 `<REGION_PROPOSAL>`/`<OD>` 微调版，并在新 holdout 上先验。

## 5. Oracle 覆盖（GT best-IoU≥.5）

「核心 8 源」= v3 + 5 个 YOLO 单模（yolo26l/26m/26x/11x/11l）+ GDINO-tiny + OWLv2-default + YW-coco + Kimi；「旧全量」= 核心 + OWL-short + YW-bottle + YW-wide。

| 源集合 | 覆盖 GT | 覆盖率 | vs 核心 |
|---|---:|---:|---:|
| v3 | 180 | 41.00% | — |
| Kimi | 218 | 49.66% | — |
| GDINO-tiny | 257 | 58.54% | — |
| **GDINO-base** | **253** | **57.63%** | — |
| OWLv2-default | 255（best-IoU 256） | 58.09% | — |
| YW-coco | 234 | 53.30% | — |
| **v3 ∪ Kimi（r846 两源）** | **251** | **57.18%** | — |
| **核心 8 源（题述 74.3% 口径）** | **326** | **74.26%** | — |
| 旧全量（核心 + 3 变体） | 327 | 74.49% | — |
| 核心 + GDINO-base | **327** | **74.49%** | **+1** |
| 旧全量 + GDINO-base | **328** | **74.72%** | **+1 vs 旧全量** |
| 核心 + Florence | 328 | 74.72% | +2（无效） |
| 旧全量 + GDINO-base + Florence | 330 | 75.17% | +3（无效） |

- **GDINO-base 唯一净新增 GT**：`commons_293` gi14，xyxy [301,80,315,111]，命中框 conf **.27**（它也是 188 漏检里被 base 覆盖、但旧源没覆盖的那个）。
- **188 个 v3+Kimi 漏检**（`miss188_r853.json`）：旧核心并集覆盖 75/188，加变体 76/188；GDINO-base 覆盖 **44/188**（23.4%；conf 中位 .0948，≥.1 21 个、≥.2 12、≥.3 1；最多 `commons_108` 6、`commons_293` 5、`risk_111` 4、`commons_095` 4、`risk_057` 3）。同口径对照：GDINO-tiny 48、OWLv2 48、yolo_union5 43、YW 39 → **base 的 44 并不比 tiny/OWL 多，且 43 个与旧源重叠**。
- 含 GDINO-base 后：旧核心 326 → 327（→ 覆盖 76/188）；旧全量 327 → 328（→ 77/188）。**一句话：oracle 只 +1 GT，补漏作用接近于 0。**

## 6. 融合：只有低权重 anchor-union 有 +0.26pp（不显著/不推荐）

基线：r837 含 Kimi best 逐位复现 **.4674 / TP 255 / 1424**（`v3 .45@.47 + yoloWBF .40@.05 + owl .10@.17 + kimi 1.0@.57`；iou .38 / avg / CN / drop none）。`fusion_r853.py` 总 79s（单进程），共约 900+ 组评测。

### 6.1 当第 5 个 WBF voter（360 组）→ 掉点

在 r837 best 配方上追加 GDINO-base（filtered 或 raw；w ∈ {.05,.1,.2,.3,.5,.75,1,1.5} × conf∈{.05,.1,.15,.2,.25,.3,.4} × ct∈{avg,max,weighted} × iou .38 + 局部 iou 扫描）：

| 配置 | AP50 | TP | preds |
|---|---:|---:|---:|
| 基线 r837 best | .4674 | 255 | 1424 |
| + GDINO-base 5th（best：filtered, w .05/.1, conf .3, avg, iou .38） | **.4657** | 255 | 1448 |
| + GDINO-base 5th（raw） | 不在 top10（≤.4657） | 255 | — |

→ 五个源后 count_norm 分母 5、低分 GDINO 框稀释原有共识，**不如不加**（与 r826 加 OWL/YW 掉点同型）。

### 6.2 用 GDINO-base 支持度 rerank（192 组）→ 噪声

对 r837 best 的 1424 个簇计算 `gdinoB_support = max{conf | IoU≥.5}`，`conf' = conf×(1+β·s)` 或 `conf+β·s`（s≥th 才生效；th 8 档 × β 6 档 × filtered/raw）：

| 配置 | AP50 | TP | preds |
|---|---:|---:|---:|
| 基线 | .4674 | 255 | 1424 |
| + rerank best（filtered, th .4, β .05, add / raw, th .05, β .1, add 等） | **.4675** | 255 | 1424 |

→ **+0.01pp**、TP 不变、纯排序微调，可忽略。

### 6.3 anchor-union：唯一涨点（56 组，in-sample）

保留 r837 best 全部框，把 GDINO-base(raw) 中 `conf≥th` 且与现有框 **IoU<.5** 的框追加，分数 = `conf×w`，再按 300/图截断（th 7 档 × w 4 档 × filtered/raw）。

| 变体 | th | w | 新加框 | AP50 | TP/439 | preds | recall | precision@full |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 基线 r837 best | — | — | — | .4674 | 255 | 1424 | .5809 | .1791 |
| **base raw** | **.05** | **.3** | 1586→1370 | **.4700** | **265** | **2794** | **.6036** | .0948 |
| base raw | .05 | .5 | 1586→1370 | .4692 | 265 | 2794 | .6036 | .0948 |
| base raw | .10 | .3 | 584→411 | .4685 | 259 | 1835 | .5900 | .1411 |
| base raw | .15 | .3 | 288→197 | .4683 | 258 | 1621 | .5877 | .1592 |
| base raw | .20 | .3 | 147→105 | .4680 | 257 | 1529 | .5854 | .1681 |
| base filtered | 任何 | — | 更少 | ≤.4677（top10 全 raw） | — | — | — | — |

**候选 `.4700` 的证据与注意事项**

- 落盘 `results_r853/best_preds_56_r853.json`（2794 框，含 `src`：WBF 原簇 + `gdinoB` 追加框）；**重读复算逐位一致 .4700 / 265 / 2794**。
- 对比 `.4674`：**+0.26pp，TP +10（255→265），preds +1370（1424→2794），无丢 TP**；recall +2.27pp；precision@full 几乎腰斩（.1791→.0948）。**AP 增益全部来自低分尾部召回**，不是 precision 提升。
- 按图 paired bootstrap（B=1000，seed 853，重算 AP）：**均值差 +0.25pp，95% CI [+0.06, +0.48]pp，P(diff>0)=.993**。CI 刚好不含 0，但 **不含调参选择偏差**：这是 56 组网格（外加前面 360+192+315 组）在同一 56 图上挑出的最大值，**不能当独立验收**。
- **52 clean**：.6954 → **.6982（+0.28pp，TP 225→233，preds 759→1998）**；方向一致，但同样 in-sample。
- 逐图：7 张升（`commons_170` +.0526、`commons_355` +.0476、`commons_321` +.0209、`commons_141` +.0134、`commons_356` +.0128、`risk_057` +.0113、`commons_293` +.0022），5 张降（`commons_108` −.0409、`risk_104` −.0014、`risk_111` −.0006、`commons_109` −.0005、`commons_095` −.0001）。
- **10 个新 TP**（全由 `gdinoB` 追加框命中，且 pred_conf 都 ≤.081）：`commons_108` gi15(.051)、`commons_141` gi6(.017)、`commons_170` gi0(.017)、`commons_293` gi14(.081)、`commons_293` gi49(.071)、`commons_321` gi2(.026)、`commons_355` gi4(.023)、`commons_356` gi9(.028)、`risk_057` gi11(.042)、`risk_057` gi38(.016)。其中 **9/10 属于 v3+Kimi 的 188 漏检**（唯一例外 `commons_321` gi2：v3/Kimi 已覆盖但此前融合没匹配上）。
- 同样值得知道：r844 的纯外扩 +3px 在同 56 上已到 **.4852 / TP 276**（见 `bbox_detect/croprefine_r845.md` 对照），**仍高于本候选 .4700**。所以 `.4700` 不是 56 的新上界，只是“不动框、只加低分召回”的一个小增量。

### 6.4 替换 top 配方里的 GDINO-tiny（12 个 top 含 gdino 配方）→ 普遍变差

对 r837 `top_distinct_by_names` 中含 `gdino` 的全部 12 个配方，用 GDINO-base（filtered 或 raw，同权重/阈值/iou/ct/drop）替换 tiny：

| 配方（r837 top） | tiny AP / TP | **baseF AP / TP** | baseRaw AP / TP |
|---|---:|---:|---:|
| v3+gdino+yoloWBF+kimi (avg .38 weak) | .4583 / 239 | .4547 / 239 | .4534 / 239 |
| v3+gdino+yw+kimi (avg .36 none) | .4657 / 249 | .4537 / 242 | .4520 / 243 |
| **v3+yolo+gdino+kimi（TP 最高 .4530 配方）** | **.4530 / 280** | .4435 / 279 | .4436 / 281 |
| v3+gdino+owl+kimi (avg .42 none) | .4571 / 245 | .4398 / 236 | .4415 / 239 |
| v3+gdino+kimi (weighted .36 none) | .4550 / 243 | .4381 / 237 | .4300 / 238 |
| gdino+owl+yw+kimi (max .5 none) | .4385 / 261 | .4284 / 256 | .4246 / 255 |
| yolo+gdino+yw+kimi (max .5 none) | .4222 / 267 | .4272 / 263 | .4234 / 264 |
| 其余 5 个 | .3845–.4302 | 全部 ≤ 对应 tiny（只有 yolo+gdino+yw+kimi 一项 baseF 略高 .4272 vs .4222） | — |

- 对最佳 base 配方（v3+gdino+yoloWBF+kimi）做 gdinoB 的 w×conf×iou 精修（315 组）：最好 **.4589**（w .4、conf .2、iou .38）vs tiny 原 .4583 → **基本持平，远低于 .4674**。
- 结论：**GDINO-base 独立 AP 更高，但放进 WBF 不能替代 tiny**（12 个里 11 个下降；唯一例外 .4222→.4272 仍远低于 .4674；TP 最高配方 .4530/280 换 base 后 .4435/279）。单源 AP 的“排序好”不等于 WBF 里的“共识/几何好”。

## 7. 成本 / 耗时汇总

| 项目 | 耗时 | 说明 |
|---|---:|---|
| GDINO-base 56 | load 2.0s + infer 43.5s | 本地 fp32，16.7k 框（每图≤300），0 API |
| Florence-2 56 short/default/bottle | 55.9 / 62.7 / 12.4s + load ~1–2s | 8 类逐类 query；短跑实测（含 1.5–3s 首次预热） |
| r853 融合网格（E1+E2+E3+E4+精修） | **78.8s**（单进程） | 360+192+56+36+315 ≈ 959 组评测；bootstrap 另 ~15s |
| 权重 | 891MB（base）/ 444MB（Florence） | 均已在 `openvocab/weights/hf/`，无新下载 |
| 新增依赖 | `.tf446`（transformers 4.46.3 等，约 30MB） | 仅 Florence 实验用，可删，不影响主环境 |

## 8. 局限

- **in-sample**：`.4700` 是在同 56 张 / 439 个 AI GT 上，从 56 组 anchor-union 网格（及其它 ~900 组）选出的最大值；56 已被 r817/r826/r837/r844/r845 多轮调参用过 → 非盲、非验收。bootstrap 只覆盖图抽样方差，不覆盖选参乐观偏差。
- **GT 是 AI 预标**（`merged_boxes_r786`），非用户确认、非 gold；4 张 dense 图 GT 质量存疑（52 clean 口径已并列）。
- GDINO-base 只跑了任务指定的 short prompt（800/1333）；未试 default/core/更小分辨率/tile；但按其单源 .2773 与 tiny 同配置对照，结论方向清楚。
- Florence 只试了 `base-ft` + `<OPEN_VOCABULARY_DETECTION>` 逐类 + greedy/beam3 + logprob proxy；未试 large / OD / region-proposal / 其他 prompt 模板；但框 best-IoU 中位 .004 已说明 base-ft 不适用。
- WBF 的 E1 只围绕 r837 best 配方加 5th voter，未对「5 源 + 重新搜全部参数」做全网格（r837 已显示 5 源整体不合规/掉点）；E4 也只替换 top 12 个含 gdino 配方，未重搜。
- 未改 `configs/`、`src/`、`ui/`、`app/`；未 commit。

## 9. 建议

1. **默认多源/融合：不改**。GDINO-base 不能当 WBF voter（.4657）、不能替代 tiny（11/12 变差）、rerank 无感（.4675）；唯一 +0.26pp 的 anchor-union 是 in-sample 低分补框，precision 腰斩，且仍低于已知 r844 +3px .4852。
2. **GDINO-base 的定位**：比 tiny 更好的**独立单源**（56 .2773、52 .4713），可留作诊断 / 后续高置信确认信号 / 新 holdout 的候选源；但它的高置信段 TP 不多（conf≥.2 只有 170），oracle 净新增仅 1 个 GT → **补漏价值很低**。
3. **若必须报一个“新源补漏”候选**：`results_r853/best_preds_56_r853.json` = r837 best + GDINO-base(raw) anchor-union（conf≥.05, w .3）→ **.4700 / TP 265 / 2794**；务必并列写明 in-sample、+0.25pp 的 bootstrap CI 刚好过 0、precision@full .095、52 clean .6982、以及 9/10 新 TP 来自 188 漏检。**不要写成对外默认/验收成绩**。
4. **Florence-2：放弃**；**OWLv2-ensemble** 已在 r826 有结论（.2658）无需再跑。
5. 要在 56 上把 oracle 从 74.3% 再推高，靠换更大的开源检测器（GDINO-base/Florence/OWLv2）已近饱和（只 +1 有效 GT）；下一步还是应回到**可信 GT（用户确认 / dense 逐瓶口径）与 20–40px 小框**，或试 r844 的外扩类后处理（已 .4852，但同样需新 holdout 验证），而不是继续在 56 上加源调权。

## 10. 复现与产物

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\resident_optimizer\openvocab
$py='D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe'
$env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'

# 1) GDINO-base 56（~45s，输出 preds56/infer_raw56/results56）
& $py -X utf8 run_gdino56.py --model weights/hf/IDEA-Research__grounding-dino-base --run-id gdino_base_short_800 --prompts short

# 2) Florence-2 56（已装 .tf446；逐类 query）
& $py -X utf8 run_florence56.py --run-id florence2_base_short --prompts short
& $py -X utf8 run_florence56.py --run-id florence2_base_default --prompts default
& $py -X utf8 run_florence56.py --run-id florence2_base_bottle --prompts single_bottle

# 3) 覆盖 / 188 漏检 / 融合 / 落盘+bootstrap
& $py -X utf8 coverage_check_r853.py      # 单源 matched/best-IoU + 覆盖组合
& $py -X utf8 miss188_r853.py             # 188 漏检被各源补回情况
& $py -X utf8 fusion_r853.py              # E1/E2/E3/E4 网格，~79s
& $py -X utf8 finalize_r853.py            # .4700 候选落盘、bootstrap、逐图、新 TP
```

| 路径（相对 `openvocab/`） | 说明 |
|---|---|
| `openvocab_big_r853.md` | 本报告 |
| `run_gdino56.py`（既有，未改） | GDINO-base 56 推理（换 --model/--run-id） |
| `run_florence56.py` | Florence-2 56 逐类 query 推理（`.tf446` + remote code） |
| `preds56/gdino_base_short_800.json` | GDINO-base 56 post-NMS 预测（16761 框） |
| `preds56/florence2_base_{short,default,bottle}.json` | Florence-2 三配置 56 预测（289/314/177 框） |
| `infer_raw56/gdino_base_short_800.json`、`florence2_base_*.json` | NMS 前原始输出（Florence 含各 token logprob） |
| `results56/rows56.json` | 单源指标（已 upsert 4 个新 run） |
| `results_r853/summary_r853.json` | E1–E4 全量结果（top10 + E4 全表 + refine top15） |
| `results_r853/best_preds_56_r853.json` | **.4700 候选**逐图框（2794 框，xyxy/conf/src） |
| `results_r853/summary_final_r853.json` | 候选 vs 基线、bootstrap、逐图 AP、新 TP、重读复算 |
| `results_r853/miss188_r853.json` | 188 漏检 × 各源 bestIoU/conf、净新增 GT |
| `fusion_r853.py` / `finalize_r853.py` / `coverage_check_r853.py` / `miss188_r853.py` | 复现脚本 |
| `run_gdino_base_short56.log`、`run_florence_*56.log`、`run_fusion_r853.log`、`run_finalize_r853.log` | 运行日志 |
| `.tf446/` | 本地旧 transformers 依赖（仅 Florence 用，可删） |

**未改动**：`configs/fusion_sources.json`、`src/bbox_fusion.py`、`ui/`、`app/server.py`、GT、既有 preds；未 commit。

## 11. 给 lead 的 ≤8 行摘要

- **GDINO-base 56 AP50 = .2773，TP 253/439，preds 16761**（short prompt，load 2.0s + infer 43.5s，本地 0 API）；vs GDINO-tiny **.2254 → +5.19pp**，TP −4；52 clean .4713 vs tiny .3401。单源更强但 TP 没变多（tiny∪base=273）。
- **OWLv2-ensemble** = r826 的 `owlv2_base_default`（56 .2658 / TP 255），已跑过，无新数字。
- **Florence-2-base-ft 不可行**：逗号列表只回 1 框 → 逐类 query；56 AP **.0005（TP 6/439）** / default .0005 / bottle .0008；GT best-IoU 中位 .004，不是排序问题，别继续投。
- **oracle**：核心 8 源并集 326/439=**74.26%**（题述 74.3% 对上）→ +GDINO-base 327（**74.49%**，仅 +1）；含变体 327→328（+1）→ +Florence 330（无效）。v3+Kimi 漏的 **188**：base 覆盖 44，但 43 已被旧源覆盖，**净新增仅 1**（commons_293 gi14）。
- **融合**：base 当第 5 voter 掉到 .4657；rerank .4675（TP 不变）；**替换 tiny 的 12 个 top 配方中 11 个变差**（.4530→.4435、TP280→279；唯一例外 .4222→.4272）；精修最好 .4589 ≈ tiny .4583。
- **唯一涨点**：r837 best 上 **anchor-union**（base raw，conf≥.05，IoU<.5 才加，`conf×.3`）→ **AP .4700，TP 255→265（+10），preds 1424→2794**，无丢 TP；bootstrap B=1000 **+0.25pp，CI [+0.06,+0.48]pp，P=.993**；52 clean .6954→.6982；10 新 TP 中 9 个属 188 漏检。**in-sample 网格最大值、precision@full 腰斩至 .095、仍低于 r844 +3px .4852** → 仅 exploratory 候选。
- **建议**：**默认不纳入/不改 config**；GDINO-base 只作独立强单源/后续诊断；若报候选留 `results_r853/best_preds_56_r853.json` 并注明 in-sample；Florence 放弃；oracle 已近饱和，下一步回到可信 GT 与小框召回。

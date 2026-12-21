# GLM-4V-flash 56 张独立集 · 容器 bbox 评估票（r819）

> **用途边界**：这是 **模型评估票 / GT 审计辅助**，不是人工 GT，不是验收。GT 是 `merged_boxes_r786.json`（56 图、439 个 `container`，AI 预标注、用户未确认、非 gold）。所有数字只表示"与这份 AI GT 的一致程度"。
> 目录：`reports/fusion/resident_optimizer/alt_vlm/glm56/`（本轮只写此目录，未 commit）。
> 时间：2026-12-21 01:55–02:02（Asia/Shanghai）；模型：智谱 `glm-4v-flash`，`temperature=0.1`。

## 0. 一句话结论

**GLM-4V-flash 不能当 56 张独立集的 bbox 评估票，也不能进 bbox 融合源。**
56/56 调用成功、56/56 JSON 解析成功，但 **GLM-only container AP50 = 0.0000、TP = 1/439、preds = 140**（v3 = 0.3366 / TP 180）。140 个框里 109 个（77.9%）与任何 GT 的 IoU < 0.1，仅 1 个框 IoU ≥ 0.5；对 v3/YOLO 已命中集合**零新增 GT 覆盖**。融合后 AP50/TP 无任何增益，权重给大反而明显掉点（v3+GLM 权重 1.0：0.3366→0.1965）。

## 1. 主结果（AP50 口径与 r817/r808 完全一致）

AP50 = 置信度排序贪心匹配 IoU≥0.5，全点插值；所有预测映射为单类 `container`。复跑 `eval_glm56_r819.py` 的基线复现结果：v3 **.3366 / TP 180 / 567**，yolo_union5 **.2802 / TP 241 / 3457**，yolo_wbf **.2877 / TP 241 / 3411**，v3+yolo(.7) **.3673 / TP 250 / 3633**，与 `fusion/results_r817/summary_r817.json` 逐位一致。

| 来源 | AP50 | TP | GT | preds | recall | precision@full |
|---|---:|---:|---:|---:|---:|---:|
| **GLM-4V-flash only** | **0.0000** | **1** | 439 | 140 | 0.0023 | 0.0071 |
| VLM v3（参照） | 0.3366 | 180 | 439 | 567 | 0.4100 | 0.3175 |
| YOLO union5（参照） | 0.2802 | 241 | 439 | 3457 | 0.5490 | 0.0697 |
| YOLO top5 WBF（参照） | 0.2877 | 241 | 439 | 3411 | 0.5490 | 0.0707 |
| v3 + YOLO union5 w=.7（融合基线） | 0.3673 | 250 | 439 | 3633 | 0.5695 | 0.0688 |

- **GLM 唯一 1 个 TP**：`risk_110`，预测 `[398,470,456,538]` 对 GT `[403,464,479,553]`，IoU **0.507**，而这个 GT 本来就被 v3 命中 → **GLM 相对 v3 新增 TP = 0**，相对 v3∪YOLO 新增 TP = 0，`union(v3,yolo,glm)` 仍是 267 个 GT 命中（= v3∪YOLO）。
- 框级定位质量（每个预测对任意 GT 取最大 IoU）：GLM mean **0.0553**、median **0.0000**，≥0.1 仅 22.1%、≥0.3 仅 2.86%、≥0.5 仅 **0.71%**（1/140）、≥0.75 = 0；v3 同口径 mean 0.3558、median 0.3208、≥0.5 32.1%、≥0.75 13.4%。**不是"少而准"，而是几乎全部没框在容器上**。
- 置信度不可用：GLM 框置信度均值 0.866，其中 118 个恰为 0.9、6 个 1.0（124/140 ≥ 0.9）；但 ≥0.9 的框里仍只有 1 个 TP。按 0.3/0.5/0.7/0.9 阈值过滤，AP50 全为 0.0000；阈值 ≥0.99 时 TP=0（只剩 6 个框）。
- 分图：42 张 GT>0 的图里 40 张输出了框，但只有 `risk_110` 1 张能产出 TP；其余 39 张全部 0 TP。14 张 GT=0 的图里 7 张仍输出框（共 11 个 FP 框）。

## 2. 调用成功率 / 产出

| 项 | 值 |
|---|---:|
| 图片数 | 56 |
| HTTP 成功（200） | **56/56 = 100%** |
| JSON 解析成功 | **56/56 = 100%**（47/56 带 ```json 围栏，已容错剥离；0 次解析重试） |
| 有框图 / 零框图 | **47 / 9** |
| 原始框 / 非法丢弃 / 有效框 | 142 / 2 / **140**（丢弃的是 `epa_big_piney_mercury_spill` 的两个 `[0,0,0,0]`） |
| 框/图 | mean 2.50，median 2，min 0，max 14（v3 为 567 框 mean 10.1） |
| `label` 取值 | 56 图全部为 `"container"`（合规）；type 以 test_tube 46、reagent_bottle 41 为主 |
| finish_reason | 56/56 `stop`（无截断） |
| tokens | prompt 53,056 + completion 7,599 = **60,655** |
| 延迟 | 均值 3.24 s / 中位 2.60 s / 最大 11.18 s；串行合计 181 s（并发 2，墙钟约 94 s） |
| 重试 | 0 次（56 次尝试全部首次 200） |

- **max_tokens 用 1024**：实测智谱 `glm-4v-flash` 硬上限 1024，传 1500 会直接 HTTP 400（`1210: max_tokens参数非法：限制数值范围[1,1024]`，r818 eval_panel 已踩过）。本次 56 次全部 `finish_reason=stop`，1024 未造成截断。**这是对任务里"1500"的必要偏离**。
- 图像：原图按长边 ≤1024 等比缩放（仅 7 张被缩；`epaextra_011` 3024×4032→768×1024），统一转 RGB JPEG q92 后 base64，`data:image/jpeg;base64,...`；输出坐标按 `orig/sent` 比例映射回原图像素再评。发送的 56 张图与其 sha256 存在 `sent/` 与 raw 行内，可复核。
- 解析容错：去 ``` 围栏/前后杂文 → 平衡括号抽 JSON → 去尾逗号/`//` 注释 → 接受 `{boxes:[...]}` 或根数组 → xyxy 数值/`bbox`/`x1..y2` 兼容 → 坐标交换/裁到图内/丢弃面积<9px²（2 个全零框）；解析失败重试 1 次（本次未触发）。

## 3. 错误样例（绿=GT，红=GLM-4V-flash；叠图在 `overlays/`）

| 样例 | 现象 | 证据 |
|---|---|---|
| `commons_293`（GT 81） | **网格化幻觉**：9 个框左上角逐个 `(10,50),(30,70),…(170,210)`，步长恒为 (20,20)，一条斜线穿过货架，与真实瓶子无关 | 最高 IoU 0.19，0 TP；[overlay](overlays/overlay_commons_293.jpg) |
| `labshield_164_head`（GT 25） | **整排等距假框**：14 个框 x=8,25,52,80,…,380 步长约 30、y 全在 350–470（左侧空白台面），右侧真实试剂瓶/托盘完全没框住 | 最高 IoU 0.12，0 TP；[overlay](overlays/overlay_labshield_164_head.jpg) |
| `risk_044`（GT 1，单瓶） | **只框局部**：GT `[143,115,347,521]` 整瓶，GLM `[238,286,368,456]` 只框到瓶身右下 1/3，瓶盖瓶颈瓶底全丢 | IoU **0.21**；[overlay](overlays/overlay_risk_044.jpg) |
| `risk_052`（GT 1，单瓶） | 瓶身一条窄竖条 `[238,276,268,587]`，对 GT `[147,93,345,572]` | IoU 0.09 |
| `commons_072`（GT 1，细长试管） | 只框到中段 `[238,276,288,395]`，GT `[279,41,307,596]` 贯穿全高 | IoU 0.05 |
| `risk_136`（GT 0，洁净室走廊） | **空图误报**：在右侧椅子/地面处给 2 个 `test_tube` | 0 GT → 2 FP；[overlay](overlays/overlay_risk_136.jpg) |
| `risk_110`（GT 3） | 唯一 TP：圆底烧瓶命中（IoU .507）；另 1 框 `[297,408,355,496]` 框在实验服上 → FP | [overlay](overlays/overlay_risk_110.jpg) |
| `epa_big_piney_mercury_spill`（GT 7） | 返回 2 个 `[0,0,0,0]` 占位框 → 裁后丢弃 → 0 有效框 | 0 TP |
| `commons_093`（GT 1） | 直接返回 `{"boxes":[]}` → 漏 | 0 TP |

零框 9 图：`commons_093`、`risk_124`、`risk_154`、`extkimi_003`、`extkimi_005`、`epaextra_004`、`epaextra_007`、`epaextra_011`、`epa_big_piney_mercury_spill`。
GT=0 但出框（11 FP / 7 图）：`risk_136`(2)、`risk_163`(1)、`extkimi_001`(2)、`extkimi_004`(1)、`extkimi_009`(2)、`extkimi_010`(2)、`epaextra_002`(1)。

**典型症状是"坐标模板 / 网格幻觉"**：多个不同图的框坐标呈等步长序列（如 commons_293 的 (10,50)→(170,210)；epa_chemicals_above_utensils 8 框步长 (60,10)；commons_245 9 框步长 (60,−10)），或在同一 y 排成等距一行；单物体图则严重缩水/偏移。模型看起来"知道要输出什么格式、大概有什么类别"，但没有可用的像素级定位。

## 4. 鲁棒性探针：换 prompt / 换坐标约定也救不回来（诊断，不改主票）

为排除"只是 prompt 写法或坐标约定不对"，另取 8 张代表图（risk_044、commons_072、commons_331、commons_099、risk_110、commons_177、commons_293、labshield_164_head）× 3 种变体，共 24 次调用（`probe_prompt_variants_r819.py` → `probe_prompt_variants_r819.json`）：

| 变体 | 说明 | 调用/解析 | 总框数 | TP | 最高单框 IoU |
|---|---|---:|---:|---:|---:|
| A_norm1000 | 同一规则，坐标归一化 0–1000（再换算回像素） | 8/8, 8/8 | 11 | **0** | 0.148 |
| B_minimal | 极简 prompt："框出图中所有容器，像素 xyxy" | 8/8, 8/8 | 10 | **0** | 0.271 |
| C_percent_reason | 先按宽高百分比心算再换算像素 | 8/8, 8/8 | 25 | **0** | 0.425 |

24/24 可解析，**0 TP**，最好一个框 IoU 仅 0.425（`labshield_164_head` 的一个瓶）。因此不是坐标约定/提示词单点问题，**GLM-4V-flash 的 grounding 能力本身达不到 bbox 可用门槛**。

## 5. 融合探测：无增益，不可入融合

`eval_glm56_r819.py` 用 r817 同一套 `anchor_union` / `greedy_weighted_union` / `wbf` 做简单 union 与 WBF（GLM 作为 only-new 候选，或作为 anchor 反过来加 v3/YOLO；权重/阈值网格见 `glm56_eval_r819.json: fusion.variants`）。**以下最好值均在本 56 张上调出，属探索性、非验收**。

| 融合方案（取该方案最好配置） | 配置 | AP50 | TP | preds | 相对基线 |
|---|---|---:|---:|---:|---:|
| v3 anchor + GLM only-new | w≤.5, th=0 | 0.3366 | 180 | 707 | **+0.0000 / +0 TP**（精度 .3175→.2546） |
| v3 anchor + GLM only-new | w=1.0, th=0 | 0.1965 | 180 | 707 | **−0.1401** |
| v3+YOLO(.7) anchor + GLM only-new | w=.05, th=0 | 0.3665 | 250 | 3771 | −0.0008 / +0 TP |
| v3+YOLO(.7) anchor + GLM only-new | w=.05, th=.99 | 0.3673 | 250 | 3639 | 0（只多加 6 个高置信框，TP 不变） |
| greedy weighted union v3*1+YOLO*.7+GLM*w | w=.05, th=.99 | 0.3668 | 250 | 3598 | 0（= 原 greedy 基线 .3668） |
| greedy weighted union | w=1.0, th=0 | 0.2220 | 248 | 3707 | −0.1448 |
| WBF v3 + GLM（2 源） | w=.1, max/avg | 0.3346 | 179 | 705 | −0.0020（还丢 1 TP） |
| GLM anchor + v3 only-new | w=1.0 | 0.1940 | 179 | 705 | −0.1426 |
| YOLO union5 anchor + GLM only-new | w=.1 | 0.2770 | 241 | 3595 | −0.0032 / +0 TP |

- 所有配置 **TP 最多 250（与 v3+YOLO 基线相同）**，GLM 没有把任何一个"v3/YOLO 都没找到"的 GT 找回来（GLM TP 是 v3 的子集；`v3∪yolo∪glm = v3∪yolo = 267`）。
- 权重一变就掉点，原因就是 140 个框里 139 个非 TP；置信度还是模型自报 0.9+ 的虚假高置信。**入融合只有负收益**。

## 6. 结论与建议

1. **不能当 56 票**：格式 100% 可解析，但定位 AP50=0、TP=1，连"低质量票"都算不上——它没有提供超过随机的 bbox 信号（best IoU 中位数 0，77.9% 框 IoU<0.1）。
2. **不能入 bbox 融合**：union / only-new / WBF / 反向 anchor 都没有 TP/AP 增益；给高权重掉 0.14 AP50。
3. **能用在哪**：仅限不要求像素定位的"看图说话/质检"类评估（如 r818 eval_panel 的叠图语义审计）；**不要**把它的 bbox 用于 GT 审计定位、补框、训练标签或融合源。若要专门审计，应换有 grounding 的模型（v3 所用 VLM / Kimi / MiniMax 等）或检测器，并且依旧只当评估票，不当人工 GT。
4. **备注**：本次是单次采样（temperature 0.1）；3 变体 × 8 图探针与"网格/等距假框"现象一致，足以支持上述结论。若要正式写进评审，建议把本报告标为 `exploratory / not acceptance`。

## 7. 产物与复现

全部在 `reports/fusion/resident_optimizer/alt_vlm/glm56/`；未 commit，未改本目录外文件。

| 文件 | 说明 | sha256（前 16） |
|---|---|---|
| `run_glm56_r819.py` | 调 API、缩放/编码、解析、回映射；`--only`/`--workers`/`--force` | `0989F405B8F73C90` |
| `eval_glm56_r819.py` | AP50 复核 + 融合网格 + 覆盖 + CSV | `E20FD1CD141F1144` |
| `glm56_preds_r819.json` | 56 图规范预测（原图像素 xyxy/type/confidence；"boxes" 可直接套 r817 口径） | `8CC87F4162A34224` |
| `glm56_eval_r819.json` | 全部指标、融合网格、逐图明细、诊断 | `13FA53EDE1386043` |
| `glm56_per_sample_r819.csv` | 逐图 n_gt/n_glm/n_v3/n_yolo/glm_tp/v3_tp/yolo_tp/glm_best_iou | `9D019BFD9DB85255` |
| `raw/glm56_raw_r819.jsonl` | 56 行原始：content、usage、attempts、sent sha256、boxes_sent/boxes | `5072B65D66392FF1` |
| `sent/*.jpg` | 实际发给模型的 56 张图（最长边 ≤1024） | 见 raw 行 `sent_sha256` |
| `probe_prompt_variants_r819.py` / `.json` | 3 变体 × 8 图鲁棒性探针 | `E99F43A8FF3AC750`（json） |
| `make_overlays_r819.py` / `overlays/*.jpg` | 7 张错误样例叠图（绿 GT / 红 GLM） | — |
| `run.log` | 调用日志（56 条结果 + 准备记录） | — |

复现（用本机 bundled python，从工作区根）：
```
python reports/fusion/resident_optimizer/alt_vlm/glm56/run_glm56_r819.py --workers 2
python reports/fusion/resident_optimizer/alt_vlm/glm56/eval_glm56_r819.py
python reports/fusion/resident_optimizer/alt_vlm/glm56/probe_prompt_variants_r819.py
python reports/fusion/resident_optimizer/alt_vlm/glm56/make_overlays_r819.py
```
API key 只从 `ZHIPU_API_KEY`（进程 env 或 HKCU\Environment）读取，不落盘、不打印。

### 限制
- GT 是 AI 预标注（未用户确认），AP50 只衡量"与 AI GT 的一致"，不是对人工真值的准确率；GLM 的真值准确率本报告无法下结论。
- 单次前向、temperature 0.1，未做多次采样方差；3 变体探针只覆盖 8 图。
- 置信度阈值/融合权重均在同一个 56 张上选择，存在乐观偏差；即便乐观取最好值也无增益。
- `max_tokens` 1024（API 硬上限，非 1500）；56/56 finish=stop，未截断。

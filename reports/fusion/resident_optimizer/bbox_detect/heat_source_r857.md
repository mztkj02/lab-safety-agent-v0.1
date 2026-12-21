# 热源框（heat_source）首次单遍 VLM 评测：pilot15 探针 + expand56 首测（r857，2026-12-21 12:20 CST）

> 为什么要做：前 10 轮的 bbox 工作全部是 container。heat_source 只在 pilot15 有探索性数字（v2+v1 两遍融合 AP50 **95.65%**，23 GT，权重同 pilot 选），
> expand56 的 r786 预标里只有 **4 个 heat GT 框**，且从未有过 heat 预测 → 热源在 56 上是空白。
> 本轮用 **DeepSeek V4.1 Flash (latest) 直连 API**（`reasoning_effort=off`, temp 0, ≤1024px, 单遍）写了一个热源 prompt，在 pilot15 上做 prompt 探针（探索性），再把定稿 prompt 应用到 56（诊断）。
> **均为探索性/诊断，不是验收。** GT 是 r786 AI 预标（56，且 heat 只标了 4 框，很可能不全）或用户确认的 pilot15（heat 23 框；融合权重在 pilot 上选过）。

## 0. 结论（先看）

| 口径 | AP50 | TP/GT | preds | recall | P@full |
|---|---:|---:|---:|---:|---:|
| pilot15 · prompt v1（初稿） | 0.2495 | 8/23 | 21 | 0.348 | 0.381 |
| pilot15 · prompt v2（加装配/火焰/三脚架规则，定稿） | **0.7783** | **18/23** | 21 | 0.783 | 0.857 |
| **expand56 · prompt v2** | **0.5000** | **2/4** | 6 | 0.500 | 0.333 |
| 历史参照：pilot15 热源 v2主+v1*.7（agent 多轮标注，探索性） | 0.9565 | 22/23 | — | — | — |

- **prompt 措辞影响巨大**：v1 单遍只有 .2495（8/23，13 个 FP）；v2 把"火焰尖/底座/三脚架+石棉网整组/热板+油浴作为一个装置"写清楚后到 **.7783（18/23，3 FP）**。但**仍明显低于历史 95.65%**（那是 agent 逐图多轮标注的 v2+v1 融合，不是同协议，不可直接比）。
- **56 首次热源测量：AP50 0.5000，命中 2/4**（commons_331 bunsen burner、commons_177 alcohol lamp）；**未中 2/4**：risk_074 热板 (best IoU .214)、commons_115 加热套 (.273)。另有 2 个预测在 commons_308（bunsen）、commons_321（hot_plate）——**r786 在这两张没有 heat GT**；这两张到底是不是真热源需人看（r786 只标了 4 个 heat，极可能漏标）。
- 边界：**4 个 GT 的 AP 没有统计意义**；只能说明"单遍 DS latest + 这个 prompt 在 56 上热源召回约一半、框偏松"，以及"热源框精度远没有到可宣称的水平"。不要把 .5000 当成绩。

## 1. 方法

- `heat_vlm_r857.py`：`--suite pilot15|56 --variant v1|v2 --workers 8`。CommandCode 直连 `provider/v1/chat/completions`，model `deepseek/deepseek-v4.1-flash`，`reasoning_effort: "off"`（否则 content 空），`temperature: 0`，`max_tokens 2500`，图缩到 ≤1024，坐标映回原图；逐图完成后原子落盘 + raw JSONL 追加。
- **prompt v1**：简单版（burner 含火焰、hot plate、mantle、oil bath 等；不框容器）。
- **prompt v2（定稿）**：坐标明确为"发给模型的图像像素空间"；burner 顶部=可见火焰尖（无火焰则 burner 顶），底=装置底（不延到台面/反光）；canned burner 宽度按罐体不按上方火焰；mantle 含整个碗体/手柄；oil/water bath  heaters 作为一个装置；若 burner 是三脚架/石棉网组件 → 三脚架+石棉网+burner 合成 ONE box；"多数框占图宽 15–55%"。
- 评估 `heat_eval_r857.py`：贪心 IoU≥.5 匹配、conf 降序、all-point 插值 AP50（与 container 同口径），不依赖置信度校准。pilot15 GT = `data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json` 的 23 heat 框；56 GT = `merged_boxes_r786.json` 的 4 heat 框。

## 2. pilot15（探索性 prompt 探针）

- v1 → v2 提升来自：extheat_034 九个罐式火焰的框对齐（v1 全错位，v2 大部分对上）、extheat_016/029/007/017/022 对齐、去掉多出的 FP。
- v2 未中 5 个：extheat_013 中央 mantle/bath 组 (IoU .378)、extheat_015 右热板 (.459)、commons_317 两个（.482/.460）、commons_092 bunsen+tripod (.0，完全没框到)。
- 3 个 FP（v2）。历史 95.65% 的 v2+v1 融合那次是 agent 逐图多轮标注 —— 单遍 API 不可比。

## 3. expand56（诊断；4 个 heat GT，AI 预标）

预测共 6 框、6 张图有预测（56 图 8 工人约 15 秒跑完）：

| sample | 预测 xyxy / type / conf | GT xyxy / type | IoU | 判定 |
|---|---|---|---|---:|---|
| commons_331 | [310,55,375,270] bunsen 0.95 | [305,99,374,270] bunsen_burner | ≥.5 | **TP** |
| commons_177 | [240,50,280,108] alcohol_lamp 0.95 | [237,67,279,110] alcohol_lamp | ≥.5 | **TP** |
| risk_074 | [100,200,300,320] hot_plate 0.72 | [76,248,204,300] hot_plate_stirrer | 0.214 | miss（框过大/偏上） |
| commons_115 | [240,330,360,375] bunsen 0.55 | [222,300,321,360] heating_mantle | 0.273 | miss（误判 type，偏移） |
| commons_308 | [70,480,190,580] bunsen 0.72 | —（GT 无 heat） | — | FP（疑似漏标，待看） |
| commons_321 | [333,230,400,285] hot_plate 0.72 | —（GT 无 heat） | — | FP（疑似漏标，待看） |

- 56 的热源 GT 只有 4 个框（risk_074、commons_115、commons_331、commons_177，来自 Kimi 预标），**是 container 专项预标里顺带标的 heat，明显不全**；所以在 commons_308 / commons_321 的预测不能直接当 FP，需人看图确认。
- 对照：pilot15 23 heat GT 的 AP 95.65% 是探索性；56 上首次 0.5000（2/4）说明**热源是没被验证过的短板**，且当前单遍 prompt 的框偏松（2 个 miss best IoU .21/.27）。

## 4. 用量 / 成本

| run | calls | prompt tokens | completion tokens | dt 均值 / max | wall |
|---|---:|---:|---:|---:|---:|
| pilot15 v1 | 15 | 10,242 | 910 | 1.9s / 3.2s | 4.6s |
| pilot15 v2 | 15 | 11,705 | 910 | 1.8s / 3.0s | 4.4s |
| expand56 v2 | 56 | 37,774 | 571 | 1.6s / 5.1s | 14.5s |

（8 并发；CommandCode 余额扣费极小，未单独算钱。未发生 429/5xx。）

## 5. 下一步

1. **先补 heat GT**：56 的 heat 只标了 4 框，r786 预标是 container 专项 → 需要人/独立流程确认 heat GT（以及 commons_308/321 的疑似漏标），否则 AP 无意义。
2. 热源单遍 DS 的框偏松（2 个 miss 的 IoU .21–.27）：可试「只框 burner 本体不含火焰」或按 type 分支的 prompt，多遍投票；pilot15 上再迭代（探索性），56 上只诊断。
3. pilot15 历史 95.65% 是 agent 多轮标注的 v2+v1 融合；如果要复用，应优先复现该协议而不是靠单遍直连。
4. 与主融合：热源目前没有进任何融合（r837 best 只 container）；在 GT 不足且单源仅 2/4 的情况下**不建议接入**。

## 6. 产物（本目录）

| 文件 | 内容 |
|---|---|
| `heat_vlm_r857.py` | 运行器（pilot15/56、v1/v2 prompt、8 并发、增量原子写、raw jsonl） |
| `heat_{pilot15,56}_preds_r857*_v2.json` | v2 预测（pilot15、56）；`heat_pilot15_preds_r857_v1.json` 为 v1 初稿 |
| `heat_{pilot15,56}_raw_r857*_v2.jsonl` | 原始响应/usage（含 `heat_pilot15_raw_r857_v1.jsonl`） |
| `heat_eval_r857.py` · `heat_eval_r857.json` | 评测与逐 GT best IoU / 匹配明细 |
| 旧参照 | `reports/fusion/vlm_bbox_pilot15_r798/boxes_v2.json`（heat 21 框）等 |

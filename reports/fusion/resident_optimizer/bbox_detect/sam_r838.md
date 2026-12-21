# r838 — SAM / SAM2.1 box-prompt 精修 56 图融合框

- 日期：2026-12-21 · 执行：`bbox-sam-r838`
- 输入预测：`reports/fusion/resident_optimizer/fusion/results_kimi56_r837/best_preds_56_kimi_r837.json`
  （56 图 / 1424 preds / **AP50 .4674 / TP 255**；同 r837 已保存的 56 图含 Kimi 最佳融合）
- GT：`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`
  （56 图 / **439 container**；另报剔 4 张 dense（`commons_293, commons_245, commons_095, risk_164`）的 **52 图 / 284 GT**）
- 协议：与 r817/r837 相同——class-agnostic container，conf 降序贪心 IoU≥.5 匹配，all-point AP50（无 101 点采样）。
- ⚠️ 所有阈值/规则都是在同一批 56 图上搜的：**exploratory, in-sample，不是 blind，不是验收数字**。GT 为 AI prelabel，非 gold。

## 0. 结论（TL;DR）

| 问题 | 答案 |
|---|---|
| SAM 可用吗？ | **可用**。lab-yolo venv（ultralytics 8.4.233）直接 `from ultralytics import SAM`；`sam_b.pt` + `sam2.1_b.pt` 已下到 `sam_r838/weights/`。56 图 1424 框（每框 3 个 multimask）推理：SAM-B **17.9s**、SAM2.1-B **12.8s**（RTX 5070 Laptop，不含 import/装载）。 |
| 紧 bbox 替换能提 AP 吗？ | **不能，反而明显掉**：SAM-B tight 无门控 AP .4180 / TP 235（−20 TP，bootstrap 差 −.0498，CI [−.0928,−.0133]）；SAM2.1-B tight .4504 / TP 249（−6 TP）。 |
| 平均 / 保底规则？ | 也无收益：avg / blend .25-.75 / inter 全低于 baseline（最低 .4063~.4678）。带门控的 tight 能少掉一点（SAM-B .4661 / SAM2.1 .4654），仍 ≤ baseline。 |
| 有没有任何正收益？ | 只有“紧框 + 2px 外扩 / 只在 mask 比框大时外扩”这类**=轻微扩框**的规则：SAM-B .4753（+.0079，TP 260）／SAM2.1-B .4785（+.0111，TP 264），52 子集 .7017（+.0063）／.6972（+.0018）。**bootstrap CI 均跨 0（p_gt0 .935/.844）**，且是 600 个配置里选出的最好值。 |
| 是 SAM 的功劳吗？ | **不是**。不用 SAM、纯把原框 +2px / +3px：AP .4764（TP 268）／**.4838（TP 275，+.0157）**，56 图上比所有 SAM 规则都高；52 子集 −.002。SAM 的“收益”与普通过框外扩无法区分（只有 SAM-B 的 52 子集 +.0063 略好，但在噪声内）。 |
| 建议 | **不把 SAM 精修接入主流程**。若还想吃这口：盲测一个 1–3px 外扩即可（零成本）；SAM 更适合改做重排/FP 过滤特征，不是改框。 |

## 1. 侦察：权重 / 环境 / 耗时

- 环境：`D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe`，ultralytics **8.4.233**、torch 2.11.0+cu128、CUDA 可用（RTX 5070 Laptop 8GB）。`from ultralytics import SAM` OK，`SAM("sam2.1_b.pt")` 走 `SAM2Predictor`。
- 本机**原先没有** SAM 家族权重（`~/.cache`、`D:\XHHinfo`、项目内及 `weights/` 均无 `sam*.pt / *fastsam* / mobile_sam`）。
- 下载（GitHub 直连被墙；`https://gh-proxy.com/` 前缀可用，见 §7 卡点）：
  - `sam_b.pt` 375,042,383 B，~105s
  - `sam2.1_b.pt` 161,935,802 B，~45s
  - `FastSAM-s.pt` 23,851,578 B，~24s（下载了，**未使用**：FastSAM 的 bbox prompt 只是从 everything-mode mask 里选，并非逐框 box-prompt 分割）
  - 都在 `sam_r838/weights/`。
- 推理实现：`Predictor` / `SAM2Predictor` 的 `set_image()` 缓存图像 embedding，再用 `inference_features(features, src_shape, bboxes=chunk, multimask_output=True)` 对每图所有框分块（chunk=32）解码出 **3 个 mask/框**（用 `conf=0.0` 保留全部 3 个）。保存每个 mask 的：tight bbox、SAM score、像素面积、与 prompt 框的 IoU、面积比 `ar=area_mask/area_box`、框内覆盖率 `cov`。**不保存 mask 本体**（~1.4k 框 × 3 × H×W bool 太大；统计量足够做全部规则）。
- 失败/退化：0 个空 mask（4272/4272 有面积）；大小不一致仅 1 例（`epaextra_002` GT 宽高元数据顺序问题，已按 cv2 实际尺寸覆盖）；无 OOM。

## 2. 方法

对每个原预测框 `o`（xyxy），SAM 返回 3 个 mask；按 `score`（或 `iou_prompt`）选一个 mask，取其 tight bbox `t`。候选变换：

- `tight`：`t`；`avg`：`(o+t)/2`；`blend α`：`(1−α)o+αt`（α=.25/.5/.75）；`inter`：`o∩t`；`grow α`：`o+α(o−t)`（拉离紧框 = 外扩）
- 门控（不满足就**保留原框**）：`ar∈[lo,hi]`、`iou_prompt≥x`、`score≥s`；以及条件 `ar<0.6/0.75`、`ar>1.15/1.3`
- 第二阶段：`tight` 再外扩 `m px` 或缩放 `s` 倍（`tight+px` / `tight×s`），同样带门控
- 规则总数：第一轮 192 个，第二轮 600 个（每模型）；全部 GT-free，只在评估时用 GT。

## 3. mask 质量诊断（决定成败的地方）

| 指标（3 mask/框） | SAM-B | SAM2.1-B |
|---|---|---|
| 面积比 `ar` P5 / P25 / **P50** / P75 / P95 | .315 / .545 / **.678** / .802 / 1.00 | .49 / .739 / **.883** / 1.075 / 1.76 |
| tight-vs-prompt IoU P5 / P25 / P50 / P75 / P95 | .446 / .663 / .771 / .862 / .941 | .307 / .58 / .743 / .841 / .938 |
| SAM score P5 / P25 / P50 / P75 / P95 | .723 / .854 / .908 / .938 / .970 | .368 / .665 / .789 / .875 / .944 |
| `iou_prompt≥.7` 占比 | .679 | .581 |
| `ar∈[.5,2]` 占比 | .811 | .916 |

**要点**：SAM（尤其 SAM-B）给出的 mask 系统性小于 prompt 框——中位面积只有框的 **68%**（SAM2.1 为 88%），且 SAM 自己的 score 很高（中位 .91）。也就是说 mask 贴合的是“物体本身”，而融合框本来就带一点余量；把框替换成紧 bbox 会把这层余量削掉，直接丢 TP。

## 4. 结果

### 4.1 主表（baseline vs 代表性规则 vs 无 SAM 对照）

| 规则 | AP56 | TP56 | AP52 | TP52 | ΔAP56 | bootstrap 95% CI | p_gt0 |
|---|---:|---:|---:|---:|---:|---|---:|
| baseline（r837 原框） | .4674 | 255 | .6954 | 225 | — | — | — |
| SAM-B tight（score, 无门控） | .4180 | 235 | .6285 | 211 | −.0494 | [−.0928, −.0133] | .003 |
| SAM2.1-B tight（score, 无门控） | .4504 | 249 | .6712 | 219 | −.0170 | [−.0460, +.0137] | .146 |
| SAM-B tight + 门控 `iou_prompt≥.85` | .4661 | 255 | .6965 | 226 | −.0013 | — | — |
| SAM2.1-B tight + 门控 `iou_prompt≥.85` | .4654 | 254 | .6925 | 224 | −.0020 | — | — |
| **SAM-B：mask(score) → tight + 2px，门控 `iou_prompt≥.85`** | **.4753** | **260** | **.7017** | **227** | **+.0079** | [−.0020, +.0228] | .935 |
| **SAM2.1-B：mask(score) → tight + 2px，仅 `ar>1.15` 时用** | **.4785** | **264** | **.6972** | **226** | **+.0111** | [−.0046, +.0337] | .844 |
| 对照：不用 SAM，原框 +2px | .4764 | 268 | .6931 | 225 | +.0080 | [−.0176, +.0285] | .785 |
| 对照：不用 SAM，原框 +3px | **.4838** | **275** | .6930 | 224 | **+.0157** | [−.0253, +.0624] | .767 |

（52 子集的 baseline：AP .6954 / TP 225；56→52 剔掉 dense4，dense4 自身 baseline 只有 AP .0596 / 30 TP。52 子集的 bootstrap CI 见 `final_compare_r838.json`：SAM-B 规则差 +.0071 [−.0073,+.0247]，SAM2.1 规则 +.0020 [−.0041,+.0098]，+3px 对照 −.0025 [−.0469,+.0393]。）

### 4.2 无门控变换族（score 选 mask；56 图 AP / TP）

| 变换 | SAM-B | SAM2.1-B |
|---|---|---|
| tight | .4180 / 235 | .4504 / 249 |
| avg | .4399 / 243 | .4612 / 259 |
| blend α=.25 | .4542 / 250 | .4660 / 255 |
| blend α=.5 | .4399 / 243 | .4612 / 259 |
| blend α=.75 | .4363 / 240 | .4625 / 258 |
| inter | .4063 / 228 | .4553 / 247 |
| 第一轮最好（无 px 余量） | grow α=.3, iou≥.75 → .4716 / 258（52 不变） | blend .25, score≥.9 → .4678 / 255（52 .6914） |

**平均/混合全部无效**；唯一过 baseline 的 `grow` 本质就是外扩。

### 4.3 IoU 分布变化

**每 GT 的最佳 pred IoU 分桶（439 GT）**

| | ≥.75 | .5–.75 | .4–.5 | .3–.4 | <.3 | oracle≥.5 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 114 | 141 | 46 | 65 | 73 | 255 |
| SAM-B px2+gate.85 | 112 | 148 | 46 | 63 | 70 | 260 |
| SAM2.1-B px2+ar>1.15 | 114 | 150 | 53 | 68 | 54 | 264 |
| 对照 原框+3px | 99 | 177 | 65 | 61 | 37 | 276 |

**每 pred 的最佳 GT IoU 分桶（1424 preds）**

| | ≥.75 | .5–.75 | .4–.5 | .3–.4 | <.3 |
|---|---:|---:|---:|---:|---:|
| baseline | 114 | 146 | 62 | 114 | 988 |
| SAM-B px2+gate.85 | 112 | 156 | 62 | 113 | 981 |
| SAM2.1-B px2+ar>1.15 | 115 | 159 | 80 | 140 | 930 |
| 对照 原框+3px | 99 | 192 | 101 | 146 | 886 |

- 近失（baseline best IoU∈[.4,.5) 的 **46 个 GT**）：SAM-B 规则只把 **6** 个抬到 ≥.5（均值 .4424→.4649, 23 改善/15 变差）；SAM2.1 规则只抬 **3** 个（均值 .4424→.4389, 19/25）。tight 无门控时近失反而大量掉下去（.4–.5 桶 46→60 / 71）。
- 已匹配 TP 的 IoU 均值：baseline .7261 → SAM-B 规则 .7249、SAM2.1 规则 .7185、+3px .6957（扩框换来更多 TP，但每个 TP 的 IoU 变低）。
- TP 换血：SAM-B 规则 +7/−2（gained: commons_095/109/245/345/353/357、risk_164 各 1；lost: risk_057、risk_111 各 1）；SAM2.1 规则 +16/−7（commons_245 +10，commons_095 +2，commons_293/353/356/357 各 +1；lost: commons_293 −3、commons_356 −2、commons_095 −1、risk_164 −1）；对照 +3px +40/−20（主要在 commons_245 +19、commons_293 +8）。**收益绝大部分来自 dense4**。

## 5. 为什么 SAM 紧框不行

1. **mask 比框小是系统性的**（§3）：中位 ar=.68(SAM-B) / .88(SAM2.1)，score 中位 .91，说明 SAM 很确信地“把物体抠出来”，把框的余量削掉后，原本 IoU 刚好 .50–.55 的 TP 掉到 .5 以下（无门控 tight：SAM-B −20 TP，SAM2.1 −6 TP；已匹配 IoU 几乎不变甚至略升，但数量少了）。
2. **剩余错误主要不是“框不紧”**：439 GT 里 73 个 best IoU<.3、65 个 .3–.4（合计 31% 没有任何框靠近），46 个 .4–.5；即便完美紧框，oracle≥.4 的 301 个 GT 对比当前 TP 255 也只有 **+46** 的上限，而实测规则只救 3–6 个。
3. **正收益全在“略微外扩”上，与 SAM 无关**：原框 +2px/+3px 的对照在 56 图上比所有 SAM 规则好（.4764/.4838 vs .4785 max）。SAM 规则能赢 baseline 的配置（tight+2px、ar>1.15 时扩、grow）全部都是“把框变大一点”；SAM-B 的 `px2 + iou_prompt≥.85` 在 52 子集也 +.0063，是唯一两口径均为正、且不输 +2px 的配置，但 +.0085 的 CI 含 0（p_gt0=.935），且是从 600 配置里挑的最优，**不能当结论**。
4. 另外一个信号：GT 是 AI prelabel（框略松），所以“轻微扩框”本身就有 in-sample 收益；这更说明不应把收益归因于 SAM。

## 6. 下一步建议

1. **不接入主流程**：`tight bbox 替换` / 平均 / blend / inter 都负收益。
2. 若想吃“余量”这口：在**盲集/其它 fold** 上验一个固定的 1–3px 外扩（零模型成本、无需 SAM）；本 56 图上的 +.0157 是 in-sample 选出的，别当验收。52 子集它还是 −.002。
3. 换 SAM 的用法：把 mask 质量/面积比 `ar`/score 作为 **重排或 FP 过滤特征**（例如 ar 极小、mask score 低的框降权；或两框去重时用 mask IoU），而不是改几何；这是独立实验。
4. 若继续攻定位：目标应是那 46 个 .4–.5 的近失 + 65 个 .3–.4；可试 point-prompt/中心点+框组合、或对近失框做 crop 再分割。box-prompt 单框已证明只能救 3–6 个。
5. 更大模型（sam_l 1.25GB / sam2.1_l 449MB）预计无用：SAM-B mask 已高置信（score 中位 .91），缩小是贴着物体边界，不是能力不足；不建议先烧这个时间。
6. 本报告所有数字都是 in-sample exploratory，如需对外/验收：换 blind set 重跑同一套规则（脚本已参数化）。

## 7. 卡点 / 踩坑记录

- **gh-proxy 冷启动不稳定**：HEAD 请求 200 没问题，但 `curl` 实际下载偶发“前 40–70s 一个字节不落盘 / 连接卡死”，且 `Get-ChildItem` 的 Length 要等 handle flush 才刷新（曾在 76s 时以为 0 字节而把已下到 271/375MB 的进程 kill 掉两次，第三次 105.5s 完整成功）。**结论：别中途看大小/杀进程，等 job 完成通知；或改用 Range 分块**（实测 `curl -r 0-4194303` 8.5s 可下 4MB）。
- GitHub 直连不可达，`ghfast.top` 域名解析失败 → 用 `gh-proxy.com`。
- ultralytics SAM 的 `predictor.src_shape` 在 `set_image()` 后不可用（`self.batch` 为 None）→ 用 cv2 读图的实际 (H,W) 传 `inference_features`。
- FastSAM 的 bbox prompt 是“在 everything 结果里 argmax 选 mask”，非 true box-prompt；已下权重未跑（若有人要试，入口在 `models/fastsam/predict.py:prompt`）。

## 8. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\resident_optimizer\bbox_detect\sam_r838
$py = 'D:\XHHinfo\venvs\lab-yolo\Scripts\python.exe'
& $py run_sam_r838.py --weights weights/sam_b.pt --tag sam_b        # 17.9s → sam_b_raw.json
& $py run_sam_r838.py --weights weights/sam2.1_b.pt --tag sam2.1_b  # 12.8s → sam2.1_b_raw.json
& $py eval_refine_r838.py --tag sam_b                               # 192 configs → refine_eval_sam_b.json
& $py eval_refine_r838.py --tag sam2.1_b
& $py eval_margin_r838.py sam_b sam2.1_b                            # 600 configs each → refine_margin_*.json
& $py control_scale_r838.py                                         # 无 SAM 外扩对照 → control_scale_r838.json
& $py final_compare_r838.py                                         # bootstrap → final_compare_r838.json
& $py extra_tables_r838.py ; & $py nearmiss_r838.py
```

## 9. 文件

| 文件 | 内容 |
|---|---|
| `run_sam_r838.py` | box-prompt 推理 → `sam_b_raw.json` / `sam2.1_b_raw.json`（每框 3 mask 的 tight bbox/score/area/iou/ar/cov） |
| `eval_refine_r838.py` | 第一轮 192 规则（tight/avg/blend/inter/grow × sel × gate）→ `refine_eval_*.json` |
| `eval_margin_r838.py` | 第二轮 600 规则（tight+px/scale × gate × ar 条件）→ `refine_margin_*.json` |
| `control_scale_r838.py` | 无 SAM 的纯缩放/像素外扩对照 → `control_scale_r838.json` |
| `final_compare_r838.py` | baseline vs 2 个最佳 SAM 规则 vs 2 个对照 + 1000 次 image-bootstrap → `final_compare_r838.json` |
| `extra_tables_r838.py` / `nearmiss_r838.py` | 无门控族、major4 拆分、适用率、GT IoU 迁移矩阵 |
| `*.log` | `sam*_run.log`, `eval_sam*.log`, `eval_margin.log`, `final_compare.log` |
| `weights/` | `sam_b.pt`(375MB), `sam2.1_b.pt`(162MB), `FastSAM-s.pt`(24MB, 未用) |

## 10. 局限

- GT 是 AI prelabel、非 gold；框略松，轻微外扩的收益可能部分来自 GT 标注口径。
- in-sample：规则/阈值/像素余量都在 56 图上选，最佳值有 selection bias；bootstrap CI 只是把“已选规则”的 AP 差做图像级重采样，**不校正选规则带来的乐观偏差**。
- 4 张 dense 图贡献大部分变化，52 子集上结论更保守（只有 SAM-B 规则 +.0063，其余 ≤0）。
- 仅测试了单框 box prompt + 3-mask 输出取 score/iou；未试 point prompt、crop 重分割、mask 重排；FastSAM 未跑。
- bootstrap B=1000，seed=838；TP gained/lost 基于 greedy matching 的 identity，仅作参考。

# r845 — crop-refine 框精修实验（裁框放大 → VLM 重框 → 映回原图）

- 日期：2026-12-21 · 执行：`bbox-croprefine-r845`
- 范围：只写 `reports/fusion/resident_optimizer/bbox_detect/croprefine_r845/` + 本报告；未 commit；未改 `src/`、`app/`、`configs/`、`ui/`。
- 口径：**in-sample 探索**；GT = `merged_boxes_r786`（56 图 / 439 container，Kimi AI 预标，**非 gold / 非用户确认**）；56 已被多轮调参用过 → **不是盲测、不是验收**。预测 = `results_kimi56_r837/best_preds_56_kimi_r837.json`（1424 框，AP .4674 / TP 255）。
- 任务假设：全源并集 IoU≥.1 覆盖 99.8% 而 IoU≥.5 仅 74.3% → "看到了但框不准"；想试把预测框裁出来放大、让 VLM 在放大图上对同一个物体重框，看能否把 AP 推过 .4674。

---

## 0. 结论（TL;DR）

| 方案（56 图全量，1424 框） | AP50 | TP/439 | GT-centric IoU≥.5 覆盖 | ΔAP vs base | bootstrap 95% CI（图级 paired, B=2000） |
|---|---:|---:|---:|---:|---|
| 基线 `best_preds_56_kimi_r837` | **.4674** | 255 | 58.09% | — | — |
| **crop-refine 直接替换全部 1424 框**（v2 prompt） | **.3912** | **226** | 51.48% | **−7.62pt** | −12.69 ~ −3.97pt（p(>0)=0.00） |
| 对照：纯外扩 +3px（r844 已知，非本实验） | .4852 | 276 | 63.10% | +1.78pt | −2.44 ~ +6.35pt（p(>0)=0.75） |
| **crop-refine 包络（∪ 原框，只外扩）+2px**（事后组合） | **.4891** | **278** | 63.55% | +2.17pt | −1.68 ~ +5.71pt（p(>0)=0.87） |
| 原框 / VLM 框平均 +3px（事后组合） | .4879 | 280 | 64.01% | +2.05pt | — |
| 相对对照：包络+2px − 纯外扩+3px | — | — | — | **+0.39pt** | **−1.80 ~ +2.14pt（p(>0)=0.64）** |

**结论：crop-refine 这个形式没有希望，不建议接入。**

1. **直接拿 VLM 的"最紧致框"替换原框，显著掉点**：.4674 → .3912（−7.62pt，TP 255→226；bootstrap CI 不含 0）。VLM 的紧致框系统性偏小，把**深色 / 透明 / 细的瓶颈与瓶盖切掉**，只框到白色标签或瓶身（典型：`commons_108` 一排白标瓶）。逐框看：1249 个通过 sanity 的框里，**267 个最好 IoU 变差 >.02、仅 208 个变好**，平均最好 IoU Δ = **−0.0053**（v1 prompt 更差：pilot 上平均 Δ −0.013、32 好 60 坏）。
2. **v2 prompt 专门针对"别在标签处停、要含瓶颈瓶盖、宁大勿小"重写后，掉点从 v1 的 pilot7 −9.5pt 收窄到 −6.2pt，但仍为负**；全量 `replace` 仍是 −7.62pt。加"只允许把框变大（enlarge-only）"或"面积门控"也救不回来（.4594 / .4600，仍 < .4674）。
3. **唯一变正的是把 VLM 框只当"外扩包络"**（新框 = ∪(原框, VLM框)，即只用 VLM 伸出去的那部分，再 +2px）：.4891 / TP 278 / 覆盖 63.55%。但 **r844 的纯外扩 +3px 对照已有 .4852 / 276 / 63.10%**，crop-refine 只多 **+0.39pt**，CI −1.8~+2.1、p(>0)=0.64 → 噪声；且收益**全在 dense4**（.0596→.0957，其中 `commons_245` 2→18 TP），**52 clean 反而 −0.76pt**（.6880 vs .6956，`risk_111` 12→8、`labshield_164_head` 24→23）。
4. 换句话说：**"框不准"的可拿增益基本就是"框小了点"**，r844 的 +3px 外扩已经吃掉；crop-refine 的重框本身没有增量信息（甚至方向相反——VLM 把框收得更紧）。**为省调用，可以直接停在这；若要把 .4891 当研究点，必须承认它相对扩展对照不显著。**

---

## 1. 协议与数据

| 项 | 值 |
|---|---|
| 预测 | `reports/fusion/resident_optimizer/fusion/results_kimi56_r837/best_preds_56_kimi_r837.json`（56 图，1424 框；AP .4674 / TP 255） |
| GT | `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`（56 图 / 439 container；AI 预标，非 gold） |
| 图 | GT `image` 字段，`data/real_ehs_independent_holdout_r785/images/<sid>.jpg`，原图尺寸 500×375 ~ 等（用 PIL 实读） |
| 指标 | 与 r817/r837/r844 同：class-agnostic container、conf 降序贪心匹配 IoU≥.5、all-point 插值 AP50；不设 conf 截断。"GT-centric IoU≥.5 覆盖" = 439 个 GT 中 best-IoU over 全部预测 ≥.5 的比例（base 58.09%；**注意**任务里的 74.3% 是"全源并集"口径，不是 1424 框 best_preds 的口径）。 |
| 子集 | `pilot7` = risk_164, commons_095, commons_356, commons_321, commons_345, commons_108, commons_141（7 图 / 249 框 / 94 GT）；`dense4` = commons_293, commons_245, commons_095, risk_164；`clean52` = 56 − dense4；`other49` = 56 − pilot7。 |

## 2. 方法

### 2.1 流程（`run_croprefine_r845.py`）
对每个预测框 b = [x1,y1,x2,y2]（w,h）：
1. **裁框**：外扩 margin = **0.70** × 框尺寸（每边 0.7w / 0.7h），clamp 到原图 `[0,W]×[0,H]`，取整像素 crop。
2. **放大**：目标最长边 896；crop 最长边 >1024 时缩到 1024；放缩比上限 8×（很小的框不无限放大）。用 LANCZOS。
3. **画红框**：在放大图上把原 b 用细红线（线宽 = max(2, 0.25%×最长边)）画出来。
4. **VLM**：CommandCode `https://api.commandcode.ai/provider/v1/chat/completions`，model **`deepseek/deepseek-v4.1-flash`**，`COMMANDCODE_API_KEY`（从 User 环境变量读，不落盘不打印），浏览器 UA，JPEG q=88 base64 data-URI，`temperature=0.1, reasoning_effort=off, max_tokens=400`，并发 **8**。
   提示（v2，最终用）要点：图是 __IW__×__IH__ 的放大裁切；红框是一个容器的粗框；给**该红框所指的单个容器**的最紧致框，坐标是**放大图像素**；TOP=瓶盖/塞/颈的最顶端（**不是标签顶**，瓶颈常暗/透明/细/糊）；BOTTOM=瓶底；LEFT/RIGHT=最宽处；含盖颈、别停标签；只要一个容器；若红框不是容器/盖住多个容器/里面没容器 → `{"xyxy":null,"found":false}`；红框已经贴合就原样返回；**宁大勿小**。输出仅 JSON `{"xyxy":[x1,y1,x2,y2],"found":true}`。
   - v1（先跑，249 框 pilot）：没有"别停标签/含暗瓶颈/宁大勿小"的强调，只有"从瓶口到瓶底，含盖颈"。
   - v2（最终，全量 1424 框）：重写成上述"瓶颈瓶盖常暗/透明，别在标签处停；宁大勿小"。
5. **映回**：`x = ix1 + xc * cw/IW`（`y` 同理）；同时尝试"crop 原像素坐标"解释，取与 b 的 IoU 更高的解释。实测 1266 个 ok 全部被判定为 enlarged 坐标（`coord_space=enlarged`）。
6. **sanity gate（accepted）**：`found!=false` 且 `IoU(mapped, orig) ≥ 0.15` 且面积比 ∈ [0.12, 8] 且宽高 ≥2px。不通过 → 该框不采用（评估时保留原框）。**没有用 GT 做任何筛选**。
7. **评估变体**（`eval_croprefine_r845.py`）：对 accepted 框，按不同规则替换，conf 一律保留原值，框 clip 到原图：
   - `replace`：直接用 mapped 替换（题目主问法）；
   - `mean` / `w_new_0.7` / `w_new_0.3`：原框与 mapped 的平均 / 加权平均；
   - `replace_exp_e`：mapped 每边外扩 e px；`replace_scale_s`：mapped 绕中心放大 s 倍；
   - `replace_drop_nf`：`found=false` 的框直接丢弃（想当 FP 过滤器用）；
   - `replace_enlarge_only` / `gate_area_g` / `replace_tight_only`：只在 VLM 框比原框大（或小）时才采用；
   - `envelope`：`[min(x1,m1), min(y1,m2), max(x2,m3), max(y2,m4)]` 即**只允许 VLM 把框往外撑**（不采用它收缩的部分）；`envelope_exp_e` 再 +e px；
   - `mean_exp_e`：平均后再外扩 e px；
   - **对照组** `base_exp_1..4` / `base_scale_*`：完全不调 VLM，只对原框外扩/缩放（复现 r844 的召回收益），用来区分"VLM 的贡献"与"单纯外扩的贡献"。
   - dense4 / clean52 / pilot7 / other49 子集分别报；另做图级 paired bootstrap（重采样 56 图，B=2000，seed=845）给 AP 差的 CI。

### 2.2 调用与成本

| 阶段 | 图/框 | 调用 | prompt tokens | completion tokens | total tokens | 墙钟 | 备注 |
|---|---:|---:|---:|---:|---:|---:|---|
| 探针（v1） | 1 图 8 框 | 8 | ~4.2k | ~0.13k | ~4.4k | 3s | 验证接口/映射 |
| pilot v1 | 7 图 249 框 | 249 | 133,080 | 4,005 | 137,085 | 43s | 8 并发，1.37s/call |
| **pilot v2** | 7 图 249 框 | 249 | 162,213 | 4,071 | 166,284 | 45s | 8 并发 |
| **rest v2** | 49 图 1175 框 | 1175 | 789,215 | 19,276 | 808,491 | 207s | 8 并发，5.68 calls/s |
| **v2 全量合计** | **56 图 1424 框** | **1424** | **951,428** | **23,347** | **974,775** | **252s（4.2 min）** | 平均 1.40 s/call；~685 tok/框 |

- 全部 1681 次调用（8+249+249+1175）**零 API 错误、零重试**；`err` 计数都是 VLM 自己回 `found=false`（不是网络错）。
- 每次调用 ~668 prompt tokens（看图约 500+ 文本 ~150），completion ~16 tokens（只回 JSON）。
- 单价未知（CommandCode 走套餐额度），只报量：**全量一次 ≈ 97.5 万 tokens / 1424 次调用 / 4.2 分钟@8 并发**。

### 2.3 成功率（v2 全量 1424 框）

| 结果 | 数量 | 占比 |
|---|---:|---:|
| accepted（JSON 合法、found=true、sanity 通过） | **1249** | **87.7%** |
| ok 但被 sanity 拒（IoU<0.15 或面积比离谱） | 17 | 1.2% |
| `found=false`（VLM 认为红框不是单容器） | 144 | 10.1% |
| `found=false` 但带了 xyxy / xyxy 非法 | 14 | 1.0% |
| 合计 | 1424 | 100% |

- v1 pilot 的 accepted 率 82.7%（206/249）、`found=false` 15.3%；v2 后 accepted 升到 87.7%、`found=false` 降到 10.1% —— 但 v2 的框**更小**，不是更好。
- `found=false` 当"丢弃该预测框"用（`replace_drop_nf`）也没用：.3874（TP 220，preds 1280），比 replace 还差 → 这些 found=false 的框里也有 TP，VLM 的"不是容器"判断不可靠，不能当 FP 过滤器。

## 3. 结果

### 3.1 主表（56 图全量，v2 全量 1424 框已精修）

| 方案 | AP50 | TP | preds | recall | GT cov@.5 | ΔAP |
|---|---:|---:|---:|---:|---:|---:|
| base | .4674 | 255 | 1424 | .5809 | .5809 | — |
| **replace** | **.3912** | **226** | 1424 | .5148 | .5148 | **−.0762** |
| replace_drop_nf | .3874 | 220 | 1280 | .5011 | .5011 | −.0800 |
| replace_tight_only | .3963 | 226 | 1424 | .5148 | .5148 | −.0711 |
| mean | .4382 | 240 | 1424 | .5467 | .5467 | −.0292 |
| w_new_0.7 | .4227 | 237 | 1424 | .5399 | .5399 | −.0447 |
| w_new_0.3 | .4544 | 247 | 1424 | .5626 | .5626 | −.0130 |
| replace_enlarge_only | .4594 | 253 | 1424 | .5763 | .5763 | −.0080 |
| gate_area_1.05 | .4600 | 254 | 1424 | .5786 | .5786 | −.0074 |
| replace_exp_2 | .4430 | 258 | 1424 | .5877 | .5877 | −.0244 |
| replace_exp_3 | .4382 | 262 | 1424 | .5991 | .5991 | −.0292 |
| mean_exp_2 | .4734 | 269 | 1424 | .6128 | .6128 | +.0060 |
| mean_exp_3 | .4879 | 280 | 1424 | .6378 | .6401 | +.0205 |
| envelope | .4688 | 260 | 1424 | .5923 | .5923 | +.0014 |
| envelope_exp_1 | .4743 | 267 | 1424 | .6082 | .6082 | +.0069 |
| **envelope_exp_2** | **.4891** | **278** | 1424 | .6333 | **.6355** | **+.0217** |
| envelope_exp_3 | .4530 | 268 | 1424 | .6128 | .6128 | −.0144 |
| base_exp_1（对照） | .4711 | 262 | 1424 | .5968 | .5968 | +.0037 |
| base_exp_2（对照） | .4769 | 269 | 1424 | .6150 | .6150 | +.0095 |
| base_exp_3（对照） | .4852 | 276 | 1424 | .6287 | .6310 | +.0178 |
| base_exp_4（对照） | .4502 | 267 | 1424 | .6085 | .6105 | −.0172 |

**读法**：`replace` 是题面主问法 → **−7.62pt**，明确负。`envelope_exp_2` / `mean_exp_3` 过 .4674，但它们的构成是 **"r844 的 +2~3px 外扩" + "VLM 框只外扩不收缩"**；对照 `base_exp_3` 单独就 .4852。**VLM 的净贡献 +0.39pt（信封）**，不显著。

### 3.2 子集（v2 全量；pilot7 = 7 图 94 GT；dense4 = 4 图 155 GT；clean52 = 52 图 284 GT；other49 = 49 图 345 GT）

| 方案 | pilot7 AP / TP | dense4 AP / TP | clean52 AP / TP | other49 AP / TP |
|---|---:|---:|---:|---:|
| base | .4467 / 54 | .0596 / 30 | .6954 / 225 | .4762 / 201 |
| replace | .3852 / 48 | .0459 / 29 | .5804 / 197 | .3943 / 178 |
| replace_exp_2 | .4524 / 55 | .0849 / 50 | .6231 / 208 | .4424 / 203 |
| replace_exp_3 | .3978 / 53 | .0702 / 51 | .6217 / 211 | .4529 / 209 |
| mean_exp_3 | .4555 / 56 | .0908 / 56 | .6872 / 224 | .4991 / 224 |
| **envelope_exp_2** | .4886 / 59 | **.0957 / 55** | **.6880 / 223** | .4924 / 219 |
| base_exp_2（对照） | .4579 / 56 | .0704 / 43 | .6943 / 226 | .4838 / 213 |
| base_exp_3（对照） | .4544 / 54 | .0771 / 51 | .6956 / 225 | .4940 / 222 |

- **dense4**：base .0596 → envelope_exp_2 **.0957**（+3.61pt，TP 30→55）；对照 base_exp_3 .0771（TP 51）。`commons_245` 从 2 TP 飙到 18（envelope_exp_2）/ 21（base_exp_3 / mean_exp_3），`commons_293` 16→20（env2）16→19（mean3），`commons_095` 8→13（env2）。**dense 的收益主要仍是外扩**（base_exp_3 已经 21/16 TP），VLM 包络只多拿 `commons_293` +4、`commons_095` +3（相对 base_exp_3），`commons_245` 反而 −3。
- **clean52**：base .6954 → replace **.5804**（−11.5pt）；envelope_exp_2 .6880（−0.76pt vs base，−0.76pt vs base_exp_3）。`risk_111` 12→8、`labshield_164_head` 24→18（replace）→24（base_exp_3）；VLM 对小/干净图的框基本都是"收太紧"。
- **pilot7**（事后挑变体用的集合）：base .4467 → envelope_exp_1 .4916（TP 59）为最优，envelope_exp_2 .4886（59）；全量上 envelope_exp_1 只有 .4743。<br>
  → 变体（envelope、+2px、mean）是在看过 pilot 之后挑的，**存在事后选择偏差**；全量 56 也早已是调参集 → 即便 +2.17pt 也不能当泛化收益。

### 3.3 逐框诊断（v2 全量 1424 框，accepted 1249）

| 指标 | v1（pilot 249） | v2（pilot 249） | **v2（全量 1424）** |
|---|---:|---:|---:|
| accepted | 206（82.7%） | 220（88.4%） | 1249（87.7%） |
| 最好 IoU 变好 >.02 | 32 | 50 | 208 |
| 最好 IoU 变差 >.02 | 60 | 44 | **267** |
| 平均最好 IoU Δ | −0.0130 | −0.0018 | **−0.0053**（中位 0） |
| best-IoU≥.5 的框数（前→后） | 55→48 | 55→51 | **260→249** |
| 框 IoU≥.5 翻转 | +6 / −13 | — | — |

- 逐框 `IoU_orig`（VLM 框回到原图后与原框的 IoU）平均 **0.76** / 中位 **0.83**；面积比多集中 0.8–1.2，但有 **57 框面积缩到 <0.5**、147 框 <0.7（accepted 1249 中）→ 正是切掉瓶颈的案例；另有 930/1249 框在至少一条边上伸出了原框（envelope 可用的部分）。
- **典型失败模式**（见 `croprefine_r845/diag_losses_wins.jpg`，红=原框，绿=VLM 框，蓝=GT）：
  - `commons_108` idx 7/10/11/16（白标瓶排）：VLM 框只框白标签，从 y≈145 收到 y≈166，IoU .80→.36；GT/原框含深色瓶颈；
  - `commons_141` idx 1：同（.548→.211）；`risk_164` idx 2：把瓶收成红色小盖（.524→.212）；`commons_095` idx 95：VLM 框收成 label 竖条（.507→.212）。
  - 成功案例（v1 里也有）：`commons_321` idx 19（.232→.787，红盖塑料瓶）、`commons_108` idx 21（.21→.685）、`commons_356` idx 17（.33→.594）—— VLM 能把"原框偏大偏歪"的框一次拉准，但这类只占少数（208 好 vs 267 坏）。
- **为何 v2 仍负**：提示改后"切瓶颈"少了，但 VLM 整体仍以"标签+瓶身"为物体，遇到暗/透明/糊的瓶颈就保守地缩；且它无法区分 GT 定义里的"含盖颈全高"。

### 3.4 bootstrap（图级 paired，B=2000，seed 845；见 `croprefine_r845/bootstrap_r845.json`）

| 对比 | AP 差均值 | 95% CI | p(>0) |
|---|---:|---|---:|
| base → replace | −.0779 | [−.1269, −.0397] | 0.000 |
| base → base_exp_3（对照） | +.0155 | [−.0244, +.0635] | 0.746 |
| base → envelope_exp_2 | +.0204 | [−.0168, +.0571] | 0.867 |
| base_exp_3 → envelope_exp_2 | +.0034 | [−.0180, +.0214] | 0.642 |
| base_exp_3 → mean_exp_3 | +.0021 | [−.0175, +.0186] | 0.609 |

- 只有 **replace 的负向是稳的**（CI 全在 0 以下）；所有正增益的 CI 都跨 0。crop-refine 相对纯外扩对照 **p(>0)=0.64 → 看不出净贡献**。

## 4. 判断

- **这是否能救"框不准"？不能。** 全源并集 IoU≥.1 99.8% / IoU≥.5 74.3% 的差，背后是预测框普遍偏小/偏松（r844 证明 +3px 就能 +1.78pt、TP +21），而不是"需要 VLM 重新看一眼物体来精修"：VLM 看到的和原检测器一样，它给的紧致框**更小**，把本来 IoU .5–.8 的框拉出阈值之外。
- **crop-refine 的正向用法只剩"包络"**：只用 VLM 伸出去的部分（`envelope`，+.0014 单用不显著），或 "envelope + 2px"（.4891）。但相对 r844 的 `post_expand_px=3`（.4852）只多 +0.39pt，不显著，且 clean52 −0.76pt；**不值得为此加 1424 次 VLM 调用**。
- **建议**：维持 r844 的结论（默认 `post_expand_px=0`；若特定场景吃外扩，用 +3px 或 k=1）；**crop-refine 不入主线、不再扩试**。若要继续这条线，应该换信息源/换问法（例如按边缘只调一条边、或让 VLM 只回答"上/下/左/右哪条边需要动"），而不是"给最紧致框"——但那是新实验，不是本轮的 crop-refine。
- **边界**：全部 in-sample；GT 是 Kimi AI 预标（dense4 的 GT 本身有审计问题：commons_245 39 GT 对 300 预测框、GT 质量差；dense4 的 +3.6pt 里有多少是"把框调大到接近 AI GT"无法与"真实框准"分离）；变体事后选择；56 已被调参用过 → **非盲测、非验收、不能写进验收结论**。

## 5. 复现入口 / 产物（都在 `reports/fusion/resident_optimizer/bbox_detect/croprefine_r845/`）

| 文件 | 说明 |
|---|---|
| `run_croprefine_r845.py` | 裁框→放大→画红框→调 VLM→映回→sanity→JSONL。`--pilot`（7 图 249 框）/ `--rest`（其余 49 图 1175 框）/ `--tags`/`--prompt-version {v1,v2}`/`--margin 0.70`/`--workers 8`；可断点续跑（按 sid,idx 跳过）。 |
| `eval_croprefine_r845.py` | 读 `refine_*.jsonl`，算 AP50/TP/覆盖 + 所有变体 + 子集 + 逐框诊断；输出 `eval_croprefine_r845_*.json`。`--tags pilot_v2,rest_v2 --out eval_croprefine_r845_full_v2.json`。 |
| `refine_probe.jsonl` / `refine_pilot.jsonl` | v1 探针 8 框 / v1 pilot 249 框。 |
| `refine_pilot_v2.jsonl` / `refine_rest_v2.jsonl` | **v2 全量 1424 框**（249 + 1175）；每行含 orig、crop、enlarged、raw 回复、mapped、coord_space、iou_orig、area_ratio、accepted、usage、dt。 |
| `eval_croprefine_r845_pilot.json` / `..._pilot_v2.json` / `..._full_v2.json` | 三份评估 JSON（全量在 `full_v2`）。 |
| `summary_r845.json` | 汇总数字（headline/subset/成本）。 |
| `bootstrap_r845.json` | bootstrap CI + 逐图 TP。 |
| `crops_sample/`（12 张）、`diag_losses_wins.jpg` | 12 张带红框的放大裁切样例；失败/成功案例对照图（红=原框，绿=VLM，蓝=GT）。 |
| `run_pilot.log` / `run_pilot_v2.log` / `run_rest_v2.log` / `eval_full_v2.log` | 运行与评估日志。 |

**一句话回 lead**：crop-refine 直接替换：AP .4674→.3912、TP 255→226、IoU≥.5 覆盖 58.1%→51.5%（v2 全量 1424 框，97.5 万 tokens / 1424 次 / 4.2min@8 并发，accepted 87.7%）；负向显著（CI −12.7~−4.0pt）。唯一正的"只外扩包络+2px" .4891/278/63.6% 仅比 r844 纯外扩 +3px 的 .4852/276/63.1% 多 +0.39pt（CI −1.8~+2.1），且 clean52 −0.76pt；**crop-refine 无独立价值，不建议接入；in-sample 探索，非验收**。

# r861 — prompt v4 / 整图 2× 放大 / 同 prompt 投票：56 张 bbox 提准最后一轮（负结果）

- 日期：2026-12-21（CST）· 执行：`bbox-prompt-v4-r861`
- 范围：只写 `reports/fusion/resident_optimizer/bbox_detect/promptv4_r861/` + 本报告。未 commit、未改默认/主线、未重启服务。
- **性质：全部是 56 张 in-sample 诊断/探索性数字，不是盲测、不是验收。** GT = `reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json` 的 439 个 container（Kimi AI 预标，非 gold、非人画）。

## 0. 结论（TL;DR）

| 变体（v4 prompt，单源） | resize | temp | **AP50** | **TP** | preds | clean52 AP/TP | dense4 AP/TP | 相对 .4852 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v4_orig` 单次 | 长边 ≤1024 | 0 | **.0771** | **81** | 791 | .1144 / 68 | .0039 / 13 | −40.81pt |
| `v4_up2x` 单次（放大） | 长边 `max(1024,min(2048,2L))` | 0 | **.0790** | **77** | 975 | .1200 / 70 | .0034 / 7 | −40.62pt |
| `v4_up2x_t03_1` | 同上 | 0.3 | .0859 | 88 | 642 | .1276 / 81 | .0086 / 7 | −39.93pt |
| `v4_up2x_t03_2` | 同上 | 0.3 | .0786 | 76 | 794 | .1139 / 64 | .0091 / 12 | −40.66pt |
| **`WBF3_up2x`（3 票 WBF，iou .55）** | 同上 | 0/0.3 | **.0988** | **126** | 1919 | .1559 / 107 | .0055 / 19 | −38.64pt |
| WBF3 + 外扩 3px（in-sample 最优外扩） | 同上 | — | .1209 | 170 | 1919 | — | — | −36.43pt |
| 基线 r837（v3+yoloWBF+owl+kimi） | — | — | .4674 | 255 | 1424 | .6954 / 225 | .0596 / 30 | — |
| **基线 + 外扩 3px（当前最佳 .4852）** | — | — | **.4852** | **276** | 1424 | .6956 / 225 | .0771 / 51 | 0 |
| v3_part 参考（**agent 多轮裁剪精修产物，非单次调用**） | ≤1024 | — | .3366 | 180 | 567 | .4794 / 157 | .0524 / 23 | −14.86pt |

**一句话：三个方向都没有超 `.4852`，连 `.4674` 也差 34.6–39.0pt；v4 prompt 本身是明显回退，放大只是噪声级波动，WBF 3 票是 v4 家族里最好的但仍只有 .0988（+.0198 AP / +49 TP vs 单次），不值得进融合。** 建议：**不采用** prompt v4 / 整图 2× / 这组 WBF；`.4852` 的默认结论不变（且它本身只在 dense4 上涨、不建议默认开）。

## 1. 冻结协议与运行

- Prompt：`prompt_v4.md` 代码块逐字；**sha256 `5c5333fd002a946b223af0ce7e4cd952088d210c803fd1b426eed5e02ade372c`**（2811 chars / 448 words）。写词前未跑过 v4、未用 GT 分数改词；只有 lead 四点要求（tight 外缘含瓶颈盖、小/远瓶也框、不多不漏、统一 JSON）+ v3 字段格式作设计输入。输出 schema 仅 `{"boxes":[{"label":"container","xyxy":[..],"confidence":0.9}]}`（无 desc/type，控输出长度）。
- 模型：`deepseek/deepseek-v4.1-flash` @ CommandCode `provider/v1/chat/completions`；`reasoning_effort="off"`、`temperature=0`（主）/`0.3`（投票）、`max_tokens=4096`（截断重试 6144）；返回 model 全部为 `deepseek/deepseek-v4.1-flash`。
- 图像：整图（不裁剪）`orig` = thumbnail ≤1024（与旧管线一致）；`up2x` = LANCZOS 放大到长边 `max(1024, min(2048, 2×L))`（L=原图长边；46/56 张原长边 <1024 按 2×，其中 <512 的 6 张抬到 1024；10 张 ≥1024 的到 2048）；JPEG q90；坐标按 `orig/sent` 线性映射回原图像素、clip 原图。
- 评测：与 r800/r844 同口径 `eval_lib.py`（class-agnostic container；conf 降序贪心匹配 IoU≥.5；all-point AP50；不设 conf 阈值）。已复现基线 `.4674`/TP255、外扩 +3 `.4852`/TP276、v3 `.3366`/TP180。
- 调用：**224 次成功调用**（4 个 tag 各 56 张；pilot12 计入、不重跑）+ 8 次截断/解析重试 = 232 attempts；全部 56/56 解析成功。tokens：prompt 274,391 / completion 70,014（合计 344.4k）。无 key 写入。
- 先 pilot12（按尺寸/GT 密度分层，不看 v4 结果：`risk_044, risk_068, commons_072, commons_245, commons_099, commons_108, commons_335, risk_111, commons_293, extkimi_010, epaextra_011, labshield_164_head`）：pilot 上已是负信号（见 §3.1），但按 lead「56 张跑一遍」仍跑完全量。

## 2. 三个方向各自怎么读

### 2.1 prompt v4 本身：**明显回退**
- `v4_orig` .0771 / TP81 / 791 preds（vs 基线 .4674 / 255 / 1424；v3 参考 .3366 / 180 / 567）。clean52 .1144 / 68，dense4 .0039 / 13：**不是只输在 dense4**，52 clean 也崩。
- 即使扫外扩 e=0..5 取最好：v4_orig 最高 .0818（e1）；v4_up2x 最高 .0869（e4）。**都远低于 .4852**。
- 机制（见 §4）：v4 的词把「小瓶/远处瓶也框 + 不要漏 + 扫背景」拉满后，模型在密集货架/层板上产生**成排/成格的重复空框**，且框的位置整体漂移（不是简单偏松偏紧，外扩救不回）。

### 2.2 整图放大（`up2x`）：**无稳定增益，救不回 v4**
- 全 56：.0771→.0790（**+.0019 AP**），TP 81→77（**−4**），preds 791→975；clean52 .1144→.1200（+.0056）；dense4 更差（.0039→.0034）。
- pilot12：.0324→.0692（+.0368）看起来「有信号」，但全量只剩 +.0019，且 TP 反降 → **pilot 的小样本波动，不可当结论**。
- 逐图大起大落：`commons_108` 0/20→11/20、`labshield_164_head` 1/25→8/25、`commons_345` 4/11→9/11；反向 `epa_chemicals_above_utensils` 12/14→1/14、`commons_115` 4/6→0/6、`commons_321` 3/10→1/10、`risk_111` 3/21→0/21、`epa_mercury_jars` 0/8→0/8（v3 是 7/8）。放大后把有些图的框「放大到层板边缘/下移」（见 §4 图例）。
- 结论：**整图 2× 在 v4 prompt 下不是可靠杠杆**；没有「放大就变好」的一致方向。

### 2.3 同 prompt 多次采样 WBF：**家族内最好，但仍远不可用**
- 在单次最优的 `up2x` 上补 temp0.3 ×2（`v4_up2x_t03_1/2`），与 temp0 那票做标准 WBF（IoU 聚类 .55、score 加权坐标、fused conf=mean×min(n,count)/n）；`WBF3_up2x` **.0988 / TP126 / 1919 preds**（clean52 .1559/107；dense4 .0055/19）。
- vs 单次 `v4_up2x`：+.0198 AP / +49 TP（配对 bootstrap Δ=+.0249，95%CI [−.0069,+.0858]，不显著）；vs 基线 .4674 仍 −.3686（CI 全 <0，p(Δ>0)=0）。
- 敏感性：IoU 阈值 .45/.50/.55/.60/.65 → AP .0930/.0970/.0988/.0991/.0999（TP 119/123/126/130/130）；外扩 e0..5 → .0988/.1087/.1155/.1209/.1135/.0896。**最好也不过 .1209 / TP170**。
- 直接拼接 3 票（不融合）更差：.0697 / TP136 / 2411 preds。说明 WBF 的「共识提权」确实有用，但失真框太多、基数太差。
- 结论：**投票有正向作用，但远不够翻盘**（3 票只把 AP 从 .079 拉到 .099，离 .4852 差 38.6pt）。

## 3. 细分数字与对照

### 3.1 pilot12（202 GT）先行信号
| | baseline | v3 | v4_orig | v4_up2x |
|---|---:|---:|---:|---:|
| AP50 / TP | .2820 / 84 | .2427 / 64 | .0324 / 24 | .0692 / 31 |
pilot12 被 dense 图主导（commons_293 81 + commons_245 39 + labshield_164_head 25 + risk_111 21 + commons_108 20 = 186/202 GT），但 v4 的崩坏是全量的，不是选样造成。

### 3.2 dense4 vs clean52（e0，未外扩）
| | 全 56 AP / TP | clean52 AP / TP | dense4 AP / TP |
|---|---|---|---|
| 基线 r837 | .4674 / 255 | .6954 / 225 | .0596 / 30 |
| 基线 +3px | .4852 / 276 | .6956 / 225 | .0771 / 51 |
| v3 参考 | .3366 / 180 | .4794 / 157 | .0524 / 23 |
| v4_orig | .0771 / 81 | .1144 / 68 | .0039 / 13 |
| v4_up2x | .0790 / 77 | .1200 / 70 | .0034 / 7 |
| WBF3_up2x | .0988 / 126 | .1559 / 107 | .0055 / 19 |
- clean52（去掉已知 GT 审计问题图 commons_293/245/095/risk_164）上 v4 家族仍只有 .11–.16，**远低于基线 .6954**。
- dense4：v4 在 commons_245（248/168 框 vs GT39）、commons_293（130/134 框 vs GT81）、commons_356（up2x 174 框 vs GT10）等产生成百上千个真瓶/空框，GT 远不完整 → AP 只有 .003–.009。**dense4 既有 GT 不完整问题，也有 v4 自身格子幻觉；两者叠加。**

### 3.3 配对 bootstrap（图级，B=2000，seed=861）
| 对比 | ΔAP | 95% CI | p(Δ>0) |
|---|---:|---|---:|
| v4_orig vs 基线 e0 | −.4027 | [−.611,−.220] | 0 |
| v4_up2x vs 基线 e0 | −.3986 | [−.599,−.230] | 0 |
| WBF3_up2x vs 基线 e0 | −.3737 | [−.563,−.221] | 0 |
| WBF3_up2x+e3 vs 基线 e0 | −.3529 | [−.549,−.195] | 0 |
| v3 参考 vs 基线 e0 | −.1392 | [−.240,−.063] | 0 |
| WBF3_up2x vs v4_up2x | +.0249 | [−.0069,+.0858] | .886 |
| WBF3_up2x+e3 vs v4_up2x | +.0456 | [+.0035,+.1177] | .991 |
（bootstrap 均值与全样本点估计略有差异：baseline e0 均值 .4827 vs 点 .4674；结论不变。未校正「在 56 上选最优外扩/阈值」的选择偏差。）

### 3.4 边际价值 / oracle（是否值得进融合）
- 任意预测命中（IoU≥.5，不要求一一匹配）的 GT 覆盖：基线 255、v3 180、v4_orig 81、v4_up2x 78、t03_1 88、WBF3 126；`v4_up2x ∪ v3` = 199，`v4_up2x ∪ 基线` = 263（**只比基线多 8 个 GT**）。
- 用贪心 TP 集合看「基线 255 TP 之外的新增」：v4_orig 16、v4_up2x 8、t03_1 8、t03_2 16、**WBF3 21**；「v3 180 TP 之外的新增」：v4_orig 27、v4_up2x 19、t03_1 26、t03_2 27、WBF3 43。
- 但 top-K 精度很差（WBF3 top20 14/20、top100 30/100、top400 87/400）；WBF3 新增的 21 个 GT 里只有 7 个落在其 top400。**为了 +21 GT 的 oracle 边际（且要再调融合权重）引入 1919 个低精框，不划算；不建议再在 56 上搜权重。**

## 4. 失败机制（证据）

1. **成排/成格重复幻觉（主因）**：v4 的「小瓶/远处瓶也要框、不要漏、扫背景/边缘」把模型推成「按货架行枚举」。
   - `commons_245`（老药房货架，GT 只标 39 个）：v4_orig **248 框**（6 TP），v4_up2x **168 框**（0 TP）；框以约 15px 间距排成一行行，大量落在真瓶之外/层板空白。
   - `commons_356`（GT 10）：v4_up2x **174 框**（0 TP），右下层架整块被画成 ≈10×10 的空格。
   - `labshield_164_head`（GT 25）：v4_orig 27 框里约 14 个是沿画面底边的等距空框（1 TP）；up2x 82 框（8 TP）。
   - `commons_293`（GT 81）：v4_orig 130 / up2x 134，TP 7 / 5。
   图：`promptv4_r861/ov_commons_356_v4up2x.jpg`、`ov_commons_245_v4orig.jpg`、`ov_labshield_164_head_v4orig.jpg`、`ov_commons_108_v4orig.jpg`（v4 的框相对 GT 右移/缩水 + 右侧凭空 4 框）。
2. **2× 放大后定位漂移，非单调**：`epa_chemicals_above_utensils` v4_orig 12/14（框基本贴瓶）→ up2x 1/14（框掉到层板下沿/瓶与瓶间，见 `ov_epa_chemicals_v4orig.jpg` vs `ov_epa_chemicals_v4up2x.jpg`）；`commons_115` 4/6→0/6；`epa_mercury_jars` 0/8（v3 7/8）。反向 `commons_108` 0/20→11/20。放大让某些小瓶可辨，但同时放大模型的位置偏差与格子幻觉。
3. **GT 不完整放大了过框惩罚**：dense 图上 v4 框到的很多是真实瓶（GT 未逐瓶标），但 AP 只认 439 个 GT；本 GT 下过框就是 FP。因此即便 prompt 让「小瓶也框」在真实语义上不全是错，在这套评测口径下也只会掉分。
4. 为什么 v3 参考 .3366 不能当「单次 prompt 基线」：`v3_part*.json` 是前一晚 429 中断后由 agent 用局部 crop、逐图手工补写/合并（`D:\XHHinfo\tmp\v3b\*` 可见大量 crop 与手写 item json），不是一次调用输出；与 v4 的严格单次不可直接比。单次 DS 的可用参照是 tile56 的 tile-only .1773；v4 .077–.099 仍明显低于它。

## 5. 判读与建议

- **不采用**：v4 prompt / 整图 2× / 这组 WBF 都不进默认、不进融合；`.4852`（opt-in 外扩 +3）与 `post_expand_px=0` 的默认现状不变。
- **本轮否掉的三个假设**：①「把 tight/小远瓶/不漏写得更狠」→ 单次 V4.1 flash 反而崩（格子幻觉 + 漂移）；②「整图 2×」→ 只有 +.0019（TP −4），逐图方向不一致，不能救 v4；③「温度 0.3 多票 WBF」→ 家族内 +.0198（.079→.099）确实有用，但离 .4852 差 36–39pt，性价比为负。
- 唯一可留档的边际线索：WBF3 对基线有 21 个新 GT 的 oracle 边际（top400 内 7 个），如以后有独立 GT 且愿意做融合侧权重研究可再看；**但明确不建议在 56 上继续搜**。
- **若还想救单次 VLM**：失败不在「tight 写不够」，而在「召回口号 → 过度枚举」。需要的是**反方向**的 prompt（宁可少框、每个框要能指出边界；禁止成排补框；不把货架当网格），且应先在新样本/无 GT 的图上验证，而不是继续在 56 上改词。本轮按「先写死再看分」不动词，故未试。
- 56 上 oracle 上限、GT 审计问题仍在；要过 80 需可信 GT + dense 口径，不是这轮 prompt/放大/投票能解决。

## 6. 局限与预注册偏差（如实）

- **预注册偏差 1**：`prereg_r861.md` 写「pilot 明确崩坏则不做投票」；pilot12 已明显负（.032/.069 vs v3 .243）。为补全 lead 要的三项数字（v4/放大/投票各 AP50+TP），全量后仍补了投票 2×56 次（低成本），并明确标为 v4 家族内探索。
- **预注册偏差 2**：投票的 resize 模式是在看完全量单次结果后定为 `up2x`（.0790 > .0771）——按「单次最优模式」规则，不算 prompt 选型。
- 外扩 e、WBF IoU 阈值的「最优值」都是同一 56 上的 in-sample 选择，仅作敏感性/上界参考，不能当新默认。
- GT 为 Kimi AI 预标（非用户确认）；56 已被多轮调参用过；v3 参考为 agent 精修产物；因此**所有数字只叫诊断，不是盲测、不是验收**。
- 5 张 GT=0 的图并不一定真无容器（GT 口径）；v4 在其上的输出（如 commons_356 之外）也按 FP 计。

## 7. 产物与复现

目录 `reports/fusion/resident_optimizer/bbox_detect/promptv4_r861/`：
- `prompt_v4.md`（冻结 prompt，sha256 见上）、`prereg_r861.md`、`run_v4_r861.py`（调用/重试/映射/增量）、`eval_lib.py`、`eval_v4_r861.py`、`eval_v4_r861.json/.log`、`summary_v4_r861.json`、`wbf.py`、`bootstrap_v4_r861.py/.json/.log`、`analyze_failure.py/.log`、`incremental_value.py/.log`。
- 预测：`preds_v4_orig.json`、`preds_v4_up2x.json`、`preds_v4_up2x_t03_1.json`、`preds_v4_up2x_t03_2.json`；原始响应 `raw_v4_*.jsonl`（含 usage/finish，无 key）；运行日志 `run_v4_*_*.log`。
- 图：`ov_*.jpg`（GT 绿、预测红/橙：v3 蓝）。
- 复现：`.venv\Scripts\python.exe reports\fusion\resident_optimizer\bbox_detect\promptv4_r861\eval_v4_r861.py`（读四个 `preds_*.json`）；`bootstrap_v4_r861.py`；`analyze_failure.py`。

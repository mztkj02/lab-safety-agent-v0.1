# r865 · DeepSeek latest vs fast — 56 图容器 bbox 横评（统一 prompt）

- **日期**：2026-12-21（UTC 05:18:37–05:19:32；Asia/Shanghai 13:18–13:19）
- **模型**：`deepseek/deepseek-v4.1-flash`（latest） vs `deepseek/deepseek-v4.1-flash-fast`（fast），CommandCode 直连
- **任务**：`reports/fusion/vlm_bench_r865/PROTOCOL.md` §1 统一 prompt 逐字、56 张、439 container GT；AP50 同 `expand56_fusion_r817.py`
- **一句话**：**latest AP50 0.1628（TP 102/439，preds 493）；fast AP50 0.1712（TP 114/439，preds 722）**。fast 多 12 个 TP 但多 229 个框，AP50 差 +0.0084（配对 bootstrap 95% CI −0.0561…+0.0901，分不开）。56/56 可评分（完整 JSON 52/56、51/56；截断框已 salvage）；0 次 429；56 张总成本（list off-peak）≈ $0.0224 / $0.0231。
- **边界（必须与数字一起引用）**：**56 张已被前序多轮调参（in-sample / 回溯），不是 holdout；GT = merged_boxes_r786 的 439 个 container 是 AI 预标（非人工确认、非验收金标）→ 全部数字仅诊断/探索，不是验收，不做生产结论。**

---

## 1. 结果总表

### 1.1 精度（统一 prompt，56 张，单次调用，temperature 0）

| 指标 | latest `…-flash` | fast `…-flash-fast` | Δ（fast−latest） |
|---|---:|---:|---:|
| **AP50**（all 56） | **0.1628** | **0.1712** | +0.0084 |
| **TP / 439** | **102 / 439** | **114 / 439** | +12 |
| recall（TP/439） | 0.2323 | 0.2597 | +0.0274 |
| preds（计入评分的图内框） | 493 | 722 | +229 |
| precision@full（TP/preds） | 0.2069 | 0.1579 | −0.0490 |
| 平均框数 / 图 | 8.80 | 12.89 | +4.09 |
| 有 ≥1 框的图 | 43 / 56 | 44 / 56 | +1 |

- AP50 口径：class-agnostic container；全部预测按 conf 降序；每图贪心匹配最佳未匹配 GT（IoU≥0.5）；all-point 插值 AP（与 `expand56_fusion_r817.py::ap50` 一致）。
- **评测器自检**：用同一 `ap50()` 复算旧 v3 容器预测 `vlm_bbox_expand56_r800/v3_part*.json`，得 **AP50 0.3366 / TP 180 / preds 567**，与 r800 公开分数完全一致（见 `eval_summary_r865.json.self_check_v3`）。
- 配对图像级 bootstrap（B=500，seed 865，预计算 TP flags 近似）：fast−latest = **+0.0132，95% CI [−0.0561, +0.0901]，P(Δ>0)=0.646** → 这 56 张上统计分不开，不能声称 fast 更强/更弱。单模型 95% CI：latest [0.0738, 0.2836]，fast [0.0916, 0.3046]。56 张方差很大。

### 1.2 运行 / 解析 / 成本

| 指标 | latest | fast |
|---|---:|---:|
| HTTP 200 / call_ok | 56 / 56 | 56 / 56 |
| **可评分解析率**（完整 JSON 或截断框物件 salvage） | **56/56 = 100%** | **56/56 = 100%** |
| 完整 JSON 解析率（`parse_complete`） | 52/56 = 92.86% | 51/56 = 91.07% |
| finish_reason：stop / length | 52 / 4 | 51 / 5 |
| 截断后 salvage 成功 | 4 | 5 |
| **429 次数** | **0** | **0** |
| HTTP tries / generations / 重试 | 56 / 56 / 0 | 56 / 56 / 0 |
| reasoning_effort | `off` 56/56（`low` fallback 0 次） | `off` 56/56（`low` fallback 0 次） |
| **墙钟**（56 张，workers=8） | **32.47 s** | **22.63 s** |
| 单图延迟 mean / p50 / p95 / max | 4.03 / 2.21 / 17.68 / 18.70 s | 2.99 / 2.08 / 9.03 / 9.68 s |
| prompt tokens（含 cached 1024） | 25,882 | 25,882 |
| completion tokens | 31,144 | 32,950 |
| total tokens | **57,026** | **58,832** |
| 平均 tokens / 图（prompt / completion / total） | 462.2 / 556.1 / 1018.3 | 462.2 / 588.4 / 1050.6 |
| 成本 — **list off-peak**（USD，56 张） | **$0.022418** | **$0.023109** |
| 成本 — MOAT member off-peak（USD，56 张） | $0.008967 | $0.023109 |
| list off-peak 每图成本 | $0.000400 | $0.000413 |
| 峰值价等价（list / member） | $0.044836 / $0.017933 | $0.046207 / $0.046207 |

- 运行时段：latest 05:18:37–05:19:09 UTC，fast 05:19:09–05:19:32 UTC（周一，**off-peak**：peak = 01–04 & 06–10 UTC Mon–Fri）。`429=0`，无退避等待，墙钟即纯推理+排队。
- **成本是估算不是账单**：API `usage` 只返回 tokens，不返回 cost。按 2026-12-21 从 CommandCode 模型页读到的公开价快照计算（USD / 1M tokens）：latest list off-peak in $0.15 / out $0.60 / cache read $0.003；MOAT member off-peak in $0.06 / out $0.24 / cache read $0.0012；fast member=list today：in $0.16 / out $0.58 / cache read $0.02。公式 `fresh_in×in + cached×cache_read + completion×out`，cached=1024（usage 自带）。未含 MOAT 年费、网关或其它固定成本；价格时变，以账单为准。
- 合计（两模型）：list off-peak **$0.045527**；MOAT member off-peak **$0.032076**。

### 1.3 敏感性 & 分桶

| 口径 | latest | fast |
|---|---:|---:|
| 主口径：截断框 salvage 计入 | AP 0.1628 / TP 102 / preds 493 | AP 0.1712 / TP 114 / preds 722 |
| **严格口径**：截断(length) 记解析失败、该图 0 框 | **AP 0.1588 / TP 96 / preds 400**（P .2400 / R .2187） | **AP 0.1764 / TP 111 / preds 351**（P .3162 / R .2528） |
| 字面口径：截断只取首个平衡 `{…}`（仅首框） | AP 0.1587 / TP 96 / preds 404（P .2376 / R .2187） | AP 0.1761 / TP 111 / preds 356（P .3118 / R .2528） |
| clean52（去掉 dense4，284 GT） | AP 0.2511 / TP 100 / preds 295 / P .3390 / R .3521 | AP 0.2724 / TP 111 / preds 362 / P .3066 / R .3908 |
| dense4（155 GT，35% 的 GT） | AP **0.0003** / TP 2 / preds 198 | AP **0.0003** / TP 3 / preds 360 |

- `dense4 = {commons_293, commons_245, commons_095, risk_164}`，沿用 `promptv4_r861/eval_v4_r861.py` 的定义。**4 张密集货架图占 155/439 GT，却几乎贡献 0 AP**（latest 2 TP，fast 3 TP）——这是总分低的主因。
- 严格 / 字面口径下 fast 反而略高（0.1764 vs 0.1588；0.1761 vs 0.1587）：salvage 的截断框给 fast 增加了很多 FP（fast 的 5 张截断图 salvage 后多 371 个框，只多 3 个 TP）。**三种口径下 fast 的 AP 都略高于 latest，但差距都在 bootstrap 噪声内**；结论不依赖 salvage 选择。
- 三种口径都完整保存在 `eval_{latest,fast}.json`：`metrics`（主）/ `metrics_strict_truncated_as_fail` / `metrics_literal_first_balanced_only`。
- 参考（**不同 prompt / 不同设置，仅参考，不可直接比较**）：旧 v3 prompt 56 张 = 0.3366（r800 口径为 4 passes / agent-curated multi-crop，**不是单次调用基线**）；同 56 张单次调的 v4 prompt（r861）= 0.0771（clean52 0.1144 / dense4 0.0039）。本轮统一 prompt 单次调用 latest 0.1628 / fast 0.1712。

---

## 2. 协议与执行（冻结细节）

- **统一 prompt 逐字取自 PROTOCOL.md §1**（348 chars，sha256 `f19fe5c35e3f9f6f28410b4834d82e6fffc2a75a849f049e4e11cbc7d085a29e`；与 kimi / gemini 队友的 bbox prompt 同哈希），落盘 `prompt_r865.txt`；未按图改字、未追加图像尺寸。
- **图**：`merged_boxes_r786.json` 的 `items[].image`（56 张）；仅当长边 >1024 时等比缩到 1024（LANCZOS，7 张：`extkimi_009` 1280×906→1024×725、`epa_mercury_jars_above_sink` 1280×960→1024×768、`labshield_164_head` 1280×720→1024×576、`epaextra_011` 3024×4032→768×1024、`epa_big_piney_mercury_spill` 1280×960→1024×768、`labshield_082_head` 1280×720→1024×576、`labshield_055_head` 1280×720→1024×576）；RGB JPEG q85 → `data:image/jpeg;base64,…` data URI；每行记录 `sent_sha256/sent_bytes/sent_w/sent_h`（两模型发送字节逐图一致，最小 9,887 B / 最大 255,291 B）。
- **调用**：`POST https://api.commandcode.ai/provider/v1/chat/completions`，`Authorization: Bearer $COMMANDCODE_API_KEY`（User 环境变量，不落日志），Chrome/131 浏览器 UA；`temperature=0`、`max_tokens=4096`（仅当 `finish_reason=length` 且解析失败才升 8192 重试，本轮未触发）、`reasoning_effort="off"`（both 56/56 出 content；`low` fallback 未用）。返回 `model` 与请求一致 56/56。
- **并发**：`workers=8`；429 指数退避（3,6,12,24,48,90 s，尊重 Retry-After）+ 全局限流闸；5xx/网络错误短退避；4xx 不重试。**本轮 0 次 429、0 次重试、0 次 generation 重试**。
- **顺序**：latest 先跑完，再 fast；单次调用（非 4-pass、非多 crop、非 WBF）。
- **脚本**：`run_ds_bench_r865.py`（调用+解析+映射+断点续跑）、`eval_ds_bench_r865.py`（AP50+统计）、`coord_diagnostics_r865.py`（坐标备择假设诊断）、`make_overlays_r865.py`（目检 overlay）。

---

## 3. 两个关键发现（不按字面约定，已透明处理）

### 3.1 坐标不是“图像像素”，而是 0–1000 归一化（两模型一致）

统一 prompt 写的是「xyxy 用图像像素坐标（左上原点）」，且**没给图像宽高**。两个模型实际都按 **0–1000 相对坐标**回答（Qwen 风格）：
- 探针 `risk_044`（500×667）：latest `[280,170,690,780]` → 按 /1000×W,H 映回 `[140,113,345,520]`，GT `[143,115,347,521]`；fast 映回 `[142.5,113,345,520]`。若按“像素”解释则 x=690>图宽 500，物理上不成立。
- 探针 `epa_mercury_jars_above_sink`（1280×960→1024×768）：latest `[845,170,1000,460]` → `[1082,163,1280,442]`，GT `[1080,164,1280,447]`。
- **诊断（`coord_diagnostics_r865.json`）**：若误按 sent 像素解释，全量 TP 只有 10（latest）/ 11（fast），按 0–1000 解释是 102 / 114；没有任何一张图在像素解释下比 0–1000 高 >0.05 AP。同理，轴序 yxyx 假设只有 1 / 6 TP（无单图改善 >0.05）→ **DS 是稳定 xyxy 轴序，无逐图换轴**（与 gemini 队友报告的逐图 yxyx/xyxy 摇摆不同）。
- **映射（冻结）**：`x/1000*orig_w, y/1000*orig_h`；若一条响应全部坐标 ≤1 则按 0–1 归一化（仅 `risk_104` 的全零框，落图后为零面积被丢弃，两种解释无差）。
- 目检（GT 绿 / latest 红 / fast 蓝）：`epa_chemicals_above_utensils`（13 个红/蓝框几乎全部贴合绿框；13–14 GT）、`commons_108`（框与成排瓶贴合）→ `overlays/`。**映射正确性有数值+目检双重证据**；承认：约定是从 2 张探针图 + 全量诊断确定的，不是协议原文。

### 3.2 密集货架：重复网格退化 → 坐标溢出 >1000 + 截断

两模型在密集图上都会“逐行逐瓶”无限枚举到框坐标飞出图外（如 x 到 5000、y 到 3900），部分跑到 `max_tokens=4096` 截断（`finish_reason=length`）。处理规则（对两模型完全一致）：
1. **溢出仍按 0–1000 解释**（因为同一响应的前段坐标就是 0–1000），映回原图后把越界框 clamp 到图内、零面积丢弃；`coord_mode=norm1000_overflow`。完整框物件 → 图内有效框：latest 1311→493（丢 818），fast 1423→722（丢 701）。
2. **截断 JSON**：外层不平衡，但 `"boxes":[...]` 里有很多**完整的 {…} 框物件**——逐个平衡括号取出（`parse_mode=salvage_truncated_boxes_array`，`parse_ok=true` 但 `parse_complete=false`）；尾部残缺对象丢弃。**主口径把 salvage 框计入**；另给「严格口径：截断图记 0 框」和「字面口径：只取首个平衡 `{…}`（=首框）」做敏感性（见 §1.3）——三种口径结论一致。

| latest 异常图 | finish | 完整框物件 | 图内保留 | completion tok | 延迟 | 原始最大坐标 |
|---|---:|---:|---:|---:|---:|---|
| commons_245 | length | 173 | 31 | 4096 | 18.7 s | x=5260,y=150 |
| commons_108 | stop | 134 | 20 | 3183 | 15.2 s | x=5000,y=240 |
| commons_321 | length | 172 | 22 | 4096 | 18.6 s | x=5510,y=900 |
| commons_356 | length | 164 | 14 | 4096 | 18.3 s | x=8500,y=750 |
| risk_111 | stop | 88 | 8 | 2103 | 10.6 s | x=5000,y=150 |
| commons_095 | stop | 79 | 39 | 1825 | 8.8 s | x=2000,y=610 |
| risk_164 | length | 167 | 26 | 4096 | 17.5 s | x=3830,y=3900 |

| fast 异常图 | finish | 完整框物件 | 图内保留 | completion tok | 延迟 | 原始最大坐标 |
|---|---:|---:|---:|---:|---:|---|
| commons_245 | length | 186 | 186 | 4096 | 9.5 s | x=914,y=430（未溢出，整屏网格） |
| commons_100 | length | 171 | 11 | 4096 | 9.7 s | x=7410,y=607 |
| commons_141 | stop | 139 | 46 | 3250 | 7.2 s | x=2400,y=840 |
| commons_356 | stop | 104 | 16 | 2574 | 9.1 s | x=5000,y=700 |
| commons_293 | length | 179 | 114 | 4096 | 9.0 s | x=400,y=1540 |
| commons_095 | length | 174 | 48 | 4096 | 8.9 s | x=3520,y=610 |
| risk_164 | length | 180 | 12 | 4096 | 8.7 s | x=4110,y=700 |

- 这些长尾主导延迟与 tokens：latest p95 17.7 s、completion 31k 中约 16k 来自 4 张 length；fast p95 9.0 s。**不能把本轮平均延迟当作正常吞吐**（正常图 p50 约 2.1–2.2 s）。
- 目检 `overlays/overlay_commons_245_latest_vs_fast.jpg`：latest 红框是左上几行等距网格+跑到画外；fast 蓝框是覆盖货架的多行网格（186 框）——只有 2–3 个 IoU≥0.5。**这是退化枚举，不是可靠定位**。
- 这不是“解析失败”：`parse_ok`（可评分）56/56；**完整 JSON 解析率 latest 52/56、fast 51/56**。二者都如实单列。

---

## 4. 误差画像（诊断，供 lead 写总表时引用）

- **TP 集中**：latest 命中较好的图：`epa_chemicals_above_utensils` 13/14、`labshield_164_head` 13/25、`risk_057` 15/40、`epa_big_piney_mercury_spill` 6/7、`epa_mercury_jars_above_sink` 5/8、`risk_068` 4/4；`risk_044/052/066/commons_072/labshield_082_head` 各 1/1。fast：`epa_chemicals_above_utensils` 13/14、`commons_108` 12/20、`labshield_164_head` 11/25、`risk_057` 10/40、`risk_111` 7/21、`commons_245` 2/39。
- **FP 结构**：latest FP=391（GT=0 的 14 张图上 14 个 FP、5 张图；其余 377 个在 GT>0 图）；fast FP=608（GT=0 图 14 个、5 张图；其余 594）。最大 FP 来源：latest `commons_293` 102 个全 FP、`commons_095` 37、`commons_245` 31、`commons_141` 31、`risk_164` 26；fast `commons_245` 184、`commons_293` 114、`commons_095` 47、`commons_141` 44、`risk_057` 37。
- **漏检**：0 预测但 GT>0 的图：latest 4 张（`commons_093` 1、`commons_099` 5、`commons_355` 5、`risk_104` 8 → 漏 19 GT）；fast 3 张（`commons_093` 1、`commons_355` 5、`risk_104` 8 → 漏 14 GT）。`risk_104` 两模型都给了全零框 `[0,0,0,0]`（confidence 0.0 / 0.1）→ 视为无框；GT 8。
- **空图**：14/56 张 GT=0；两模型都在其中 9 张上空预测（对），另 5 张仍给 FP（各 14 个：`risk_136` 5、`extkimi_004` 3、`extkimi_009` 2、`extkimi_010` 2、`epaextra_002` 2）。详见 `eval_*.json.per_image`。
- **一句话画像**：稀疏/单排图可用（clean52 AP 0.25–0.27、TP 100–111），密集货架图基本崩（dense4 AP 0.0003，占 GT 35%）——主瓶颈是密集逐瓶计数/网格幻觉，不是坐标约定。

---

## 5. 局限（必须与数字一起引用）

1. **in-sample / 回溯**：56 张已被前序多轮（r786 以来）调参/选法使用，不是独立 holdout；任何“最优”都不具泛化证据。
2. **GT 是 AI 预标**：`merged_boxes_r786` 439 container 由 AI 标注（非人工确认、非人画金标、未用户确认）；不构成验收/金标。**不是验收**。
3. **单次、temperature 0**：每模型每图 1 次调用；未估重复采样方差；不测 4-pass / 多 crop / 融合 / WBF。
4. **坐标约定是推断的**：协议 prompt 说“像素坐标”，两模型实际用 0–1000；映射与溢出/salvage 规则是我们在看到原始响应后定的（对两模型对称）。已给严格口径敏感性 + 备择假设诊断；如改这些规则，AP 会变（尤其 dense4/总分）。
5. **成本是估算**：按公开价快照（2026-12-21, off-peak）算，不含会员年费/网关；不是账单。**tokens 是 usage 实测**（含截断）；未含失败重试（本轮 0）。
6. **延迟**：workers=8 的单轮墙钟，受长尾截断图主导；网络/服务端波动未重复测。
7. 只测 **container bbox**（任务 A），不测风险盲评（任务 B）或其它能力。
8. agent 互证：同 prompt 下 gemini / qwen 队友也报告 0–1000 归一化坐标（非 DS 特有）；旧 v3 0.3366 是不同 prompt/多 pass，**不可直接比较**。

---

## 6. 产物与复现

全部在 `reports/fusion/vlm_bench_r865/ds/`：

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本报告 |
| `prompt_r865.txt` | 统一 prompt 逐字（sha256 `f19fe5c3…`） |
| `preds_latest.json` / `preds_fast.json` | 56 图原始图坐标 `xyxy`（+type/confidence，坐标已映回原图；含 parse/coord 元数据） |
| `eval_latest.json` / `eval_fast.json` | 每模型：metrics、strict 敏感性、clean52/dense4 分桶、run 统计、tokens、cost、bootstrap、per_image |
| `eval_summary_r865.json` | 两模型汇总 + 配对 bootstrap + delta + 评测器自检 |
| `coord_diagnostics_r865.json` | 坐标备择假设（像素 / 轴交换）诊断 |
| `raw/{latest,fast}_raw.jsonl` | 每图一行：原始 content、usage_events、attempts、n_429、parse/coord 记录、boxes |
| `run_meta_{latest,fast}.json`, `run_{latest,fast}.log` | 墙钟/计数/日志 |
| `overlays/*.jpg` | GT 绿 / latest 红 / fast 蓝 目检图（5 张） |
| `probe/`, `probe_api_r865.py` | 2 图 × 2 模型 API/坐标约定探针（原始响应） |
| `run_ds_bench_r865.py` | 调用/解析/映射/断点续跑/remap；`--remap` 可离线重解析 raw |
| `eval_ds_bench_r865.py` | AP50+统计+自检；`coord_diagnostics_r865.py`；`make_overlays_r865.py` |

复现：
```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
python -X utf8 reports\fusion\vlm_bench_r865\ds\run_ds_bench_r865.py --alias all --workers 8   # 56×2 调用（约 1 min）
python -X utf8 reports\fusion\vlm_bench_r865\ds\run_ds_bench_r865.py --alias all --remap         # 离线重解析/重映射（可选，无需联网）
python -X utf8 reports\fusion\vlm_bench_r865\ds\eval_ds_bench_r865.py                           # -> eval_*.json / eval_summary_r865.json
python -X utf8 reports\fusion\vlm_bench_r865\ds\coord_diagnostics_r865.py
python -X utf8 reports\fusion\vlm_bench_r865\ds\make_overlays_r865.py
```

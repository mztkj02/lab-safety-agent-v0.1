# 国产/小模型适配提示词 A/B（r867）——短而硬的 schema 能救回 GLM-4V-Flash / qwen2.5vl:3b 吗？

- 日期：2026-12-21（Asia/Shanghai）；任务：`domestic-prompt-adapters-r867`
- 目录：`reports/fusion/vlm_bench_r865/adapters/`（prompts、runner、原始响应、评分、汇总）；未 commit、未改默认配置/源码
- 口径：r785（risk，71 张）/ merged_boxes_r786（bbox，56 张）**in-sample 回溯**，GT 为历史 holdout / AI 预标；**不是验收**
- 一句话：**短 schema 治好了"格式/截断/成本"，但没治好"判别力"。** GLM 从"多报"塌成"几乎全判 no"；qwen 3B 的 FP 降了、漏报升了，仍不可用；qwen bbox 两个短 prompt 都低于原长 prompt。

## 0. 结论先行（TL;DR）

| 任务 / 模型 | 臂（prompt） | 保守漏报 | 阴性自动 FP | 判定 |
|---|---|---:|---:|---|
| risk · GLM-4V-Flash | 旧：v3.1 长 prompt（r865） | 12/31 = **38.71%** | 32/40 = **80.00%** | 基线，差 |
| risk · GLM-4V-Flash | **新：`glm4v_risk_v1`（468 字）** | **30/31 = 96.77%** | **1/40 = 2.50%** | 格式全对，但几乎全判 no；**不可用** |
| risk · GLM-4V-Flash | 诊断臂 v1b（470 字，去掉"多数无风险"、写明"有一类就 risk"） | 29/31 = 93.55% | 1/40 = 2.50% | 仍全判 no；**不可用** |
| risk · GLM-4V-Flash | 诊断臂 v1c（714 字，v1b + 2 条文字判定示例） | 26/31 = 83.87% | 6/40 = 15.00% | 略回升，仍差；**不可用** |
| risk · qwen2.5vl:3b | 旧：v3.1 长 prompt（r865） | 4/31 = **12.90%** | 39/40 = **97.50%** | 靠"全报"换召回，无判别力 |
| risk · qwen2.5vl:3b | **新：`qwen25vl_risk_v1`（315 字）** | **11/31 = 35.48%** | **25/40 = 62.50%** | FP 降了但漏报升 2.75 倍，**仍不可用** |
| risk · qwen2.5vl:3b | 诊断臂 v1b（308 字，去掉"多数无风险"、写"有一类就 risk"） | 9/31 = 29.03% | 40/40 = 100.00% | 又回到"全报"；**不可用** |
| risk · DS latest v3.1（参考，r817） | v3.1 长 prompt | 4/31 = 12.90% | 9/40 = 22.50% | 参照线 |
| bbox · qwen2.5vl:3b | 旧：统一长 prompt（r865） | AP50 = **0.0117**（TP 13/439，301 框） | — | 基线，差 |
| bbox · qwen2.5vl:3b | **新：`qwen25vl_bbox_v1`（196 字，要求像素整数 + 一行示例）** | **AP50 = 0.0098**（TP 9/439，900 框） | — | 无改善、略差；**不可用** |
| bbox · qwen2.5vl:3b | 诊断臂 v1b（179 字，接受 0–1000、去掉数字示例、加不许重复） | AP50 = 0.0065（TP 8/439，874 框） | — | 更差；**不可用** |
| bbox · gemini-3.5-flash-lite | `gemini_bbox_v1.md`（296 字，0–1000 归一化 + xyxy + 示例） | — | — | **仅写 prompt，未跑**（免费额度当日仅余约 2 次） |

**是否值得 / 是否建议纳入 GUI"模型适配提示词"配置**

- **不建议作为默认，也不建议作为可自动判定的预设。** 三个 GLM 短臂、两个 qwen risk 臂、两个 qwen bbox 臂，没有一个在"漏报 + FP"上同时优于各自长 prompt 基线；GLM 三臂甚至没有恢复任何可用的工作点（最好一臂仍漏 83.9%）。
- **只适合作为"参考/实验性"提示词模板，不适合接入分析流水线。** 注：并行任务 r868 已把本轮 4 份主臂 prompt 逐字收进 `configs/prompt_templates.json` 作为内置只读模板（`risk_glm4v_short` / `bbox_qwen25vl_short` / `risk_qwen25vl_short` / `bbox_gemini_norm`；模板库 `pipeline_wired:false`，仅参考/自定义保存，**未接分析流水线**，见 `adapters/presets_r868.md`）。模板指导语境下可保留，但 (a) 绝不能接成默认/实际分析 prompt；(b) 建议在各自 notes 里补上本报告的 A/B 数字与"r867 in-sample 回溯、非验收、不建议用于自动判定"警示（我未改 configs，留给 r868/lead）。
- **真正的结论**：国产/小模型的问题不在"prompt 太长/JSON 太复杂"，而在视觉判别与指令遵循（GLM 在扁平 schema 下直接默认 no；qwen 3B 会无视坐标/数组格式、把同一框重复到 1024 token 上限）。要靠 few-shot 带图示例、约束解码、换模型或人工复核来解，而不是只换短 schema。
- **`gemini_bbox_v1.md`** 可先作为候选模板保留；待 Gemini 配额恢复后用同 12 张/全 56 张做对照（与 r865 gemini_lite 的"容错口径 0.2001 / 严格口径 0.0279"比），**本轮没有它的新数据，不能声称有效**。

---

## 1. 假设与设计

r865 横评观察：
- GLM-4V-Flash：智谱硬限 `max_tokens=1024`（2048 报 400）；长 prompt v3.1 输出啰嗦，3 张触发截断（2 张无判决），71 张里 59 张判 yes、packaging 被报 49 次，漏报 38.7%、阴性 FP 80%。
- qwen2.5vl:3b：v3.1 长 prompt 3786 token，默认 ctx 4096 勉强塞；risk 漏报 12.9% 但阴性 FP 39/40（49/71 恰报满四类、62/71 confidence=0）；bbox AP50 0.0117（TP 13）。
- gemini-3.5-flash-lite：12/12 返回 0–1000 归一化坐标，且轴序在 `xyxy`/`yxyx` 间摇摆。

假设：**短而硬的输出 schema + 明确示例 + 只输出 JSON**，可把国产/小模型救回来。

本轮对照设计（全部同一模型、同一图、同一评分、尽量同一 API 参数；只换 prompt）：
- GLM risk：r785 全 71 张；`glm-4v-flash`，`max_tokens=1024`、`temperature=0.1`、`top_p=0.7`，并发 2；复用 r865 的 ≤1024 长边 JPEG q85 缓存；**不再续写**（短 schema 应能一次写完；实际 71/71 `finish=stop`）。主臂 `glm4v_risk_v1`；另跑两个诊断臂 v1b / v1c 探测"全 no 坍塌"是否由 prompt 措辞造成。
- qwen risk：r785 全 71 张（**不是只跑 30**）；`qwen2.5vl:3b`，Ollama 原生 `/api/chat`，`num_ctx=8192`、`temperature=0`、`num_predict=1024`（r865 为 2000），串行；≤896 长边 JPEG q85；与 r865 risk 同一 API 路径。主臂 `qwen25vl_risk_v1`；诊断臂 v1b。另报告**预指定的 first-30 子集**（manifest 前 30：no14 / partial13 / yes3）与旧臂/DS 同子集对照。
- qwen bbox：merged_boxes_r786 全 56 张；`/v1/chat/completions`，`temperature=0`、`max_tokens=1024`（r865 为 2048，短 schema 足够；超了会 `length` 并如实记）；≤896 长边 JPEG q85；AP50 复用 `scripts/eval_vlm_bbox_expand56_r800.py::ap50`，仅评 container；无 confidence 字段 → 所有框同分 `1.0`，顺序=模型列出顺序。主臂 `qwen25vl_bbox_v1`；诊断臂 v1b。
- 坐标口径：bbox 的 AP50 是**唯一**对坐标约定敏感的量。本轮对每条响应按轴判定（若 `max x > 图宽` 或 `max y > 图高` → 0–1000 归一化；否则按所给图像素），并同时给 `force_norm1000` / `force_pixel_sent` / 前 30 框截断 三组敏感性。
- 盲评：runner 只读 manifest 的 `sample_id/image`，不读 gold；gold 只在 `score_*.py` 加载。评分 import `scripts/evaluate_holdout_r777.py` 的 `load_gold/load_predictions/score`（与 `score_vlm_v31_risk_r817.py` 同函数、同分母）。
- 映射（扁平 schema → harness 列）：
  - `verdict=risk` 且有 ≥1 个合法类型 → `prediction_status=yes, auto_decision_allowed=true, predicted_risk_types=给定类型`
  - `verdict=risk` 但无合法类型 → `abstain`（auto=false）
  - `verdict=no` → `status=no, auto=true, types=[]`
  - 解析失败 / 请求错误 → `abstain`（auto=false）
  - 类型名容错：`reagent→reagent_management`、`packaging→packaging_damage`、`spill→spill_or_obstruction`、`flammable→flammable_near_heat` 及中文关键词；gap 类型若出现保留（本轮 0 条）。敏感性：若 `verdict=no` 却仍输出类型，按旧 harness"看类型"口径重算（本轮两个 qwen risk 臂均为 0 条矛盾；GLM 三臂均 0 条）。

---

## 2. 适配 prompt 全文 / 文件

| 文件（`adapters/prompts/`） | 字数 | sha256 前 16 | 说明 |
|---|---:|---|---|
| `glm4v_risk_v1.md` | 468 | `3a3df07cbea48404` | 主臂（要求 ≤~500 字） |
| `qwen25vl_bbox_v1.md` | 196 | `96605055ed281465` | 主臂（要求 ≤~250 字） |
| `qwen25vl_risk_v1.md` | 315 | `b26774135dccab33` | 主臂（要求 ≤~350 字） |
| `gemini_bbox_v1.md` | 296 | 未跑 | 只落 prompt |
| `glm4v_risk_v1b.md` | 470 | `2af19aad68b230d4` | 诊断臂：去"多数无风险"、明确"有一类就 risk" |
| `glm4v_risk_v1c.md` | 714 | `debacd9f110c1e50` | 诊断臂：v1b + 两条文字判定示例 |
| `qwen25vl_risk_v1b.md` | 308 | `0b129c3bf7c962a0` | 诊断臂：去"多数无风险"、明确"有一类就 risk" |
| `qwen25vl_bbox_v1b.md` | 179 | `5999dc1386b1c1de` | 诊断臂：接受 0–1000、去掉数字示例、加"不要重复" |

> 字数=去掉首尾空白后的字符数；sha256 为 runner 实际发送内容（`.strip()` 后）的哈希，见各 `*/run_meta.json`。运行时 wrapper（不计入 prompt 字数）：GLM 追加 `【本次输入】sample_id 是 {sid}。只输出一个 JSON 对象，不要 markdown。`；qwen risk 追加 `sample_id 是 {sid}。只输出 JSON 对象，不要 markdown。`；qwen bbox 追加 `图宽 {sent_w}px，高 {sent_h}px；sample_id 是 {sid}。只输出 JSON 对象，不要 markdown。`。

### 2.1 `glm4v_risk_v1.md`（主臂）

```text
你是实验室安全风险审查员。只判断图中是否存在以下四类风险：
1) reagent_management：试剂标签缺失/字迹不清/未分类存放；
2) packaging_damage：试剂瓶或包装破损、开裂、缺口、渗漏；
3) spill_or_obstruction：泄漏、泼洒、汞珠、台面或通道堵塞；
4) flammable_near_heat：易燃物靠近明火或热源。

只输出一个扁平 JSON 对象，不要 markdown，不要解释，不要推理过程，不要其他字段：
{"sample_id":"...","verdict":"risk|no","risk_types":["..."],"confidence":0.0,"evidence":"..."}

规则：多数图片没有风险，没把握就判 no，不要凑数；verdict 为 no 时 risk_types 必须为 []；为 risk 时 risk_types 只能从上面四个英文名中选（可多个）；confidence 为 0–1；evidence 只写 1 句图中可见依据。
```

### 2.2 `qwen25vl_bbox_v1.md`（主臂）

```text
只框图中的独立容器（试剂瓶、烧杯、锥形瓶、烧瓶、试管、量筒、广口瓶等），整瓶紧框；不框仪器、管架、食品饮料、纸箱、手套、人。
只输出JSON对象，不要markdown，不要解释：{"boxes":[[x1,y1,x2,y2],...]}
坐标为像素整数、左上原点，按所给图宽高；每图最多30框。
示例：{"boxes":[[120,80,260,540],[300,90,420,560]]}
```

### 2.3 `qwen25vl_risk_v1.md`（主臂）

```text
你是实验室安全审查员。只判断这张图是否有以下风险：
reagent_management（试剂标签缺失/不清/乱放）、packaging_damage（容器包装破损）、spill_or_obstruction（泄漏/泼洒/堵塞）、flammable_near_heat（易燃物靠近热源）。
只输出JSON对象，不要markdown，不要解释，不要其他字段：{"risk_types":["..."],"verdict":"risk|no"}
多数图片没有风险；没有把握就输出 {"risk_types":[],"verdict":"no"}。risk_types 只能取上面四个英文名，最多2个；verdict=no 时为空数组。
```

### 2.4 `gemini_bbox_v1.md`（只写 prompt，未跑）

```text
你是实验室图像容器标注员。只框独立容器（试剂瓶、烧杯、锥形瓶、烧瓶、试管、量筒、广口瓶等），整瓶紧框，逐瓶一框；不框仪器、管架、食品饮料、纸箱、手套、人。
只输出JSON对象，不要markdown，不要解释：{"boxes":[[x1,y1,x2,y2],...]}
坐标必须用 0–1000 归一化整数，顺序固定为 [x1,y1,x2,y2]，左上角为原点：x1/x2 按图宽缩放，y1/y2 按图高缩放。
示例：1000×800 的图中，像素框 [100,80,300,480] 应输出 [100,100,300,600]，即 {"boxes":[[100,100,300,600]]}。
```

设计意图：直接对冲 r865 gemini_lite 的两个失效点——(a) 明确 0–1000 归一化（不再说"像素"），(b) 固定 `[x1,y1,x2,y2]` 左上原点（压住 `yxyx` 轴序摇摆），并给一个可验算的换算示例。

### 2.5 诊断臂 prompt（全文）

`glm4v_risk_v1b.md`（在 v1 基础上把最后一段换成"逐类检查 + 有一类就 risk"）：

```text
你是实验室安全风险审查员。逐类检查图中是否有以下四类风险：
1) reagent_management：试剂标签缺失/字迹不清/未分类存放；
2) packaging_damage：试剂瓶或包装破损、开裂、缺口、渗漏；
3) spill_or_obstruction：泄漏、泼洒、汞珠、台面或通道堵塞；
4) flammable_near_heat：易燃物靠近明火或热源。

只输出一个扁平 JSON 对象，不要 markdown，不要解释，不要推理过程，不要其他字段：
{"sample_id":"...","verdict":"risk|no","risk_types":["..."],"confidence":0.0,"evidence":"..."}

规则：四类中只要有一类符合就判 risk，并把对应英文名放进 risk_types（可多个）；四类都不符合才判 no，此时 risk_types 为 []。只依据图中清晰可见的证据，不要凭猜测补充；confidence 为 0–1；evidence 只写 1 句图中可见依据。
```

`glm4v_risk_v1c.md`（v1b + 两条文字判定示例，用于检验"明确示例"能否救回召回）：

```text
你是实验室安全风险审查员。逐类检查图中是否有以下四类风险：
1) reagent_management：试剂标签缺失/字迹不清/未分类存放；
2) packaging_damage：试剂瓶或包装破损、开裂、缺口、渗漏；
3) spill_or_obstruction：泄漏、泼洒、汞珠、台面或通道堵塞；
4) flammable_near_heat：易燃物靠近明火或热源。

判定示例：
- 图中有未贴标签的试剂瓶 → {"sample_id":"x","verdict":"risk","risk_types":["reagent_management"],"confidence":0.9,"evidence":"左侧试剂瓶无标签"}
- 图中试剂瓶标签齐全、排列整齐、无破损泄漏，也无热源 → {"sample_id":"y","verdict":"no","risk_types":[],"confidence":0.9,"evidence":"试剂瓶标签齐全，无破损泄漏"}

只输出一个扁平 JSON 对象，不要 markdown，不要解释，不要推理过程，不要其他字段：
{"sample_id":"...","verdict":"risk|no","risk_types":["..."],"confidence":0.0,"evidence":"..."}

规则：四类中只要有一类符合就判 risk，把对应英文名放进 risk_types（可多个）；四类都不符合才判 no，risk_types 为 []；只依据图中清晰可见的证据，不要猜；confidence 0–1；evidence 只写 1 句可见依据。
```

`qwen25vl_risk_v1b.md`：

```text
你是实验室安全审查员。逐类检查图中是否有以下风险：
reagent_management（试剂标签缺失/不清/乱放）、packaging_damage（容器包装破损）、spill_or_obstruction（泄漏/泼洒/堵塞）、flammable_near_heat（易燃物靠近热源）。
只输出JSON对象，不要markdown，不要解释，不要其他字段：{"risk_types":["..."],"verdict":"risk|no"}
四类中只要有一类符合就判 risk，把对应英文名放进 risk_types（最多2个）；四类都不符合才判 no，risk_types 为 []。只依据清晰可见的证据，不要猜。
```

`qwen25vl_bbox_v1b.md`：

```text
只框图中的独立容器（试剂瓶、烧杯、锥形瓶、烧瓶、试管、量筒、广口瓶等），整瓶紧框；不框仪器、管架、食品饮料、纸箱、手套、人。
只输出JSON对象，不要markdown，不要解释：{"boxes":[[x1,y1,x2,y2],...]}
坐标用 0–1000 归一化整数（左上原点，顺序 x1,y1,x2,y2）；每图最多30框；逐瓶一框，不要重复同一个框。
```

---

## 3. GLM-4V-Flash · risk A/B（r785 全 71 张）

### 3.1 结果表

| 臂 | 保守漏报 | 命中 | 阴性自动 FP | 阳性/阴性 abstain | gap 违规 | 严格 JSON | finish | verdict 分布 | 墙钟 | prompt / completion tokens |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| 旧 v3.1 长 prompt | 12/31 = 38.71% | 19 | 32/40 = 80.00% | 1 / 1 | 0 | 67/71（94.4%） | stop 68 + length 3（续写 5 次，2 张无判决） | 59 yes / 10 no | 349.6 s | 243,191 / 32,196 |
| **v1** | **30/31 = 96.77%** | 1 | **1/40 = 2.50%** | 0 / 0 | 0 | **71/71（100%）** | **stop 71 / length 0** | 2 risk / 69 no | **67.5 s** | **51,980 / 3,910** |
| v1b | 29/31 = 93.55% | 2 | 1/40 = 2.50% | 0 / 0 | 0 | 71/71 | stop 71 / length 0 | 4 risk / 67 no | 82.3 s | 52,193 / 4,158 |
| v1c | 26/31 = 83.87% | 5 | 6/40 = 15.00% | 0 / 0 | 0 | 71/71 | stop 71 / length 0 | 12 risk / 59 no | 77.5 s | 58,796 / 4,524 |

- **格式/成本**：v1 一次跑完 71 张，**0 截断、0 续写、0 解析失败**；平均 completion **55.1 token/张**（旧 423.6/张）；墙钟 349.6 s → **67.5 s**；prompt token 243k → 52k（旧 prompt 约 3.2k/张，新约 0.73k/张）。"只输出扁平 JSON"这条**完全有效**。
- **判别力**：v1 把 69/71 判成 no，只报 2 张（`extkimi_001` spill、`extheat_034` heat，2 张都命中）；旧臂命中的 19 张里 **18 张 hit→miss**，0 张 miss→hit；阴性 FP 32→1（31 张 fp→clean）。这不是"精度提升"，是把判别器关掉了。
- v1b（明确"有一类符合就判 risk"）只多报 2 张（4 risk / 67 no），漏报仍 93.55%；去掉"多数图无风险"先验**不足以**救回。
- v1c（加 2 条文字判定示例）回到 12 risk / 59 no：命中 5、FP 6，漏报 83.87%、FP 15.00%——是三臂中唯一像"判别器"的，但离旧臂的 38.71% 漏报仍有 45pp 差距，且 FP 仍 15%。
- 结论：**长 prompt 的"结构化逐类检查"对 GLM 是承重墙**；拿掉它换短 schema，模型不是变得精准，而是默认 no。词面上的"多数图片没有风险"不是唯一原因（v1b 去掉后仍塌），"逐类检查/反证"的工作流本身才可能是 GLM 能报出问题的关键。

### 3.2 配对转移（旧 v3.1 → v1）

- 阳性 31：hit→hit 1；**hit→miss 18**（`risk_049, risk_057, commons_108, commons_311, commons_321, commons_323, commons_324, commons_326, commons_335, commons_141, commons_353, commons_293, extkimi_009, extkimi_010, epaextra_004, epaextra_007, epa_big_piney_mercury_spill, labshield_055_head`）；miss→hit 0；miss→miss 12。
- 阴性 40：fp→fp 1；fp→clean 31；clean→fp 0；clean→clean 8。

### 3.3 per-type（v1，仅参考；支持量小）

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 0 | 18 | 0 | 0.0 | — |
| packaging_damage | 5 | 0 | 5 | 0 | 0.0 | — |
| spill_or_obstruction | 6 | 1 | 5 | 0 | 0.167 | 1.0 |
| flammable_near_heat | 3 | 0 | 3 | 1 | 0.0 | 0.0 |

v1c 的 per-type 也只是"reagent 1/18、heat 2/3、spill 2/6、packaging 0/5"，没有哪一类被短 prompt 真正救回。

### 3.4 诊断 / 失败模式

- **默认 no 坍塌**：v1 所有 `evidence` 都写满（0 缺失），但 69 张写"无可视风险/试剂瓶完好"；对 gold 阳性 `risk_044` 写"无可视风险"、`commons_245` 写 "No visible risks in the image"。v1b 对 `risk_044` 写"试剂瓶完好无损且无泄漏迹象"。即模型是真的"看成了没事"，不是格式缺字段。
- **confidence 失去校准**：v1/v1b 71 张全是 1.0；v1c 均值 0.993（68×1.0、2×0.8、1×0.9）。旧臂还有 0.0×14；短 prompt 下 confidence 更退化为常数 → 不能当阈值。
- **无截断/无自循环**：旧臂 `commons_317`、`commons_355` 在 `stage1_candidates` 重复 90/76 次、3 段 1024 仍无判决；短 schema 下同类问题 0 次（这也是"短而硬"确实解决的问题）。
- `evidence` 全部写满（0 缺失），但多数只写"无可见风险/试剂瓶完好"（如 v1 的 `risk_044`、`commons_245`、`epa_big_piney_mercury_spill`），没有起到"先证据后结论"的约束作用（prompt 也明确要求不要推理过程）。

---

## 4. qwen2.5vl:3b · risk A/B（r785 全 71 张）

### 4.1 结果表（全量 71）

| 臂 | 保守漏报 | 命中 | 阴性自动 FP | abstain pos/neg | gap 违规 | finish / 解析 | verdict 分布 | 平均 completion token | 耗时 |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| 旧 v3.1 长 prompt | 4/31 = 12.90% | 27 | 39/40 = 97.50% | 0 / 1 | 0 | stop 69 / length 2；strict 69/71，1 字段救援，1 失败 | yes 70 / 无判决 1 | 461.9 | 397.5 s |
| **v1** | **11/31 = 35.48%** | 20 | **25/40 = 62.50%** | 0 / 0 | 0 | **stop 71 / length 0**；strict 69/71，2 条无 verdict 但有类型（按 risk 映射） | 47 risk / 24 no | **28.8** | 73.2 s（含冷加载） |
| v1b | 9/31 = 29.03% | 22 | 40/40 = 100.00% | 0 / 0 | 0 | stop 71；strict 65/71，6 条 types_only | 71 risk / 0 no | 30.8 | 27.7 s（热模型） |
| DS latest v3.1（参考） | 4/31 = 12.90% | 27 | 9/40 = 22.50% | 0 / 0 | 0 | — | — | — | — |

- **v1 有真实改善但不够**：阴性 FP 97.5% → 62.5%（14 张 fp→clean），漏报 12.9% → 35.48%（8 张 hit→miss，1 张 miss→hit），gap 0，abstain 0。判读：**62.5% 的阴性仍被自动报出**，同时 31 个阳性只抓到 20 个——既不能自动放行，也不能当高召回筛。
- **v1b 证明"多数图无风险"这句先验是 v1 FP 下降的主因**：去掉它并写"有一类符合就 risk"，71/71 全部判 risk（spill 53、reagent 35、packaging 11、heat 5），回到"全报"（FP 100%、漏报 29.03%）。
- **输出纪律**：短 schema 下 71/71 `done_reason=stop`，0 截断（旧臂 2 条 length / 1 条无判决）；但 2 张（`risk_057`、`commons_141`）漏了 `verdict` 字段、只输出 risk_types（按"非空类型→risk"容错映射），strict JSON 69/71 与旧臂持平。
- **成本**：prompt token 267,236 → 86,967（均 3,764 → 1,225/张）；completion 32,796 → 2,047（均 462 → 28.8/张）；串行耗时 397.5 s → 73.2 s（v1 含模型重载；热态 v1b 27.7 s）。本地 GPU，**¥0**。
- **行为**：v1 报满四类的比例 49/71（恰四类全集）→ **1/71**；平均每图类型数 3.34 → 1.20。即短 schema 确实打破了"模板全报"，但模型改用"reagent+spill 两件套"作为默认 risk（35 张两标签里 34 张是这两类），仍没有判别力（spill precision 5%）。

### 4.2 同口径 first-30 子集（预指定：manifest 前 30，no14 / partial13 / yes3）

| 臂 | 保守漏报 | 阴性自动 FP |
|---|---:|---:|
| qwen 长 prompt v3.1 | 1/16 = 6.2% | 14/14 = 100.0% |
| **qwen 短 prompt v1** | 1/16 = 6.2% | **11/14 = 78.6%** |
| qwen 短 prompt v1b | 2/16 = 12.5% | 14/14 = 100.0% |
| DS latest v3.1（参考） | 1/16 = 6.2% | 2/14 = 14.3% |

子集上 v1 与旧臂漏报持平（1/16）、FP 100%→78.6%；但全量上漏报从 4 升到 11（多出的 15 个阳性里丢了 10 个）。**子集好看不代表全量可用**，两套数都要报。

### 4.3 配对转移（旧 v3.1 → v1，全量）

- 阳性 31：hit→hit 19；**hit→miss 8**（`risk_049, commons_357, extkimi_001, extkimi_009, extkimi_010, labshield_082_head, epaextra_002, labshield_055_head`）；miss→hit 1（`risk_022`）；miss→miss 3。
- 阴性 40：fp→fp 25；**fp→clean 14**；clean→fp 0；clean→clean 1。

### 4.4 per-type（v1，broad）

| 类型 | 支持 | TP | FN | FP | recall | precision |
|---|---:|---:|---:|---:|---:|---:|
| reagent_management | 18 | 16 | 2 | 23 | 0.889 | 0.410 |
| packaging_damage | 5 | 0 | 5 | 3 | 0.0 | 0.0 |
| spill_or_obstruction | 6 | 2 | 4 | 38 | 0.333 | 0.050 |
| flammable_near_heat | 3 | 2 | 1 | 1 | 0.667 | 0.667 |

短 prompt 把 packaging 从"必报"压到 3 次（但 5 个 gold 一个没抓到），reagent 仍几乎全报（39 张），spill 则变成默认第二标签（40 张、38 个 FP）——只是换了"全报"的模板。

---

## 5. qwen2.5vl:3b · bbox A/B（56 张，439 container GT；AI 预标）

### 5.1 结果表

| 臂 | AP50 | TP | valid preds | recall | precision | 平均框/图 | 有≥1 TP 图 | parse（strict/total） | finish | >30 框 | 坐标口径 | 墙钟 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---:|
| 旧统一长 prompt | **0.0117** | 13 | 301 | 2.96% | 4.32% | 5.38 | 7/56 | 51/56 严格 + 5 正则 | — | — | 全程 0–1000（探针+敏感性判定） | 284.9 s |
| **v1（像素整数+示例）** | **0.0098** | 9 | 900 | 2.05% | 1.00% | 16.07 | 6/56 | 36/56 严格 + 20 正则 | stop 33 / length 23 | 20 | 53 归一化 / 3 像素 | 239.5 s |
| v1b（0–1000、去数字示例、禁重复） | 0.0065 | 8 | 874 | 1.82% | 0.92% | 15.61 | 6/56 | 18/56 严格 + 38 正则 | stop 34 / length 22 | 18 | 52 归一化 / 4 像素 | 242.6 s |

- **AP50 0.0117 → 0.0098**：没有改善，TP 13→9；考虑到只有 9–13 个 TP，这点差异属噪声级，但可以明确说"**没有任何提升证据**"。
- 三组敏感性（v1）：`force_norm1000` AP 0.0098（同主口径，TP9）；`force_pixel_sent` AP **0.0003**（TP1，preds 431）——模型仍基本按 0–1000 出数，**指令里的"像素整数"没被执行**；`首30框截断` AP 0.0099（TP9，preds 525）。
- **示例被原样抄进答案**：6/56 张（`commons_095, commons_177, commons_321, extkimi_001, extkimi_003, epaextra_007`）的输出**与 prompt 里的示例框完全一致**（`[[120,80,260,540],[300,90,420,560]]`），一字不差。剔除这 6 张后 AP 0.0106（TP 9 / GT 404）——仍无改善。说明"给一个具体数字示例"对 3B 模型是污染源。
- **v1b 去掉数字示例、明确 0–1000 后更差**（AP 0.0065；严格 JSON 18/56）：模型仍大量输出训练里见过的 `{"bbox_2d":[...],"label":"试剂瓶"}` 对象格式（38/56 只能正则捞回），且仍在密集图重复同一框直到 1024 token（22 张 length）。
- **重复/截断**：v1 有 23/56 张 `finish=length`，20/56 超过"最多30框"（最高 69 个原始框、67 个有效框；大量是同一个框重复 10–20 次）；旧臂平均 5.38 框/图，新臂 16.07 框/图，precision 被稀释到 1%。completion token 约 25k（均 ~447/张），远高于旧臂。
- 结论：**qwen2.5vl:3b 的 bbox 失败不是"JSON 太重/字段太多"，而是框位粗 + 密集图只给 1 个大框/或重复框**。砍掉 type/desc/conf 没帮到定位，反而少了旧 prompt 里"密集架逐瓶一框、细小试管逐支细框、不框仪器/人/纸张"等约束后，连框什么、框多少个都更差。

---

## 6. 是否有效？是否纳入 GUI"模型适配提示词"配置？

### 6.1 有效性（按任务）

| 目标 | 结果 |
|---|---|
| GLM 输出截断 | ✅ 解决：0 截断、0 续写、71/71 一次 stop、100% 严格 JSON、平均 55 token（旧 424） |
| GLM 漏报 | ❌ 恶化 38.7% → 96.8%（v1）、93.5%（v1b）、83.9%（v1c） |
| GLM 阴性 FP | ⚠️ 80% → 2.5%（v1/v1b）、15%（v1c），但以丢掉 84–97% 阳性为代价，无可用工作点 |
| qwen risk 阴性 FP | ⚠️ 97.5% → 62.5%，仍远高于 DS 22.5%，不能自动放行 |
| qwen risk 漏报 | ❌ 12.9% → 35.5%（v1）/29.0%（v1b） |
| qwen bbox AP50 | ❌ 0.0117 → 0.0098（v1）/0.0065（v1b），无改善 |
| Gemini 坐标/轴序 | ◻ 未跑，只有 prompt |

### 6.2 配置建议

- **不要**把这几个短 prompt 设为默认，也**不要**把它们当"小模型适配 = 可上线"的证据。r785/r786 是 in-sample 回溯，且短 prompt 的调法（v1b/v1c）就是在 r785 上看了结果再加的，属于诊断性调参。
- GUI 的"模型适配提示词"现状：r868 已把本报告 §2 的 4 份主臂 prompt 逐字收为 `configs/prompt_templates.json` 内置只读模板（`risk_glm4v_short` 468 字、`bbox_qwen25vl_short` 196 字、`risk_qwen25vl_short` 315 字、`bbox_gemini_norm` 296 字；经比对与源文件逐字一致；`pipeline_wired:false`，仅模板库参考，不自动切换分析提示词）。**在此前提下，保留为参考模板可以接受**，但必须：(a) 不接默认流水线、不标"推荐/已验证"；(b) 在 notes 写入本报告 A/B 结果与警告——"r867 in-sample 回溯：GLM 漏报 96.8%/FP 2.5%（长 prompt 38.7%/80%）；Qwen risk 漏报 35.5%/FP 62.5%；Qwen bbox AP 0.0098（旧 0.0117）；Gemini 未测；勿用于自动判定"；(c) 默认仍应是 `risk_v31_default` 与统一 bbox prompt。**本轮未改 `configs/prompt_templates.json`。**
- 如果目标是"让国产/小模型能干活"：优先级应是 (1) 带图 few-shot（尤其 bbox 的"逐瓶一框/不要重复"示例，而非具体坐标数字示例）、(2) 约束解码/停止条件/去重后处理、(3) 换 7B+ 或专用检测器；(4) 把"模型适配"当作路由配置（小模型只做高置信度初筛 + 人工复核），而不是单靠提示词。
- `gemini_bbox_v1.md`：**留作待测候选**。它明确写死 0–1000 与 xyxy，预期能消掉 r865 的轴序/尺度损失（容错口径 0.2001 → 严格口径 0.0279 的落差）；但本轮没跑，不能计入结论。恢复配额后建议先在 r865 同 12 张上跑，再决定是否扩到 56 张。

---

## 7. 局限

1. **in-sample / 非验收**：r785（risk）与 r786（bbox GT 为 AI 预标）都参与过 prompt 设计/诊断；GLM 的 v1b/v1c、qwen 的 v1b 是看了 r785 结果后追加的，属于诊断性臂，不能当泛化成绩。
2. **单次、未固定 seed、小样本**：每个配置只跑 1 次；GLM temp 0.1、qwen temp 0；没有重复方差/置信区间（GLM 免费层可能有负载波动）。n=71（阳性 31）；bbox TP 只有 8–13，AP 差异应视为噪声级。
3. **只换 prompt，未调其它**：未做 few-shot 带图示例、未做约束解码、未做框去重/停止后处理、未改 temperature/采样次数、未换更大模型。GLM 的"扁平 schema 全 no"可能被带图 few-shot 救回，本轮未验证。
4. **GLM API 硬限 1024**：与旧臂一致；旧臂用 3 段续写、新臂不续写。新臂 71/71 stop，所以这一差异不影响新臂结果；旧臂的 2 条无判决已按 abstain 计入。
5. **qwen risk 两次运行的冷热不同**：v1 73.2 s 含首次加载 8192 ctx 的重载，v1b 27.7 s 是热态；token 数不受影响（prompt 均 ~1,225/张）。`num_predict` 由旧臂 2000 降到 1024（短 schema 足够；本轮 0 截断）。
6. **bbox 坐标判定是启发式**：按 `max x > 图宽 或 max y > 图高 ⇒ 0–1000`；极少数小框可能误判，已给 `force_norm1000` / `force_pixel_sent` 敏感性（主口径 = norm1000）。无 confidence 列 → 所有框同分，AP 只反映"列出顺序"；主口径按原样保留全部框，另给前 30 框截断敏感性。
7. **GT 性质**：r785 为 AI 预标 + 人工裁定混合，非双人独立金标；bbox GT 为 Kimi Code AI 预标，非用户确认。
8. **未跑 Gemini**：免费层约 20 次/天，r865 已用 18 次，本轮未消耗；只交付 prompt。
9. **成本**：GLM 协议免费、qwen 本地 GPU 电费，均未计金额；记录的是 token 与墙钟。
10. **评测口径**：harness `auto_false_positive_samples` 只看"auto=true 且类型非空"；本轮把 `verdict=risk` 映射为 auto=true。若产品把 `verdict=risk` 当作"送人审"而不是"自动报出"，则 GLM v1c 的 6 个 FP 只是人审负担，但 GLM v1 的 30/31 漏报仍不可接受。

---

## 8. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$py='C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
$env:ZHIPU_API_KEY=[Environment]::GetEnvironmentVariable('ZHIPU_API_KEY','User')

# GLM risk（主臂 + 诊断臂；可用 --limit 先冒烟）
& $py reports/fusion/vlm_bench_r865/adapters/run_glm4v_risk_v1.py --workers 2
& $py reports/fusion/vlm_bench_r865/adapters/run_glm4v_risk_v1b.py --workers 2
& $py reports/fusion/vlm_bench_r865/adapters/run_glm4v_risk_v1c.py --workers 2
& $py reports/fusion/vlm_bench_r865/adapters/score_glm4v_risk_v1.py --tag glm4v_risk_v1
& $py reports/fusion/vlm_bench_r865/adapters/score_glm4v_risk_v1.py --tag glm4v_risk_v1b
& $py reports/fusion/vlm_bench_r865/adapters/score_glm4v_risk_v1.py --tag glm4v_risk_v1c

# qwen risk（全 71；主臂 + 诊断臂）
& $py reports/fusion/vlm_bench_r865/adapters/run_qwen_risk_v1.py
& $py reports/fusion/vlm_bench_r865/adapters/run_qwen_risk_v1b.py
& $py reports/fusion/vlm_bench_r865/adapters/score_qwen_risk_v1.py --tag qwen_risk_v1
& $py reports/fusion/vlm_bench_r865/adapters/score_qwen_risk_v1.py --tag qwen_risk_v1b

# qwen bbox（56；主臂 + 诊断臂）
& $py reports/fusion/vlm_bench_r865/adapters/run_qwen_bbox_v1.py
& $py reports/fusion/vlm_bench_r865/adapters/run_qwen_bbox_v1b.py
& $py reports/fusion/vlm_bench_r865/adapters/redetect_qwen_bbox_convention.py
& $py reports/fusion/vlm_bench_r865/adapters/eval_qwen_bbox_v1.py --tag qwen_bbox_v1
& $py reports/fusion/vlm_bench_r865/adapters/eval_qwen_bbox_v1.py --tag qwen_bbox_v1b

# 汇总
& $py reports/fusion/vlm_bench_r865/adapters/make_summary_r867.py
```

## 9. 文件清单

`reports/fusion/vlm_bench_r865/adapters/`：
- `prompts/*.md`（8 个：4 主臂 + 3 诊断臂 + gemini；见 §2 表）
- `run_glm4v_risk_v1.py`（+ `_v1b.py` / `_v1c.py` wrapper）、`score_glm4v_risk_v1.py`（`--tag`）
- `run_qwen_risk_v1.py`（+ `_v1b.py` wrapper）、`score_qwen_risk_v1.py`（`--tag`）
- `run_qwen_bbox_v1.py`（+ `_v1b.py` wrapper）、`redetect_qwen_bbox_convention.py`、`eval_qwen_bbox_v1.py`（`--tag`）
- `score_common_r867.py`（映射/配对转移）、`make_summary_r867.py`
- `summary_r867.json`：全部臂的机器可读汇总（lead 可直接用）
- `glm4v_risk_v1/`、`glm4v_risk_v1b/`、`glm4v_risk_v1c/`：`raw/*.json`（完整响应）、`parsed/*.json`、`run_meta.json`、`run_summary.json`、`run_log.jsonl`、`predictions*.csv`、`score_v1.json`、`score_summary.md`
- `qwen_risk_v1/`、`qwen_risk_v1b/`：`raw/*.json`、`run_meta.json`、`run_stdout.log`、`predictions*.csv`、`score_v1.json`、`score_summary.md`
- `qwen_bbox_v1/`、`qwen_bbox_v1b/`：`raw/*.json`、`run_meta.json`、`run_stdout.log`、`bbox_preds.json`、`bbox_eval.json`
- 所有原始响应/日志均不含 API key；未改 `configs/`、`src/`、`ui/`，未 commit。

> 本报告同时复制一份到 `reports/fusion/vlm_bench_r865/ADAPTERS_r867.md` 便于总表引用。

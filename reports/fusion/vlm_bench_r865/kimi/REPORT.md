# Kimi Code `k3.1-pro` — 统一 prompt 容器 bbox（56 张，r865）

> 模型：`kimi` / provider `kimicode` / `k3.1-pro`（`https://api.kimi.com/coding/v1/chat/completions`，key=`KIMI_CODE_API_KEY`，只在进程内使用，未打印/未落盘）
> 协议：`reports/fusion/vlm_bench_r865/PROTOCOL.md` §1、§3；统一 prompt 逐字 `prompt_unified_r865.txt`（sha256 `f19fe5c3…`，348 字符，与 ds / gemini / qwen 同文；脚本启动时断言它是 PROTOCOL.md 的逐字子串）
> 时间：2026-12-21 13:13–13:57 CST（Asia/Shanghai）；未 commit；只写 `reports/fusion/vlm_bench_r865/kimi/`
> ⚠ **56 张已被调参（in-sample 探索）**；GT = `merged_boxes_r786`（56 图 / 439 container，AI 预标，**未人工确认、不是验收**）。推理阶段只读 image 路径与宽高，GT 仅评分阶段读取。

## 0. 结论（先看这行）

| 指标 | 值 |
|---|---:|
| **AP50** | **0.4044** |
| **TP / GT** | **220 / 439**（recall 50.11%） |
| **preds** | **845**（precision 26.04%，15.09 框/图） |
| 完成 | **56/56 HTTP ok；56/56 严格 JSON 解析成功**；0×429、0 重试、0 HTTP 失败 |
| 耗时 | 端到端墙钟 **2609 s ≈ 43.5 min**（13:14:04→13:57:33，含 2 次重启间隙与截断重问）；单请求 mean 88.75 s / median 75.24 / p95 239.26 / max 286.63 |
| token | 最终 56 答：39,104 in / 219,257 out；**含重问总消耗 43,762 in / 264,313 out**（其中 225,326 为隐藏 reasoning tokens） |
| 成本 | **不报人民币**：Kimi Code 套餐无公开可核验单价；只报 64 次有效请求 + token（另 56 次被拒的 400 无 token） |

**对照旧 Kimi 56 票（它自己早先的 prompt）AP50 .3157 → 统一 prompt AP50 .4044：+0.0887（相对 +28.1%）**，TP 218→220，preds 864→845。
旧数字用**同一个 `ap50()`、同一份 GT** 复算旧 preds（`kimi56_boxes_r837.json`）得到 `.3157 / TP 218 / 439 / preds 864`，逐位一致 → 同一把尺成立。
注意两套 prompt 不同：旧 = 英文长 prompt（写明图宽高 `__W__×__H__`、最长边 1344、max_tokens 16000 足额）；新 = 统一中文 prompt（无宽高提示、最长边 1024、同一 image 编码）。统一 prompt 下 TP/preds 量级基本不变，AP 的 +0.0887 只能来自**置信度排序更优**（正例更早排到前面；见 §4 校准）。

## 1. 运行方式与与协议的偏差（如实）

- **Prompt**：`prompt_unified_r865.txt` 逐字（348 字符），只换 image。sha256 `f19fe5c35e3f9f6f28410b4834d82e6fffc2a75a849f049e4e11cbc7d085a29e`。
- **图片**：`merged_boxes_r786.json` 的 56 个 `item.image`；最长边 ≤1024（`thumbnail`，Lanczos），JPEG q85，base64 data URI。49 张原图 ≤1024 原样送，7 张缩小（6 张 1280×→1024 宽；`epaextra_011` 3024×4032→768×1024）。模型看到的是编码图，**坐标除以缩放比映回原图并 clip 到 [0,W]×[0,H]**。
- **temperature = 0 做不到（API 硬拒）**：`k3.1-pro` 对 `temperature: 0` 返回 HTTP 400
  `{"error":{"message":"invalid temperature: only 1 is allowed for this model","type":"invalid_request_error"}}`。
  首次 56 连发 400 仅 24.3 s、0 token；随后**省略 temperature 字段 → 服务端默认 1**。
  ⇒ 本次是 **temp=1 下的单次采样**，不是协议想要的 temp 0；也没有多票平均。记录在 eval 的 `temperature_note`、`run.temperature_sent=null`。
- **max_tokens 三档（只为「给足」，不改 prompt / 不改采样）**：
  1. **pass1 = 4096**（协议建议值，并发 2）：响应 14 条，其中 **7 条 `finish_reason=length`、content 为空**（`completion_tokens_details.reasoning_tokens=4096`，隐藏推理吃满预算；非 JSON 错）→ 停掉换预算。
  2. **pass2 = 16384**（并发 3）：重问那 7 条 + 其余 42 条，49/49 HTTP ok；6/7 重问完成，**`commons_245` 仍截断**（`length`，content 是未闭合 JSON，已有 ~84 个完整框）。
  3. **pass3 = 32768**（并发 1）：单独再问 `commons_245` 一次 → `stop`，207 框，完成。
  最终 56 条答案全部来自**同一个冻结 prompt**；`max_tokens` 只是预算上限（`run.max_tokens_used_counts = {4096:7, 16384:48, 32768:1}`）。
- **并发**：pass1=2 → pass2=3 → pass3=1。**全程 0 次 429、0 次重试、0 次 HTTP 失败**；无退避发生。
- **上报口径**：以「prompt 冻结、56 张答案都完整返回」的**最终 56 张**为主（§2 第一行）。中间态（55 张可评分、截断 salvage）单列作审计，**不是主数字**。

## 2. 结果（全 56，严格 JSON）

主口径：`eval_kimi_r865.json → full56`（class-agnostic container，conf 降序贪心 IoU≥.5，all-point 插值 AP50，与 `expand56_fusion_r817.py::ap50` 同实现；用旧 Kimi preds 复算得 .3157 作交叉校验）。

| 状态 | 可评分图 | AP50 | TP | preds | recall | precision | 平均框/图 | 说明 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **最终 pass3（主口径）** | **56/56** | **.4044** | **220** | **845** | .5011 | .2604 | 15.09 | `commons_245` 完整 207 框；56/56 strict JSON |
| pass2 后（16384，未含 commons_245） | 55/56 | .4270 | 215 | 638 | .4897 | .3370 | 11.39 | 缺 39 GT，AP 偏高 |
| pass2 截断框 salvage（仅诊断） | 56/56 | .4213 | 215 | 722 | .4897 | .2978 | 12.89 | 从截断 content 正则捞回 84 个完整框；非主口径 |
| 旧 Kimi 56 票（旧 prompt） | 56/56 | .3157 | 218 | 864 | .4966 | .2523 | 15.43 | 同 GT/同 `ap50()` 复算一致 |

- **完整解析成功 56/56 = 100%**（可评分）；HTTP 成功 56/56；`finish_reason=stop` 56/56。
- **补齐 `commons_245` 的代价**：TP +5（215→220），但 preds +207（638→845）→ AP 从 .427 回落到 **.404**。dense 图「多报」的 FP 会拉低 AP，这是这张图（GT 39）的真实表现，不做 cherry-pick。
- 旧 vs 新：AP **+0.0887**（相对 **+28.1%**），TP +2，recall +0.45 pp，precision +0.81 pp，preds −19。

## 3. 坐标诊断：Kimi 遵守「像素 xyxy」（与 ds 返 0–1000 不同）

`coord_diagnostics_r865.json`：

- **56/56 图**所有原始框坐标都落在编码图像像素范围内（`overflow = 0` 张）→ 判为 **pixel coords（prompt obeyed）**。
- 敏感性：若硬把坐标当作 0–1000 归一化解读，AP 仅 **.0024**（TP 10）→ 明显不适用。
- 7 张缩图映射回原图已生效（无越界、无零面积/非有限框被丢：`dropped_boxes_total=0`）：如 `labshield_164_head` 20/25 TP、`labshield_055_head` 18/19、`epa_big_piney_mercury_spill` 6/7、`epa_mercury_jars_above_sink` 5/8。
- 参考：同轮 ds latest/fast 与 qwen 都返 0–1000 归一化；Kimi 是唯一/少数按 prompt 用像素的模型之一。

## 4. 校准与误差结构

置信度分桶（对 845 框按 conf 分桶，贪心匹配 IoU≥.5 算 TP）：

| conf 桶 | n | TP | TP 率 |
|---|---:|---:|---:|
| ≥0.90 | 126 | 114 | **90.5%** |
| 0.70–0.90 | 259 | 76 | 29.3% |
| 0.50–0.70 | 255 | 27 | 10.6% |
| <0.50 | 205 | 3 | 1.5% |

- 高置信度可用（≥.9 九成准），**低置信度大量 FP**（<.5 的 205 框仅 3 TP）——AP 被这部分拖累。
- **空答案**：10 张 0 框，其中 **9 张 GT=0**（risk_154/163、extkimi_001/003/005/009/010、epaextra_007/011），只有 `commons_093`（GT=1）是真漏；15 张 tp=0 里 9 张是 GT=0。
- **GT≥10 的 13 张图 = 325/439 GT（74%），TP 152**：
  - 表现好：`risk_057` 35/40、`labshield_164_head` 20/25、`labshield_055_head` 18/19、`epa_chemicals_above_utensils` 13/14、`commons_345` 8/11、`commons_108` 10/20。
  - **dense 架是主要失分**：`commons_293` 20/81（preds 148）、`commons_245` 5/39（preds 207）、`commons_095` 5/24（preds 84）、`risk_111` 9/21（42）、`risk_164` 1/11（8）、`commons_321` 3/10（17）。
  - 典型：小瓶/细管格架逐瓶定位错位 → TP 少、FP 多；`commons_245` 甚至枚举了 207 框但只中 5 个 GT。

## 5. 局限（必须带着看）

1. **in-sample**：56 张（含 439 GT）已被多轮调参使用；本结果不是留出集估计，只是同尺横评。
2. **GT 是 AI 预标**（`merged_boxes_r786`），未人工确认；不是验收 gold。
3. **temp=0 不可用**：`k3.1-pro` 只允许 temp=1 → 单次采样，未做多票/方差估计；均值或会波动。
4. **max_tokens 分三档**（4096/16384/32768）且 7+1 张有重问；只影响是否截断，不改 prompt，但重问本身有选择偏差（只重问截断样本）。
5. **耗时长**：单请求 mean 88.75 s（p95 239 s）；全流程 43.5 min；64 次有效请求累计 API 响应 5915.8 s。Kimi 的隐藏 reasoning 占 completion 的绝大部分（225,326 / 264,313 tokens）。
6. **成本**：Kimi Code 套餐/网关无公开可核验单价 → 不折人民币；只报请求/token 量（按旧吞吐报告口径）。
7. 只跑单次、只看 bbox 任务（任务 B 风险盲评不在本报告范围）。

## 6. 文件清单（均在本目录）

| 文件 | 内容 |
|---|---|
| `REPORT.md` | 本报告 |
| `prompt_unified_r865.txt` | 冻结 prompt 全文（348 字符，sha256 f19fe5c3…） |
| `run_kimi_bbox_r865.py` | HTTP 批量 runner：urllib、并发 2/3/1、429/5xx 退避重试 3 次、断点续跑、解析、AP50、落盘 |
| `raw_responses_r865.jsonl` | 每条最终 API 记录 + 所有 attempt（含 56 条 400 temp 拒绝、pass1/2/3 全部记录：content、usage、latency、finish_reason、attempts） |
| `raw_responses_r865_pass1_4096.jsonl` | pass1 结束时快照（含 7 条 length 空 content） |
| `preds_kimi_r865.json` | 56 张预测框（原图像素 xyxy + conf + type；排序 conf 降序） |
| `eval_kimi_r865.json` | 主指标 full56、中间态 history、salvage 诊断、run 元数据、per_image、校准/计时/旧对照 |
| `coord_diagnostics_r865.json` | 坐标语系诊断 + 0–1000 敏感性 AP |
| `salvaged_preds_pass2_commons_245.json` | pass2 截断 content 捞回的 84 框（诊断） |
| `summary_row_kimi_r865.json` | 给 lead 汇总用的一行数字 + 文件路径 |
| `augment_eval_r865.py`, `diagnose_coords_r865.py` | 历史状态/salvage、坐标诊断脚本 |
| `run_log_r865.txt`, `progress_r865.json` | 运行日志与进度 |

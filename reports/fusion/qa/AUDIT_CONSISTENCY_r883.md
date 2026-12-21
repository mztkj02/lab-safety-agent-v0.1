# 口径 / 一致性审计 r883（只读）

- 审计员：`audit-consistency-r883`（只读；**未改任何代码、配置、测试或其它报告**，只写本文件；未 commit）
- 时间：2026-12-21 17:50–18:05 Asia/Shanghai
- 对照对象：**对外说**（README / SOFTWARE_README_r855 / MODEL_ACCESS_r873 / UX_CONTENT_r875 / OPS_r875 / GOALS_r879 / r802 HANDOFF）、**界面显示**（`app/server.py` 的 `MODEL_ACCURACY_STATIC`、`AI_OVERVIEW_STATIC` 与 `ui/index.html` 内置文案）、**配置默认值**（`.env`、`configs/llm_config.json`、`fusion_sources.json`、`model_registry.json`、`ux_copy_r875.json`、`prompt_templates.json`、`data/benchmark56/`）与**最新实测**（r833/r835/r837/r865/r871/r872/r878，及 r879/r881 的主链审计）。
- 方法：只读代码/配置/报告；用 `.venv` 复跑了 `pytest --collect-only -q tests`、`model_gateway.route(...)` 预览、`llm.describe_backend()`；**没有发任何模型请求、没有起服务、没有改配置**。
- 锚点（行号按此快照）：
  - `app/server.py` mtime `2026-12-21 17:35:43`，sha256 前 16 `FB3E9B1A4256B05E`，4,128 行
  - `ui/index.html` mtime `2026-12-21 17:48:50`，sha256 前 16 `4414103F582F2BEE`（期间被并行改过，引用行号已复核）
  - `configs/fusion_sources.json` sha 前 16 `4EBDBDFD7878248D`；`configs/model_registry.json` `EBE11D28A3C09E34`；`configs/ux_copy_r875.json` `1D0BE8F6FEC7A022`
  - `reports/fusion/SOFTWARE_README_r855.md` sha 前 16 `1D512866079AEF78`

## 0. 一句话结论

**共登记 28 条（P0 8 / P1 16 / P2 4）。** 「仅供参考 / 非验收 / NO-GO」这类**声明本身基本都在**（准确率表、AI 透明总览、首屏 honesty bar 都有），全仓也没发现正面写「验收通过 / 全部完成」的句子；**真正的冲突是数字和事实停在旧时点、旧尺**：

1. GUI 准确率表仍是 r838（08:42）的 **GT 439 旧尺**（没有 GT v2 .3984 行、没有旧尺作废标记，吞吐仍是 r831 mid 窗的 1.02/1.05）；
2. AI 透明总览、首屏接入卡/弹窗仍是 **82.44% / .3366 / 38.7% / 45%**、Kimi **0.232 req/s · 17.78s · 40 路**，并还写着「Kimi 仅做低比例复核」；
3. 模型网关/路由预览按旧的 `model_registry.json` 算出 **bbox primary = coco_yolo_ens**、risk 无候选，与当前四源默认（含 vlm_v3、kimi_vlm）和实际生效的 `glm-4v-flash` 都对不上；
4. 准确率表讲的是**离线实验**，而**在线分析实际是 `glm-4v-flash` + 硬编码 combined_precheck**，v3.1/union+zoom、bbox 融合、route 调度均未接（r881）；
5. README 系文档还带着旧测试数（2618 passed / 1 failed）、旧 oracle 口径（全 6 源 74.3%）、旧吞吐（1FPS 1.02）和若干已修复却仍写作「缺口」的条目。

---

## 1. 本审计采用的最新基准（canonical numbers）

| 指标 | 最新值 | 依据 |
|---|---|---|
| pilot15 容器框（含 Kimi 4 源 WBF，in-sample） | **.8451**，TP 63/71，preds 252 | `resident_optimizer/fusion/fusion_kimi_r836.md`；`fusion_sources.json` `exploratory_pilot15.search_best_ap50` |
| 56 张 · 旧 GT（439）含 Kimi 最佳 | **.4674**，TP 255/439，preds 1424（**旧尺；已被 GT v2 取代**） | `fusion_kimi_56_r837.md`；`gt_v2_r871.md` |
| 56 张 · 旧 GT +3px 外扩 | .4852（**旧尺红利**）；GT v2 下 **.3032**（TP 341）→ **不应启用** | `gt_v2_r871.md` §0 |
| 56 张 · GT v2（852 container，AI 重标、非 gold、非验收） | **.3984**，TP 446/852 | `bbox_methods_r871/gt_repair/gt_v2_r871.md` §0 |
| 56 张 GT v2 其它行 | v3-only **.2167**；Kimi-only **.2732**；无 Kimi r817 **.3390**；无 Kimi 重搜 **.3654**；52 clean **.6954**（不变） | `gt_v2_r871.md` §1.1 |
| Oracle | 旧 GT 8 源并集 326/439=**74.26%**；旧 GT 6 方法 302/439=**68.79%**；GT v2 6 方法 563/852=**66.08%** | `openvocab_big_r853.md` §5；`gt_v2_r871.md` §3 |
| 56 张统一 prompt 单模型 | Kimi **.4044**（TP 220，845 框）；DS latest **.1628**（TP 102）；DS fast **.1712**（TP 114） | `vlm_bench_r865/kimi/REPORT.md`、`ds/REPORT.md` |
| DS latest + 显式 0–1000 归一化措辞 | **.2360**，TP 132，preds 780 | `bbox_methods_r871/grid/REPORT.md` |
| CC 视觉专用 | Qwen3.8-Omni **.3049**（TP 179）/ nemotron-3.5-super-vl **.2391**（TP 147）/ DS-vision **.2202**（TP 124） | `vlm_bench_r865/cc_vision/TABLE_r872.md`、`REPORT.md` |
| 本地小模型 | qwen2.5vl:3b **.0117**（TP 13/439）；qwen3-vl:8b 仅小样本不作结论（17:35 轮 9/12 尝试、3 张 length 空响应，尚无汇总 eval） | `qwen_local/REPORT.md`；`local_big/REPORT.md`、`run_qwen3vl8b_12.log` |
| **当前 .env 模型**：glm-4v-flash bbox | **0.0000**，TP 0/439，preds 44，解析 44.64%（25/56 有有效框） | `qa/MODEL_BENCHMARK_r878.md` §0/§4.1 |
| GLM-4V-Flash 风险（v3.1 长 prompt） | 漏报 12/31=**38.71%**；阴性自动 FP 32/40=**80.0%** | `vlm_bench_r865/glm4v/REPORT.md` |
| 风险 r785 回溯 | v2 12/31=38.7%；v3 5/31=16.1%；v3.1 4/31=**12.9%**；v3.1∪v3.2 3/31=9.68%；union+zoom 2/31=**6.45%** | `v31_analysis_r814.md`；`e2e_union_r824.md`；`zoom_r833/r834/r839` |
| 吞吐 r831（旧 mid 窗） | w8 1.023、w16 1.046（w16 59/60 有 1 次 length）；r833 统一重算 **in_stream 两者均 0.980** | `throughput_v31_paced_long_r833.md` §2 |
| 吞吐 r833（最新主口径） | 90 帧 w24：**in_stream 1.000** / mid5 0.987 / **incl-tail 0.817**；p95 14.86s，max 27.10s；60 帧 w32：**1.041** / 0.875 | 同上 |
| 吞吐 r835（新的多摄证据） | 3 摄×1FPS、gated、16w：offered 3 FPS/180 帧，VLM 72 次 **1.207 次/s**，72/72 有效，到达→结果 p95 8.32s | `throughput_v31_multicam_r835.md` |
| Kimi 统一 prompt 耗时 | mean **88.75s**/请求、median 75.24、p95 239.26、max 286.63；**56/56 严格 JSON**；墙钟 2609s | `vlm_bench_r865/kimi/REPORT.md` |
| 当前实际生效模型 | **`glm-4v-flash` @ 智谱**（provider=openai，mode=api，base64）；`llm_config.json` 只是空 key 的 `gpt-4o-mini` 占位（env 优先） | `llm.describe_backend()` 实测；`FLOW_GAP_AUDIT_r881.md:103,113`；`EVIDENCE_AUDIT_r880.md:81` |
| 当前启用融合源 | deepseek_vlm 1.5 + owlv2 1.0 + vlm_v3 0.6 + kimi_vlm 1.0（WBF max / iou .46 / CN） | `configs/fusion_sources.json` |
| 测试 | 最近一次有记录的全量：**2623 passed, 2 skipped, 2 xfailed**（r861，12:38，52.15s）；17:5x `--collect-only -q tests` 收集 **2957** 项（本审计未复跑全量） | `small_gaps_r861_pytest_raw.txt`；本审计 collect |
| 完成度 | **62%**（r843 09:00 团队自评，非通过率）；r881 的「主链完整度≈60%」是另一个指标，不可混用 | `COMPLETION_SCORE_r843.md`；`FLOW_GAP_AUDIT_r881.md:18` |

---

## 2. 冲突 / 缺口清单（28 条：P0 8 / P1 16 / P2 4）

> P0＝对外数字错/自相矛盾，交付前必须改；P1＝过时/缺项，会误导或破坏可追溯；P2＝卫生/措辞。

### A. GUI「识别准确率（参考）」表（`app/server.py::MODEL_ACCURACY_STATIC`）

**A01 [P0] `app/server.py:280-281, 409-461` — 56 张组整组停在旧 GT 439 尺，无 GT v2 行、无「旧尺」标记。**
- 现在：`snapshot_at="2026-12-21T08:42:00+08:00"`、`refresh="r838"`；`confirmed56` 六行全部按 439 框；`kimi-fusion-confirmed56` 仍叫「r837 最新搜索」=46.74%（TP 255/439）；用 46.74% 作「56 张最新最佳」。
- 应为：旧 GT 439 的 .4674 只能标「旧尺（已被 GT v2 取代）」；必须新增 GT v2（852 框）行 **.3984（TP 446/852）**；并在 `confirmed56` 组标题/note 写「GT v2 为 AI 重标、非 gold、非验收；旧 439 尺与 GT v2 不可比」。
- 依据：`bbox_methods_r871/gt_repair/gt_v2_r871.md` §0/§1.1；`resident_optimizer/flow_integration/flow_gui_accuracy_staleness_r879.json`（该文件已把此缺口列为待修）；`RESIDENT_OPTIMIZER_r802_HANDOFF.md:129-131`。

**A02 [P0] `app/server.py:409-461` — 旧 GT 下的这些数字已被 GT v2 重评改写，表里没有对照。**
- 现在：v3 33.66% / Kimi-only 31.57% / 无 Kimi 重搜 42.90%（note 里 41.69%）/ 52 子集 47.94%·60.76%；整表没有 +3px .4852 或 GT v2 数字。
- 应为：GT v2 对照：v3 **.2167**、Kimi-only **.2732**、无 Kimi r817 **.3390**、无 Kimi 重搜 **.3654**、最佳 **.3984**；+3px 旧 .4852→GT v2 **.3032**（note 明写「+3px 外扩是旧坏 GT 红利，不应启用」）；oracle 6 方法 68.79%→**66.08%**。旧值保留时逐条标「旧 GT」。
- 依据：`gt_v2_r871.md` §0/§1.1/§3/§4；`SUMMARY_r871.md` 第 11 行。

**A03 [P1] `app/server.py:337-344, 427-433` — Kimi 单源只有 pilot15 旧 prompt 的 64.97%，缺 56 张统一 prompt 的 `.4044`（当前最强单模型）。**
- 现在：`vlm-kimi-pilot15` 值 64.97%，note 只写「kimi_vlm 单源；单源探索性」；`kimi-only-confirmed56` 是旧 prompt 的 31.57%。读者会把 64.97% 当成 Kimi 当前水平。
- 应为：保留 64.97% 时注明「pilot15 / 旧英文 prompt」；补 **56 张统一 prompt Kimi .4044（TP 220/439，preds 845，r865）** 行；旧 prompt 56 的 .3157 也标 prompt 版本。理想情况下把 bbox 行统一写「测试集 + prompt 版本 + GT 版本」。
- 依据：`vlm_bench_r865/kimi/REPORT.md` §0/§2；`fusion_kimi_56_r837.md`。

**A04 [P1] `app/server.py:322, 517-533` — 吞吐两行用的是 r831 的 mid 窗 FPS，且缺 r833/r835 的最新结果。**
- 现在：`60/60 · 1.02 FPS`（w8）、`59/60 · 1.05 FPS`（w16）；组标题写「paced 60 帧 @1FPS（r831）」。
- 应为：按 r833 统一主口径 in_stream，w8/w16 都是 **0.980**（mid5 才是 1.023/1.046；w16 1 次 length fail）；新增 90 帧 w24 **1.000**（incl-tail **0.817**，p95 14.86s，max 27.10s）、60 帧 w32 **1.041**（0.875）；可加 r835「3 摄×1FPS gated 16w：offered 3 FPS，VLM 1.207 次/s，72/72 有效」。组标题的 r831 要改为 r831–r835，并保留「非 SLA / 非准确率」。
- 依据：`throughput_v31_paced_long_r833.md` §0/§2；`throughput_v31_multicam_r835.md` §0。

**A05 [P1] `app/server.py:326-534` — 表里没有当前实际生效的 `glm-4v-flash`，也没有 r865/r871/r872 的新模型行。**
- 现在：23 行里没有 glm-4v-flash、没有 CC 视觉三模型、没有 DS .1628/.2360、没有 qwen2.5vl .0117、没有 GLM risk 38.7%/80%；而 `.env` 生效的正是 glm-4v-flash。
- 应为：至少补「当前模型实测：glm-4v-flash bbox AP50 0.0000（TP 0/439，44 框，解析 44.64%，r878）；风险 38.7%/80%（r865）」与一组「统一 prompt 单模型横评」（Kimi .4044 / Qwen3.8-Omni .3049 / nemotron .2391 / DS-vision .2202 / DS latest .1628（归一化 .2360）/ qwen2.5vl .0117）；并注明「只测了 bbox 或只测了风险、口径不同」。
- 依据：`qa/MODEL_BENCHMARK_r878.md` §0；`vlm_bench_r865/cc_vision/TABLE_r872.md`；`vlm_bench_r865/ds/REPORT.md`；`bbox_methods_r871/grid/REPORT.md`。

**A06 [P2] `app/server.py:280-281, 535-554` — 快照元数据与 `key_reports` 也是旧的；无 `gt` 字段/无 oracle 行。**
- 现在：`key_reports` 17 条止于 r840 前后，无 r865/r871/r872/r878；返回值无 `gt_version`/`ruler`；oracle 不在表内。
- 应为：补 `gt_version`（old439 / gt_v2_852 / n/a）、补 oracle 行并标 8 源/6 方法；`key_reports` 增 `vlm_bench_r865/`、`bbox_methods_r871/gt_repair/gt_v2_r871.md`、`qa/MODEL_BENCHMARK_r878.md`、`throughput_v31_paced_long_r833.md`、`throughput_v31_multicam_r835.md`。
- 依据：`MODEL_ACCURACY_STATIC`；`gt_v2_r871.md`；`openvocab_big_r853.md` §5。

### B. AI 透明总览 / 首屏 / 弹窗

**B01 [P0] `app/server.py:189-274` — `AI_OVERVIEW_STATIC` 整体停在 r810 时点（snapshot 00:42），旧数字/旧 Kimi 政策/旧报告。**
- 现在（逐行）：
  - `:203` 「56 图 / 439 容器框」— 旧尺，无 GT v2 852；
  - `:210` 「2 类 mAP50 82.44%；容器 69.23%，热源 95.65%」、`:211` 「VLM v3 · 56 张 0.3366」；
  - `:227-230` 风险只列 v2：38.7% / 45% / 12-29-30 / 9 个静默漏；
  - `:234-238` 「r809 带图 API 探针」：Kimi 0.232 req/s、17.78s、28/32、40 路；DeepSeek 2.440 FPS/2.334s；
  - `:254` known_issue「56 张确认仅 0.3366」；`:261` next_step「Kimi 仅做低比例复核」；
  - `:266-272` key_reports 全是 r808/r809 旧报告。
- 应为：改为最新 canonical：pilot15 .8451 / 56 张旧 GT .4674→GT v2 .3984 / 风险 union+zoom 6.45%（r785 回溯）/ Kimi .4044 / 单模型横评 / r833+r835 吞吐；Kimi 已授权纳入默认融合；补 r865/r871/r872/r878 报告；更根本的是让 `/api/ai_overview` 复用 `MODEL_ACCURACY_STATIC` 或同一份数据源，避免两处再漂。
- 依据：`flow_gui_accuracy_staleness_r879.json`；`RESIDENT_OPTIMIZER_r802_HANDOFF.md:129-131`；`throughput_v31_paced_long_r833.md`；`vlm_bench_r865/`。

**B02 [P0] `app/server.py:261, 1666`（以及 `:261` 所在 next_steps）— 还写「Kimi 仅做低比例复核」，与「Kimi 已授权纳入默认融合」冲突。**
- 现在：`:261`「…Kimi 仅做低比例复核」；`:1666` Kimi 推荐 note「全帧带图请求较慢，建议低比例复核或离线精标」。
- 应为：写成「Kimi 已于 2026-12-21 授权并纳入默认 4 源 bbox 融合（离线融合 weight 1.0）；实时全帧带图仍慢，在线全帧只建议低比例/离线精标」。两句要分开：授权 ≠ 在线全帧推荐。
- 依据：`app/server.py:291-302`（Kimi policy）、`configs/fusion_sources.json:4`、`RESIDENT_OPTIMIZER_r802_HANDOFF.md:114-116`。

**B03 [P1] `ui/index.html:916, 1402` — 首屏接入卡与「接入指引」弹窗仍印旧数字（与 r838 表同源），而 `UX_COPY`（`:1585`）已是新数字；同一页面两套口径。**
- 现在：`:916`「容器 AP50 69.2% · 热源 95.7% · mAP50 82.4%；56 张独立确认 0.3366（未站住）；COCO YOLO 0.5665」；`:1402` 再加「风险回放保守漏报 38.7%、阴性自动误报 45%」。
- 应为：换成 canonical：pilot15 .8451（含 Kimi，in-sample）；56 张 GT v2 .3984（旧 GT .4674）；风险 union+zoom 6.45%（r785 回溯，非独立）；并保留「探索性 / 非验收」。`aiGuide` 弹窗那句来自 `AI_OVERVIEW_STATIC` 之外的手写 HTML，要单改。
- 依据：`ui/index.html:916,1402` vs `:1585,1741-1742`；`fusion_kimi_r836.md`；`gt_v2_r871.md`。

**B04 [P2] `ui/index.html:893, 1290-1292` — 首屏 CTA「用推荐模型（CommandCode DeepSeek V4.1 Flash）」与推荐卡只写「三档参考/探索性/仅供参考」，没有「非验收」字样（NO-GO 在下面的 honesty bar）。**
- 现在：CTA 只写「用推荐模型」；推荐卡 `标框 AP50 0.1628（探索性）`；没有「非验收」二字（`UX_COPY.model_caveat` 只写「仅供参考」）。
- 应为：CTA 改「用参考推荐模型（探索性·非验收）」，`model_caveat` 补「非验收」；或在卡片区加同一行「全部为小样本探索性结果，非验收」。
- 依据：`ui/index.html:893,1290-1292,4196-4214`；`configs/ux_copy_r875.json:500-502`。注：首屏 `#honestyBar`（`:897-904`）已有 NO-GO，准确率弹窗也都有免责声明——不是缺声明，是「推荐」语境下少了非验收二字。

### C. 配置 / 模型网关 / 路由预览

**C01 [P0] `configs/model_registry.json:3-4, 25-27, 72-74, 156-158, 198-200` — 与 `fusion_sources.json` 不对齐（自己第 4 行却声称 aligned），并缺两个默认源。**
- 现在（`updated_at=2026-12-21T01:53:23+08:00`，6 条）：`deepseek_vlm` enabled true / weight **1.0**（fusion 是 1.5）；`coco_yolo_ens` enabled **true** / .4（fusion 是 **false**）；`grounding_dino` enabled **true** / .5（fusion 是 **false**）；`owlv2` enabled true / **0.7**（fusion 是 **1.0**）；**没有 `vlm_v3`、没有 `kimi_vlm` 条目**；`deepseek_vlm.last_health=needs_key`（`COMMANDCODE_API_KEY` 未设置）。
- 应为：按 `fusion_sources.json` 重建内置 4 源（deepseek_vlm 1.5、owlv2 1.0、vlm_v3 0.6、kimi_vlm 1.0；coco/dino false），补 vlm_v3/kimi_vlm 条目；`updated_at` 更新；要么删掉「与 fusion_sources 对齐」的声称，要么真正做到并加测试断言。
- 依据：`configs/model_registry.json` 全文；`configs/fusion_sources.json:4` + 各 `enabled/weight`；本审计 `model_gateway.route()` 实测；`FLOW_GAP_AUDIT_r881.md:103`。

**C02 [P0] `app/server.py:2994-3060` — 由旧 registry 生成的 `route_preview` 与当前默认/实际生效模型都不一致（用户会在「模型网关」页看到错误的候选顺序）。**
- 本审计实跑 `model_gateway.route(...)`（registry=当前 `model_registry.json`）结果：
  - `bbox / auto`：primary=**coco_yolo_ens**；candidates=[coco_yolo_ens, grounding_dino, owlv2]；`deepseek_vlm` 被 excluded（needs_key）；无 vlm_v3/kimi_vlm；
  - `bbox / local_only`：同上；
  - `risk / auto`：primary=**None**、candidates=**[]**；`local_fusion_sources`=[coco_yolo_ens, grounding_dino, owlv2]；
  - `risk / local_only`：同上；
  - 当前实际生效是 `.env` 的 **glm-4v-flash**（不在 registry），当前融合默认是 **deepseek_vlm+owlv2+vlm_v3+kimi_vlm**。
- 应为：C01 修好后重新生成；并让网关页显式显示「当前实际生效：glm-4v-flash（单模型直连，未走 route）」；在 `route()` 真接主链（r881 §5 P1）之前，给 route_preview 加显著「非实际调用；当前 registry 与 fusion/生效配置不一致（r883）」提示。`notes` 现在只说「不是实际调用」，没说不一致。
- 依据：本审计 `model_gateway.route` 实跑输出；`FLOW_GAP_AUDIT_r881.md:17,73,89,103`；`app/server.py:3044-3060`。

**C03 [P1] `configs/fusion_sources.json:4, 426-455` — `kimi_56_gap` 说 56 张 Kimi 票不完整 / 未做 56 含 Kimi 融合，与 r837 的 56/56 完成相反。**
- 现在：第 4 行「56 张 Kimi 票不完整，未做 56 含 Kimi 融合」；`kimi_56_gap.status="incomplete"`、`can_compute_56_kimi_fusion=false`、`covered=51`、missing 5、`boxes=606`、`zero_box=10`；`updated_at` 07:56。
- 应为：删/改 `kimi_56_gap` 为完成态：**56/56、864 框；Kimi-only 56 .3157；含 Kimi 最佳 .4674（旧 GT）/ GT v2 .3984；统一 prompt Kimi .4044**；描述加入 r837 + r865；更新 `updated_at`。`exploratory_pilot15` 里 `r836_kimi_search` 也建议补 r837 指针。
- 依据：`fusion_kimi_56_r837.md`；`gt_v2_r871.md`；`vlm_bench_r865/kimi/REPORT.md`。

**C04 [P1] `configs/ux_copy_r875.json:435, 483-494` 与 `ui/index.html:1724` — Kimi 延迟/吞吐与 glm 命中数还是旧数。**
- 现在：glm「56 张只命中 1 个框」；Kimi `requests_per_s=0.232`、`avg_latency_s=17.8`、`json_complete="32 次请求里 28 次回完整格式"`、`全帧 1 FPS 按线性外推需约 40 路`。
- 应为：glm → 「56 张 TP 0/439、44 个框、解析 44.64%（r878）」；Kimi → 统一 prompt **mean 88.75s/请求（≈0.0113 req/s）**、**56/56 严格 JSON**、墙钟 2609s；1 FPS 线性外推至少 **~89 路**（p95 239s 更差；未计安全系数），不是 40 路。旧 0.232/17.8/28-of-32 是 r809 的另一套 prompt/探针，不能再当 Kimi 统一 prompt 的延迟。
- 依据：`qa/MODEL_BENCHMARK_r878.md` §0；`vlm_bench_r865/kimi/REPORT.md` §0/§1。

**C05 [P1] `configs/ux_copy_r875.json:453-471, 490, 501` — DeepSeek 卡片把三套不同口径塞进一个 `measured`：「bbox .1628 / 风险漏报 12.9% / 2.44 FPS、2.3s」；并列「8 路并发扛得住」。**
- 现在：`.1628` 是 r865 统一 prompt bbox；`.129` 是 v3.1 风险旧 prompt；`2.44 FPS/2.3s` 是 r809 短风险 prompt；三个不是同一轮/同一任务。`model_combo_advice`「DeepSeek 打底 + Kimi 复看」也没提 Kimi 已进默认融合。
- 应为：每项加来源/口径（bbox=r865 统一 prompt 56 张；风险=v3.1 r785 回溯；吞吐=r809 短风险 prompt 8 路 24 帧）；或从模型推荐卡移除吞吐/风险；`model_combo_advice` 改为「当前默认离线 bbox 融合已含 Kimi；若想省 token：DS 初筛 + Kimi 复看」。
- 依据：`vlm_bench_r865/ds/REPORT.md`；`vlm_bench_r865/glm4v/REPORT.md`；`throughput_r809.md`；`fusion_sources.json`。

**C06 [P1] `data/benchmark56/benchmark.json`（`counts_by_label.container=439`）+ `src/model_benchmark_r878.py` + `qa/MODEL_BENCHMARK_r878.md` §0/§7 — 新「模型评测」只认旧 GT 439，没有 GT v2 852。**
- 现在：r878 引擎全文写「56 张 / 439 container GT（r786 AI 预标）」，`data/benchmark56/README.md` 也是 439；`load_bench()` 只读该包。r878 的 glm AP50=0 是在旧尺上，无法与 GT v2 .3984 横比。
- 应为：`data/benchmark56` 增补 `gt_v2_56.json`（852）或加 `gt_version` 开关；`run_model_benchmark` 结果写 `gt_version` 并报两套 AP50（至少旧 439 + GT v2）；文档注明「当前基准默认旧 GT，GT v2 不可直接比」。
- 依据：`qa/BENCHMARK56_PACK_r878.md` §1/§5；`gt_v2_r871.md` §0。

**C07 [P2] `.env` vs `configs/llm_config.json` — 生效 glm-4v-flash，但 config 里是空 key 的 `gpt-4o-mini` 占位（潜在切换）。**
- 现在：`.env` = 智谱 glm-4v-flash（5 键）；`llm_config.json` = `provider: openai, base_url: https://api.openai.com/v1, model: gpt-4o-mini, api_key: ""`。当前 env 优先 → 生效 glm（实测）。若用户打开 override_env 或换环境丢 `.env`，会静默变成 gpt-4o-mini → 无 key → mock。
- 应为：把 `llm_config.json` 同步为当前 zhipu/glm-4v-flash（key 仍留空由用户填）或加注释「此文件是占位，当前生效以 `.env` 为准」；`doctor` 明确列出生效来源。
- 依据：`.env`（已掩码）；`configs/llm_config.json`；`llm.describe_backend()`；`EVIDENCE_AUDIT_r880.md:81`；`OPS_r875.md:163-166`。

### D. 文档

**D01 [P1] `reports/fusion/SOFTWARE_README_r855.md:142-146, 188-191` — 测试数/失败项已过时。**
- 现在：「最终全量 **2618 passed, 1 failed**, 2 skipped, 2 xfailed，42.07s；唯一失败 test_prelabel_guard_self_test」；§10.3 仍把它列成「已知缺口 / 既有问题」；开头「r855」时点。
- 应为：最近全量 **2623 passed, 2 skipped, 2 xfailed**（r861，12:38，`small_gaps_r861_pytest_raw.txt`）；r861 已修 `test_prelabel_guard_self_test`（`tests/test_prelabel_guard.py` 5 passed、`--self-test` OK）；17:5x 收集数 **2957**（因 r862–r882 增测；交付前最好再跑一次全量并写准确数）。§10.3 删除或改「r861 已修」。
- 依据：`small_gaps_r861_pytest_raw.txt` 尾行；`SMALL_GAPS_r861.md:15,79-93`；本审计 `--collect-only`。

**D02 [P0] `reports/fusion/SOFTWARE_README_r855.md:174, 185` — 主说明书仍把旧 GT .4674 当「当前最好证据」，且「全 6 源 oracle 74.3%」口径错。**
- 现在：`:174`「56 张 in-sample **.4674**、剔坏 GT 后 52 张 .6954；…全 **6 源** oracle 覆盖（IoU≥.5）天花板仅 **74.3%**」；`:185`「56 张上限 74.3%」。
- 应为：写「旧 GT 439：.4674（in-sample，旧尺）；GT v2 852：**.3984**（TP 446/852）；+3px 旧 .4852→GT v2 .3032（不应启用）；oracle：旧 GT 8 源并集 74.26%（不是 6 源）、6 方法 68.79%→GT v2 **66.08%**；52 clean .6954 不变」。
- 依据：`gt_v2_r871.md` §0/§1/§3；`openvocab_big_r853.md` §5；`SUMMARY_r871.md`。

**D03 [P1] `reports/fusion/SOFTWARE_README_r855.md:94, 186-198` — §10「已知缺口」多条已被 r861/r873/r875 修掉，仍写作现状；`api_only` 预览并不存在。**
- 现在：`:94`「预览 auto / local_only / **api_only** 路由候选顺序」→ `route_preview` 实际只有 tasks=[bbox,risk]、policies=[**auto, local_only**]（`app/server.py:3050-3051`）；`:192`「缺 `start_gui.ps1`」→ 已存在且 tracked；`:193`「无仓库级 `LICENSE`」「`configs/fusion_sources.json`、`configs/model_registry.json` 未入库」→ 三者均已 tracked（`git ls-files` 验证）；`:197`「git status 1047 项」→ 现在 2341（`--short`）/ 27512（`-uall`）。
- 应为：§10 加「r855 时点；后续已修：…」或直接更新；`api_only` 要么实现预览，要么删除；git status 数字别写死（或删）。
- 依据：`app/server.py:3050-3051`；`git ls-files --error-unmatch start_gui.ps1 LICENSE configs/fusion_sources.json`；本审计 git status；`OPS_r875.md`。

**D04 [P1] `README.md:3, 12-22` — 头部仍称 SOFTWARE_README「r855 最新」；「当前版本」还是 2026-12-18。**
- 现在：`:3`「软件使用说明（r855 最新）」；`:12-22`「当前版本（2026-12-18，持续迭代）」列的是 9.711 FPS、0.9859、blind_v1 42.1% 等 12-18 内容，无 Kimi 授权 / GT v2 / r878 模型评测 / r881 主链。
- 应为：把「最新」改成文档索引（SOFTWARE_README_r855 + MODEL_ACCESS_r873 + UX_CONTENT_r875 + OPS_r875 + GOALS_r879）；把 12-21 的状态块补上（NO-GO 不变；Kimi 已授权并入默认融合；GT v2 .3984；当前 .env=glm-4v-flash；主链与离线实验的区别）；旧正文继续保留「历史记录」标识（`:5` 已有）。
- 依据：文件现状；`GOALS_r879.md`；`RESIDENT_OPTIMIZER_r802_HANDOFF.md:114-116`。

**D05 [P1] `docs/MODEL_ACCESS_r873.md:157, 190, 192, 194, 196` — 表格里 5 处数字/口径错或过时。**
- `:157`「YOLO 集成 … **56 张**容器 AP50 约 0.5665」→ 0.5665 是 **pilot15**（TP 58/71）；写「pilot15 容器 AP50」。
- `:190`「Kimi 56 张融合（**w=.5**）0.4674」→ r837 best 配方是 **v3 .45 + yoloWBF .40 + owl .10 + kimi 1.00**（WBF avg / iou .38 / CN）；且 .4674 是旧 GT，GT v2=.3984。
- `:192`「DeepSeek latest … 同仓库 **0–1000 归一化 prompt**」→ .1628 是 r865 统一 prompt（像素措辞）；显式 0–1000 的那行是 **.2360（TP 132）**，应单列并改注释。
- `:194`「qwen3-vl:8b 仅 **12 张**小样本」→ 17:35 轮只尝试 9/12（6 stop-json、3 length 空），尚无汇总 eval；写「尝试 9/12、样本太小不作结论」。
- `:196`「glm-4v-flash | 0.0000 | **1** | 56 张只命中 1 个框」→ r878：**TP 0/439、44 个框、解析 44.64%**；TP 写 **0**。
- 另：§5 应补 CC 视觉三模型（.3049/.2391/.2202）、DS .2360、GT v2 与 `.3984`、+3px 的 .3032 警告。
- 依据：`openvocab_big_r853.md` §5；`fusion_kimi_56_r837.md`；`vlm_bench_r865/ds/REPORT.md`；`grid/REPORT.md`；`local_big/run_qwen3vl8b_12.log`；`qa/MODEL_BENCHMARK_r878.md`。

**D06 [P1] `docs/UX_CONTENT_r875.md:308, 330, 445-452` — 与 C04 同源的旧数字，另加「事实来源」表引用对不上。**
- `:308`「glm … 56 张只命中 1 个框」→ TP 0/439、44 框、解析 44.64%。
- `:330`「0.232 请求/秒、17.8 秒、32 次里 28 次、40 路」→ 88.75s 均值、56/56、~89 路（C04）。
- `:448`「…+3px .4852 / GT v2 .3984；pilot15 .8451」出处写「`docs/MODEL_ACCESS_r873.md` §5」——该文没有 GT v2/.4852；`:451`「1FPS paced 60 帧 8 路 1.02 FPS | 同上」——MODEL_ACCESS §5 没有吞吐；且 1.02 是 mid5（in_stream .980；最新 w24 1.000/含尾 .817）。改为 `gt_v2_r871.md`、`throughput_v31_paced_long_r833.md`/`r835.md`。`:448` 并排 .4852 与 .3984 未写「+3px 在 GT v2 崩到 .3032、不应启用」。
- 依据：`docs/UX_CONTENT_r875.md` 自身表格；`MODEL_ACCESS_r873.md` §5 全文；`gt_v2_r871.md`；`r833`。

**D07 [P1] `reports/fusion/GOALS_r879.md:9` — 同一句里「独立 56 张 .4674(in-sample)」自相矛盾；oracle 区间与 1FPS 用了旧数。**
- 现在：「bbox **独立** 56 张 .4674(in-sample)/+3px .4852 / GTv2 .3984；oracle **66–74%**；…**1FPS paced 1.02**」。
- 应为：「bbox 56 张 GT v2 诊断 **.3984**（旧 GT 439 .4674，in-sample；非独立验收）；+3px 旧 .4852→GT v2 .3032（不应启用）；oracle：旧 8 源 74.26% / GT v2 6 方法 66.08%；1FPS paced w24 in_stream **1.000**（含尾 .817，p95 14.86s）/ w32 1.041；r835 3 摄 gated 1.207 VLM/s」。
- 依据：`gt_v2_r871.md`；`openvocab_big_r853.md`；`r833`；`r835`。

**D08 [P1] `reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md:86, 101, 127` 与同文 `:114-116` 自相矛盾（Kimi 授权前后混写；+3px 建议已作废）。**
- 现在：`:84`「bbox / 融合（无Kimi、无自训）」、`:86`「Kimi .6497（**不进默认融合**）」、`:101`「Kimi可用但**别在融合里用**」；`:114-116` 又写「Kimi 已获授权…默认配置已含 Kimi…56 票补齐」；`:127` 建议「①bbox 唯一有信号=框外扩+2~3px（.4674→.4838）→ 在fresh60预注册复验是否泛化」。
- 应为：给 `:84-101` 加「（r836 前旧时点，已被 :114-116 取代）」；`:127` 改为「GT v2 下 +3px 使 .3984→.3032（−9.52pp），不应启用」。
- 依据：`gt_v2_r871.md` §0/§4（「+3px 应关闭」）。

**D09 [P2] `docs/OPS_r875.md:7` —「旧文档（…docs/模型接入说明.md）仍然有效」与 README 的「旧版」定位冲突。**
- 现在：OPS 说旧《模型接入说明》仍然有效；README:246+ 说「完整接入说明见 MODEL_ACCESS_r873；旧版：模型接入说明」。
- 应为：改为「以 `docs/MODEL_ACCESS_r873.md` 为准；《模型接入说明.md》仅历史参考」。
- 依据：`docs/OPS_r875.md:7`；`README.md:246-258`。

### E. 口径 / 声明缺口（不是错数字，但会让读者误读）

**E01 [P0] 全表 / 全 AI 总览没有说明「这些是离线实验，不是当前在线主链」——而在线实际是 glm-4v-flash + 硬编码 prompt。**
- 现在：GUI 表头/脚注只说「测试集/口径不同、pilot15 in-sample、56 张 AI GT、r785 回溯、r831 单 key」；读者会自然以为 `/api/analyze` 也走 v3.1、union+zoom、`get_llm()` 走 4 源融合。AI 总览也把 v3.1/union+zoom、bbox 融合、r835 当「当前能力」陈列。
- 事实（`FLOW_GAP_AUDIT_r881.md`）：`/api/analyze` 是 `.env` 的 **glm-4v-flash（单模型直连）**；感知 prompt 是 `agents.py:310` 硬编码 combined_precheck；**v3.1/v3.2 不生效**（`r881:70`）；**bbox fusion 推理不在线，只在线管配置**（`r881:73`）；`route()` 只在 `/api/gateway_status` 预览（`r881:17,89`）；`model_dispatcher_r880`、`mainpath_orchestrator_r788`、union/zoom、`ppe_zoom`（默认关）均未接（`r881:50,70,73,83`）；主链完整度 ≈60%（`r881:18`）。
- 应为：在准确率表顶部/脚注与 AI 总览各加一句（或由 API 下发 `applies_to` 字段）：「**表内 bbox 融合、v3.1/union+zoom、r833/r835 吞吐均为离线评测；当前在线 `/api/analyze` 是 `.env` 配置的 glm-4v-flash + combined_precheck 硬编码 prompt，未接调度/融合/union/zoom；本表不代表在线效果**」。同时 `docs/` 与 `UX_CONTENT` 里「当前模型/推荐模型」不要暗示在线已用这些源。
- 依据：`reports/fusion/qa/FLOW_GAP_AUDIT_r881.md:17-18,50,70,73,83,89,103,113,162`；`reports/fusion/resident_optimizer/FLOW_STATUS.md:45`；`app/server.py` route_preview 仅预览。

**E02 [P1] `reports/fusion/SOFTWARE_README_r855.md:131, 177` —「复核闭环经审计 PASS」措辞过宽；r881 说复核是「实」但不驱动告警/不自动建队列。**
- 现在：`:131`「复核/回滚的审计链已过独立复核（r852）…不要把它当『全链路审计已验收』」（后半句有保留）；`:177`「防抖、ledger/hash 链、运行时与持久层回滚、**复核闭环（r841）经审计 PASS**」。
- 应为：改成「复核写入链（事件复核、撤销、ledger 镜像、自进化草案）经审计 PASS；**复核结果不驱动告警/不重跑/不自动入队，属有界复核**（r881:17,50,73-74）；r788 人审队列与检测级账本未接；不称全链闭环」。
- 依据：`FLOW_GAP_AUDIT_r881.md:17,50,73-74,166-171,174`；`EVIDENCE_AUDIT_r880.md`。

---

## 3. 需要改的清单（文件:行 → 改成什么）

> 按修改顺序排（先改数据源/配置，再改界面，再改文档与测试）。表内「A0x」指向上面条目。

| # | 文件:行 | 改成什么 |
|---|---|---|
| 1 | `app/server.py:280-281` | `snapshot_at` 更新到本轮；`refresh` 改为新轮次（如 `r883`）；补 `gt_versions` / `ruler` 说明与 `applies_to`（E01）。 |
| 2 | `app/server.py:409-461` | `confirmed56` 组：旧 GT 439 行全部标「旧 GT · 已过时」；新增 GT v2 852 行：最佳 .3984（TP 446/852）、v3 .2167、Kimi-only .2732、无 Kimi .3390/.3654；+3px 写「旧 .4852→GT v2 .3032，不应启用」；补 Kimi 统一 prompt .4044 行（A01/A02/A03）。 |
| 3 | `app/server.py:517-533, 322` | w8/w16 改报 in_stream .980（注明 mid5 1.023/1.046）；新增 w24 90 帧 1.000 / incl-tail .817 / p95 14.86s、w32 1.041 / .875、r835 3 摄 gated；组标题 r831→r831–r835（A04）。 |
| 4 | `app/server.py:326-534` | 补「当前模型实测」：glm-4v-flash bbox 0.0000（TP0/439、44 框、解析 44.64%，r878）+ 风险 38.7%/80%（r865）；补统一 prompt 横评行（Kimi .4044、Qwen3.8-Omni .3049、nemotron .2391、DS-vision .2202、DS latest .1628、归一化 .2360、qwen2.5vl .0117）；补 oracle 行（A05/A06）。 |
| 5 | `app/server.py:189-274` | `AI_OVERVIEW_STATIC` 按第 1 节 canonical 重写（或复用 `MODEL_ACCURACY_STATIC` 的数据）：:203 改 852/旧439；:210-211 改 .8451/.4674→.3984；:227-230 改 union+zoom 6.45% 等；:237 改 r833/r835；:254/:261/:266-272 同步；:261「Kimi 仅低比例」→ B02 措辞。 |
| 6 | `app/server.py:1666` | Kimi note 改为「已授权并纳入默认离线 bbox 融合；实时全帧带图慢，仅建议低比例/离线精标」（B02）。 |
| 7 | `configs/model_registry.json:3-4` 及 `deepseek_vlm`/`coco_yolo_ens`/`grounding_dino`/`owlv2` 条目 | 补齐 `vlm_v3`、`kimi_vlm`；`deepseek_vlm.weight_for_fusion` 1.0→1.5；`coco_yolo_ens.enabled` true→false；`grounding_dino.enabled` true→false；`owlv2` 0.7→1.0；更新 `updated_at`；`description` 与实际一致（C01）；或显式写明「本表不是 fusion 数据源」。 |
| 8 | `app/server.py:2994-3060` | registry 更新后重算 route_preview；页面加「当前生效：glm-4v-flash（单模型直连，未走 route）」；`notes` 加「registry 与 fusion/生效配置可能不一致，本预览非实际调用」（C02）。 |
| 9 | `configs/fusion_sources.json:3-4, 426-455` | 删「56 张 Kimi 票不完整，未做 56 含 Kimi 融合」；`kimi_56_gap`→完成态（56/56、864 框、.3157/.4674/GTv2 .3984）；description 补 r837+r865；`updated_at` 更新（C03）。 |
| 10 | `configs/ux_copy_r875.json:435, 483-494`、`ui/index.html:1724` | glm 文案→「56 张 TP 0/439、44 框、解析 44.64%」；Kimi→「mean 88.75s、56/56 严格 JSON、墙钟 2609s、1FPS 约需 89 路（外推）」；删 17.8/0.232/28-of-32/40 路（C04）。 |
| 11 | `configs/ux_copy_r875.json:453-471, 501` | DeepSeek 卡片每项加口径来源（bbox r865 / 风险 v3.1 / 吞吐 r809 短风险 prompt）；`model_combo_advice` 对齐「Kimi 已进默认融合」（C05）。 |
| 12 | `ui/index.html:916, 1402` | 旧 82.4/.3366/38.7/45 换成：pilot15 .8451（in-sample）、56 张 GT v2 .3984（旧 GT .4674）、union+zoom 6.45%、Kimi .4044 / DS .1628 等；保留「探索性/非验收」（B03）。 |
| 13 | `ui/index.html:893, 1290-1292` | CTA/卡片加「参考」「非验收」；`model_caveat` 补「非验收」（B04）。 |
| 14 | `data/benchmark56/*`、`src/model_benchmark_r878.py`、`qa/MODEL_BENCHMARK_r878.md` | 加 GT v2 852 或 `gt_version`；r878 结果与文档标「当前默认旧 GT 439，与 GT v2 不可比」（C06）。 |
| 15 | `configs/llm_config.json` | 同步为 zhipu/glm-4v-flash（key 空）或注明占位/当前生效以 .env 为准（C07）。 |
| 16 | `reports/fusion/SOFTWARE_README_r855.md:143-146, 188-191` | 2623 passed / 2 skipped / 2 xfailed（r861，12:38）；当前 collect 2957；`test_prelabel_guard` 已于 r861 修复（D01）。 |
| 17 | `reports/fusion/SOFTWARE_README_r855.md:174, 185` | 旧 GT .4674→标旧尺；加 GT v2 .3984、+3px .3032 警告、oracle 8 源 74.26% / 6 方法 68.79%→66.08%（D02）。 |
| 18 | `reports/fusion/SOFTWARE_README_r855.md:94, 186-198` | 删「api_only 预览」或实现；删「缺 start_gui.ps1 / 无 LICENSE / configs 未入库」；git status 数不写死；§10 标「r855 时点，后续更新见 r861/r875/r881」（D03）。 |
| 19 | `README.md:3, 12-22` | 「r855 最新」→ 文档索引；「当前版本 12-18」后补 12-21 状态块（Kimi 授权、GT v2 .3984、.env glm、r881 主链边界）（D04）。 |
| 20 | `docs/MODEL_ACCESS_r873.md:157, 190, 192, 194, 196` + §5 | 见 D05 逐项；补 CC 三模型 / .2360 / GT v2 .3984 / +3px .3032。 |
| 21 | `docs/UX_CONTENT_r875.md:308, 330, 448-451` | 见 D06（glm 0 TP、Kimi 88.75s/56-of-56/89 路、来源改 r871/r833/r835、+3px 注 .3032）。 |
| 22 | `reports/fusion/GOALS_r879.md:9` | 去「独立」；写 GT v2 .3984（旧 .4674 in-sample）；oracle 74.26/66.08；1FPS w24 1.000（含尾 .817）；r835（D07）。 |
| 23 | `reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md:84-101, 127` | 标「r836 前旧时点」；:127 +3px 改「GT v2 已否，.3984→.3032，不应启用」（D08）。 |
| 24 | `docs/OPS_r875.md:7` | 旧《模型接入说明》→「以 MODEL_ACCESS_r873 为准，旧文仅历史参考」（D09）。 |
| 25 | `reports/fusion/SOFTWARE_README_r855.md:131, 177` | 「复核闭环」→「有界复核写入链；不驱动告警/不自动入队；非全链闭环（r881）」（E02）。 |
| 26 | 测试（改表前先改断言） | `tests/test_gui_model_accuracy_r816.py:125-130,150-170` 与 `tests/test_gui_refresh_r838.py:96,127-132,168-170,231`（旧数字/`refresh=="r838"`）；`tests/test_gui_ai_transparency_r810.py:66-70,195`（82.44/.3366/0.232/2.440 等）；改 `ux_copy_r875.json` 后需重生成 `ui/index.html:1469-1784` 内嵌 `UX_COPY` 快照（`tests/test_ux_frontdoor_r877.py:245-267` 校验一致性；该 HTML 正被并行修改，行号可能再漂）。 |

> 注：表序号 2–5 改完要同步改「23 行/4 组」相关的断言与 `reports` 计数（现有 23 行；新增 GT v2/单模型行后会变）。

---

## 4. 复核通过 / 不算冲突的项（避免误报）

- **`.8155` 旧值已不在表里**：全表 grep 无 `81.55/.8155`；仅 `app/server.py:396` note 写「旧 81.55% 口径已被取代」——可保留。
- **`pilot15 .8451`** 与 r836 一致（TP63/71、preds252、in-sample）；表/`fusion_sources.json`/`fusion_kimi_r836.md` 三处一致。
- **风险 5 行**（38.7% / 16.1% / 12.9% / 9.68% / 6.45%）与 r814/r820/r823/r833/r834/r839 逐一对上；`union+zoom 6.45%（2/31）` 仍是最新（r839 复测 2/31、FP13/40）。它们均带「r785 回溯，非独立验收」。
- **4 源默认**（deepseek_vlm 1.5 / owlv2 1.0 / vlm_v3 0.6 / kimi_vlm 1.0）在 `fusion_sources.json` 与 `MODEL_ACCURACY_STATIC`、`FUSION_METHOD_NOTE` 三处一致；错的是 `model_registry.json` 与旧文字（C01/C02）。
- **准确率表声明齐全**：`MODEL_ACCURACY_STATIC` 有 `disclaimer`、`exploratory:true`、`independent_acceptance:false`、`badge="仅供参考 · 非验收"`；`ui/index.html:2650-2656` 渲染 badge/边界/脚注；`/api/ai_overview` 有 `acceptance.status=NO-GO`；首屏 `#honestyBar` 有 NO-GO。未发现「验收通过 / 全部完成」的正面表述。
- **62%** 在 SOFTWARE_README、UX_CONTENT、GOALS、COMPLETION_SCORE 都是「自评/进度不是通过率」；r881 的「主链完整度≈60%」是不同口径，不可相加/相减；不按冲突计。
- **55.7** 全仓没有 55.7% 的成绩/完成度；它只在 `MORNING_BRIEFING_r825.md:63` 与 `RESIDENT_OPTIMIZER_r802_handoff.md:101` 出现，指 CommandCode **月额度 $55.7**（资金快照，非成绩、无法从代码复算、09:00 后未更新）。若有人引用 55.7 当成绩，是误读。
- **「Kimi 仅历史参考 / 不用」**：6 个指定文档（README/SOFTWARE_README/MODEL_ACCESS/UX_CONTENT/OPS/GOALS）**都没有**这句；只在 `app/server.py:261`（AI 总览 next_steps）、`:1666`（推荐 note「低比例复核」）和 `r802 HANDOFF:86,101` 残留（B02/D08）。准确率表已写「Kimi 已授权」。
- **`completed` 状态**：`ui/index.html:1955` 的 `setStatus(..., '已完成')` 是「分析任务完成」，不是验收；`ui/index.html:4370` 还带「结果仍需人工复核」。不算过头的验收声称。
- **prompt_templates.json**：7 个内置模板的 notes 已带「实验性/不可用/勿作默认」与 A/B 数字，未发现夸大；该弹窗也有「仅参考、不自动切换」。
- **`62%`/`≈60%`、`.8451`、`.4674` 作为旧尺 in-sample 值本身真实**，问题只在「没有同时写最新值/旧尺」。

---

## 5. 方法、边界与未核实项

- 只读；全程未写仓库其它文件、未 commit。`git status` 从 17:40 的 2341 项（`--short`）到收尾仍在变（并行 agent 正在改 `ui/index.html`、r882 等），行号以 `app/server.py` sha `FB3E9B1A…` / `ui/index.html` sha `4414103F…` 为准；若之后有人改这两文件，请用同行的函数名/字符串重新定位。
- **未复跑全量 pytest**：只 `--collect-only -q tests`（2957 项，1.67s，17:50 前后）；最近全量记录是 r861 的 2623 passed（12:38）。r862–r882 新增测试后，全量结果可能不是 2623；交付前应实跑并回填。
- **未起服务/未发模型请求**：GUI 行为依据源码（`app/server.py`、`ui/index.html`）与既有浏览器审计（r877/r880/r881）；`route` 预览与 `describe_backend` 为本地只读调用，无网络。
- **未逐一复核的历史数字**（如 .1873、9.711 FPS、0.9859、1044 passed、fresh60 .4434/.4339、r835 成本）：只核对它们是否与「最新成绩」栏位混用；这些旧成绩若带日期/边界，不作为冲突。`params_used`/`PRESETS` 等低层配置未展开。
- **`docs/` 下更早的交接文档**（`交付-1211noon`、`项目报告`、`答辩要点` 等）不在本轮六份目标文档内，未逐一比对；它们多标注历史日期，风险低于本报告列出的六份。
- **仍可能存在的漂移**：`r878` 模型评测引擎尚未接 GUI（报告自述），`r880` dispatcher 未接，`r882` job runtime 未接；因此「模型评测/并发建议/调度预览」的界面数字都不存在或来自旧快照——建议在接线时一并按本清单刷新，不要先接线后补数字。

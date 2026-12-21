# 夜间交付 QA 审计 r828（2026-12-21 04:25，只读复核）

- 审计对象：`reports/fusion/MORNING_BRIEFING_r825.md`（2026-12-21 04:08 落盘）与 `reports/fusion/RESIDENT_OPTIMIZER_r802_HANDOFF.md`。
- 审计范围：① 数字对账（逐条回源 + 独立复算）；② 指定 7 个测试文件重跑；③ Key 泄漏扫描；④ 主要文件存在性 + 语法可编译。
- 写作用域：只新增本报告 `reports/fusion/QA_NIGHT_r828.md` 与复算脚本 `reports/fusion/qa_night_r828_recompute.py`；未改任何他人文件，未 commit。
- 复算命令：`.venv\Scripts\python.exe reports\fusion\qa_night_r828_recompute.py`（输出见 §1.4，可重跑）。

## 0. 结论摘要

| 项目 | 结果 |
|---|---|
| 核心数字不一致（会影响结论的） | **0 处**。headline 数字逐条回源/复算一致。 |
| 轻微口径 / 元数据问题 | **5 处**（§3；另 1 条不计为不一致的测试计数提示），均不影响 headline 与 NO-GO 结论。 |
| 指定 7 文件测试 | **119 passed, 2 skipped in 9.88s**（121 collected；skip 为 Windows 符号链接权限既有用例） |
| 报告声明的其它测试集合（QA 复跑） | 10 文件集 **162 passed, 2 skipped**；GUI 7 文件 **99 passed, 2 skipped**；r816 三件套 **73 passed** —— 与报告一致 |
| 真实 Key 泄漏 | **0 处**。`user_***` 只在用户环境变量 `COMMANDCODE_API_KEY` 的值里，不在任何工作区文件；`KIMI_CODE_API_KEY` 实际值 0 处；真实 `sk-` 长串 0 处（21 处命中全是 tests/probe sentinel）；报告没有任何 API key 值。 |
| 文件完好 | 本地/报告引用的核心文件、截图、overlay、预测、GT 均存在；`src/bbox_fusion.py`、`src/model_gateway.py`、`app/server.py`、`src/*.py`（75 个）全部 `py_compile` 通过；`configs/*.json` 18/18 可解析；`ui/index.html` 完整（223,922 B，200,785 chars，`<html>`/`</html>` 齐全）。 |
| 总判定 | 简报可交付；对外表述请按 §4 加限定词。硬线未达标、NO-GO 的结论与证据一致。 |

---

## 1. 数字对账（逐条）

> 说明：简报里的 `risk_recall/...`、`flow_integration/...`、`eval_panel/...`、`throughput/...`、`openvocab/...`、`model_gateway/...`、`fusion/...` 都是相对 **`reports/fusion/resident_optimizer/`** 的路径（不是简报所在目录 `reports/fusion/`）；文件全部真实存在，详见 §3-④。下表源文件均在该目录下。

### 1.1 风险回溯（r785 holdout，n=71；yes 4 / partial 27 / no 40）

| 口径 | 简报 | 源文件 / 复算 | 判定 |
|---|---|---|---:|
| v2 | 12/31=38.7%，FP 18/40，gap 0 | `vlm_mainpath_v2_r788/ds_score_r785.json`：misses 12，FP 18，gap_ok=true | ✅ |
| v3 | 5/31=16.1%，FP 18/40，gap 1 | `risk_recall/v3_score_r785.json`：5/31=16.13%，FP 18，gap_ok=false（1 条：commons_167 / food_or_drink / gold no）；reagent 18/18 全中、packaging 1/5 | ✅ |
| v3.1 | 4/31=12.9%，FP 9/40，gap 0；packaging 3/5；hit→miss 1=commons_141 | `v31_score_r785.json`：misses 4，FP 9，gap_ok=true；`paired_v3_v31.hit_to_miss`=1 且 id=commons_141；packaging tp3/fn2 | ✅ |
| v3.2 | 4/31=12.9%，FP 12/40，gap 0；heat 3/3；hit→miss 1=risk_044 | `v32_score_r785.json`：misses 4，FP 12，gap_ok=true；`paired_v31_v32.hit_to_miss`=1 且 id=risk_044；flammable_near_heat tp3/fn0 | ✅ |
| v3.1∪v3.2 | 3/31=9.68%，FP 13/40，gap 0 | `v312_union_score_r785.json`：misses 3，miss_rate 0.0968，FP 13，gap_ok=true | ✅ |

- 剩余 4 漏（v3.1）QA 从 `v31_predictions_r785.csv` + `data/real_ehs_independent_holdout_r785/manifest.json` 重算：`commons_141`(reagent_management)、`labshield_164_head`(spill_or_obstruction)、`labshield_082_head`(packaging_damage)、`epaextra_002`(packaging_damage) —— 与简报第 40 行一致 ✅。
- `overall.auto_false_positive_samples` 是"金标阴性中预测类型非空"的**评分口径 FP**（v3.1 的 9 个全是 partial）；r788 会把这些 partial 全送人审，不代表 auto 自动误报。简报用 "FP x/40" 与 scorer 一致。

**E2E replay（同一 r788 orchestrator，debounce=2，71 条独立 track）**

| 口径 | auto / human / none | 静默漏 | 保守漏 | auto 样本精度 | 触达 |
|---|---|---|---:|---:|---:|
| v3.1 | 9 / 28 / 34 | 3/31=9.7% | 4/31=12.9% | 9/9；type-slot 9/14=64.3% | 27/31 |
| union **原status回填**（简报所用） | **10 / 32 / 29** | **2/31=6.5%** | **3/31=9.7%** | **10/10**；type-slot **10/16=62.5%** | **28/31=90.3%** |
| union **交付 CSV 原样（as-is）** | **0 / 42 / 29** | 2/31=6.5% | 3/31=9.7% | —（0 条 auto） | 28/31 |

- 源：`flow_integration/e2e_v31_r823.json`、`e2e_union_r824.json`（`union_orig_status_variant` / `union_csv_as_is`）。简报第 7、43 行写的 "原status回填" 与源 JSON 一致 ✅；"人审+4阴性" 也对：v3.1 human negatives 9 → union orig 13 ✅。
- **注意**：交付的 `v312_union_predictions_r785.csv` 所有 42 条有类型行都是 `partial`，as-is 回放 auto=0、human=42；`auto 10/10` 只在"原status回填变体"成立。简报已用"原status回填"标注，但对外必须带上这个限定（见 §4）。
- 探针：`tamper_refusal.rollback_refused=true`、`verify_after_tamper_ok=false`（预期）；`debounce_alert_wiring.verify_ok=true`、`priority_preempts_and_resets.verify_ok=true`；71 条静帧 `alert_candidates=0`；debounce=1 时 v3.1 9 条 / union-orig 10 条 auto（敏感性探针，非告警召回）。与简报第 44 行"全过、单帧 0 alert"一致 ✅。

### 1.2 bbox / 多路融合

**pilot15（15 图 / 71 container + 23 heat；用户确认 GT）** —— 源 `fusion/runtime_r816_results.json`、`fusion/fusion_123_r813.md`：

| 项 | 值 | 核验 |
|---|---|---|
| runtime 默认（config 4 源） | AP50 **.7918**，TP 61/71，preds 904 | `config_default` 逐字段一致 ✅ |
| 搜索上界 | **.7951**，TP 61，preds 904（仅 GDINO 权重 1.5） | `search.best` ✅ |
| +COCO YOLO | .7229 / .7247 | 数字存在，但 **.7247 与 .7229 不是同一 VLM 配方**，见 §3-① |
| 严格全局统一门控 | .7579 | fusion_123 表 ✅ |
| 单源 vlm_ens / v3 / Kimi K3.1 / COCO ens / YOLO-World / GDINO / OWLv2 | .6923 / .6480 / .6497 / .5665 / .534 / .5334 / .4761 | runtime `singles` + fusion_123 表 ✅ |
| 三路融合 mAP | 容器 69.23 / 热源 95.65 / mAP 82.44 | `gui_ai_transparency_r810.md`、`miss_analysis_r806.json`（heat 22/23）✅ |
| LOO（config 默认） | VLM +.1799、YOLO +.0633、OWLv2 +.0570、GDINO +.0121 | `fusion_runtime_r816.md` §6 ✅ |
| oracle | 5 源并集 63/71=88.73%；全量非 Kimi/非自训源 66/71=92.96% | fusion_123 §3.1 ✅ |
| 排除源 | YOLO11n .2199；CTG2.0 ep15 .2517（960 .3078；官方零样本 .1434–.1729）；GLM-4V 56 bbox 0.0000 | fusion_123 ✅ |
| Kimi 56 bbox | "429（部分10/56，不完整）" | 部分可核：现存 12/56，见 §3-② |

**56 张（r786 AI 预标 GT，未用户确认；56 图 / 439 container + 4 heat）** —— 源 `fusion/expand56_fusion_r817.md`、`fusion/fusion_123_r813.md`、`openvocab/expand56_owlv2_yw_r826.md`、`alt_vlm/minimax56/`：

| 项 | 值 | 核验 |
|---|---|---|
| v3 | .3366，TP 180/439，preds 567 | 复算一致 ✅ |
| v3 + COCO YOLO | .3673 | fusion_123 表（TP250）✅ |
| 56 最佳 4 源 WBF | **.4169**，TP 262/439，preds 3531 | 用 r817 best preds 复算 = .4169/262/3531 ✅；**同一 56 张上调参** |
| 两源 WBF / clean 三源 | .4023 / .4142 | expand56_fusion_r817.md ✅ |
| GDINO56 | .2254，TP 257，preds 16,741（"1.6万框"） | ✅ |
| MiniMax 56 票 | .3226，TP 189（仅评估） | minimax56_bbox_r819.md ✅ |
| OWLv2 / YOLO-World-l | .2658 / .2969 | r826 ✅ |
| 5 源 oracle | 67.65% → 70.39%（297→309/439） | r826 ✅ |
| OWL/YW rerank | **.4205**，TP 262 不变，+0.36pt（不显著、不纳入默认） | r826 ✅ |
| 小框（r808，v3-only 原 56） | IoU≥.1 AP .6806（78% GT 被框到）→ IoU≥.5 .3366；20–40px 167/439=38%，IoU.5 召回 17% | `bbox_detect/iou_threshold_analysis_r808.md` ✅（简报写 .681/.337 为四舍五入） |

### 1.3 GT 审计（r818）

- 源 `eval_panel/gt_audit_r818.md`：8 张 / 251 框（56.7%）panel 裁决 **major 4**（commons_293、commons_245、commons_095、risk_164）、**minor 3**（risk_057、risk_111、commons_356）、**ok 1**（labshield_164_head）；14 张 0 框与 4 个 heat_source 未审；4 张 major = 155 框 = 443 的 35.0%。QA 从 `merged_boxes_r786.json` 复核：56 图、443 框（439 container + 4 heat_source）、14 张 0 框图、40 uncertain —— 全部一致 ✅。

### 1.4 剔除 4 张 major 后的 52 图复算（简报未落盘，QA 独立复算）

简报第 6/28 行与 handoff 第 89 行的 **.4794 / .6076** 在 `reports/fusion/` 下**没有对应结果文件**（全仓仅出现在这两份文档里）。QA 用 r817 落盘的 56 张预测 + `merged_boxes_r786.json`，按同一 `ap50()`（类无关 container、conf 排序贪心匹配 IoU≥.5、all-point AP50）剔除 `commons_293 / commons_245 / commons_095 / risk_164` 后复算：

| 方法 | 56 全量 | 52 图（284 框，事后） |
|---|---:|---:|
| v3 | .3366（TP180/439，preds567） | **.4794**（TP157/284，preds341，R .5528） |
| r817 最佳融合（.4169 preds） | .4169（TP262/439，preds3531） | **.6076**（**TP229/284**，preds2631，R .8063） |
| r826 rerank（.4205 preds，附加） | .4205 | .6128（TP229/284） |

→ **与简报逐位一致 ✅**。52 图/284 GT 也一致。复算脚本：`reports/fusion/qa_night_r828_recompute.py`。注意这是**事后（post-hoc）诊断**，简报已标注"事后诊断非预注册"；`.6076` 对应的是 `.4169` 那版融合，不是 `.4205`。

### 1.5 吞吐（源 `throughput/throughput_latest_r817.md`）

| 项 | 简报 | 报告 / 复算 | 判定 |
|---|---|---|---:|
| 1/2/4/8 并发有效 JSON FPS | 0.448 / 0.985 / 1.545 / 2.042 | 报告 §2 表逐位一致 ✅ |
| 4 并发多轮 / 8 并发多轮 | 1.48–2.15 / 1.05–3.00 | §2 汇总表 ✅ |
| 8 workers 1FPS paced，30 帧 | 30/30 完整；稳态 1.0 FPS；queue p95 57ms；e2e p95 2.71s | 30/30 HTTP+严格 JSON；稳态 24/24=1.0；queue p95 .057s；e2e p95 2.713s；含尾 0.975 FPS 属于尾帧效应 ✅ |
| HTTP / 严格 JSON | 300/300；297/300 | 主 sweep 300/300 HTTP、297/300 严格完整（3 个失败：1 自造枚举、2 空 evidence）✅ |
| 成本 | ≈660 tokens/帧 → $0.159/h；24/7 ≈$146/月/摄（768≈$107、512≈$88；含 $5 会员） | 659.8 tok/帧；off-peak $0.159/h；24/7 **混合价** token $140.5 + $5 = $145.5；768 $107.4；512 $88.2 ✅（口径见 §3-⑤） |

### 1.6 测试 / GUI / 网关

**本次实测（2026-12-21 04:14–04:20，`.venv\Scripts\python.exe -m pytest -q`）**

| 集合 | 结果 | 用时 | 说明 |
|---|---:|---:|---|
| **指定 7 文件**（bbox_fusion / model_gateway / gui_model_accuracy / gui_ai_transparency / gateway_wiring / server_api / selfevo_api） | **119 passed, 2 skipped** | 9.88s | 121 collected = 19+35+19+6+9+30+3 |
| 10 文件集（`gateway_wiring_r825.md` 的命令：12 个参数、2 个重复文件） | **162 passed, 2 skipped** | 17.97s（原日志 18.38s） | 与报告一致 ✅ |
| GUI 7 文件集（`gui_model_accuracy_r816.md` 的命令） | **99 passed, 2 skipped** | 14.43s（原 16.80s） | 与报告一致 ✅ |
| r816 三件套（fusion+gateway+gui_model_accuracy） | **73 passed** | 3.55s（原 3.03s） | 与报告一致 ✅ |
| 单文件计数 | bbox_fusion 19、model_gateway 35、gui_model_accuracy 19、gui_ai_transparency 6、gateway_wiring 9、server_api 30、selfevo_api 3 | — | 19/35/19 与报告一致 ✅ |

- 2 个 skip 均为 `tests/test_server_api.py:251` 的 Windows 符号链接权限用例（WinError 1314，既有），与报告说明一致。
- 报告声明"162 passed, 2 skipped"核实为真（`model_gateway/gateway_wiring_r825_pytest.txt` 亦为 162 passed, 2 skipped in 18.38s）✅。
- 网关：UI probe 摘要"注册表 6 条（启用 4）· ok 6 · needs_key 0 · unreachable 0"，发现 4 个 Ollama 模型（qwen2.5vl:3b、qwen2.5-coder:7b、qwen3:8b、qwen3:4b）✅；`gateway_wiring_r825_ui_probe.json`：`ok=true`、12 项 checks 全 true、`errors=[]`、console 0 条；6 张 1440/390 截图存在；`gateway_wiring_r825_pytest.txt` 存在。
- GUI：参考表 12 行、99 passed/2 skipped、1440/390 截图 8 张 + `gui_modelref_result.json` 都在 `flow_integration/gui_model_accuracy_r816/` ✅。

### 1.7 文件完好 / 语法

- 存在性（均 OK）：`src/bbox_fusion.py`（39,982 B）、`src/model_gateway.py`（45,758 B）、`app/server.py`（127,438 B）、`ui/index.html`（223,922 B）、`configs/fusion_sources.json`（9,435 B）、`configs/model_registry.json`（12,398 B）、`tests/*` 7 文件、`scripts/fusion_eval_r816.py`、`scripts/eval_vlm_bbox_ensemble_r799.py`、`scripts/eval_vlm_bbox_expand56_r800.py`、`data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`、`data/real_ehs_independent_holdout_r785/manifest.json`、`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`、`reports/fusion/vlm_bbox_pilot15_r798/`、`reports/fusion/vlm_bbox_expand56_r800/`、`eval_panel/overlays/overlay_{commons_293,commons_245,commons_095,risk_164}.png`、6 张网关截图、8 张准确率截图、`POST_RELEASE_1218NOON.md`、`night_shift_state.json`、`gateway_wiring_r825_pytest.txt`。
- `py_compile`：`src/bbox_fusion.py`、`src/model_gateway.py`、`app/server.py` 全 OK；`src/*.py` 共 **75/75** 编译通过。
- `configs/*.json`：18/18 JSON 解析通过。
- `ui/index.html`：`<html` 与 `</html>` 齐全，1 个 `<script>`、2 处 `/api/gateway_status` 引用。
- 简报/交接文档里出现的其余路径都能解析到实际文件（缺的只是 `resident_optimizer/` 前缀，见 §3-④）。

---

## 2. 指定测试命令（原样结果）

```powershell
.venv\Scripts\python.exe -m pytest -q `
  tests/test_bbox_fusion_r816.py tests/test_model_gateway_r816.py `
  tests/test_gui_model_accuracy_r816.py tests/test_gui_ai_transparency_r810.py `
  tests/test_gateway_wiring_r825.py tests/test_server_api.py tests/test_selfevo_api_r791.py
# -> 119 passed, 2 skipped in 9.88s
```
- 2 skipped：`tests/test_server_api.py:251`（WinError 1314 符号链接权限，既有）。
- 无 failed、无 error。

---

## 3. 发现的不一致（均轻微；核心数字 0 处）

1. **`.7229/.7247` 不是同一 VLM 配方（口径标签）** —— 简报第 17 行把两数并列在"DeepSeek VLM三路融合 + COCO YOLO集成"一行；但 `.7229` 是 `vlm_ens + yolo_ens`（union_nms 0.3，iou.50），`.7247` 是 `vlm_v3 + yolo_ens`（union_nms 0.3/0.5，iou.50，`fusion/results_r813_test/rows_pilot15_r813.json`）。`fusion_runtime_r816.md` §5.2 已明确说明 `.7247` 来自另一个 VLM 变体；注册源 `vlm_ens` 的近似锚点是 `.7246`（Y.7，iou.55）。数字本身不假，但并列易被读成同一模型的两次结果。**建议**：表里写 `.7229`（vlm_ens+YOLO）/.7246（锚点）或注明 v3 变体。
2. **Kimi 56 bbox 的"部分10/56"与"429"无落盘依据** —— 现存 `bbox_detect/kimi56_part{1,2,4}.json` 实为 3 个 part × 4 项 = **12 个不同 sample_id / 100 框**（每 part `n` 字段为 14），不是 10/56；工作区没有任何 Kimi 56 的 429 日志。可能是写入简报时的中间态，属旁注，不影响任何结论。**建议**：改"部分 12/56（3 个 part，残缺）"，或删去没有记录的数字。
3. **时间戳/交接版本号滞后** —— 简报标题写"r825，2026-12-21 03:05"，正文含"03:30–03:55 追加"与"04:10 常驻阻塞"；文件 mtime 04:08。简报第 66 行称 handoff "已更新到 03:05"，实际 handoff mtime 04:08、含 04:10 段。内容不冲突，仅是标题/版本说明未随追加更新。
4. **路径口径缺前缀** —— 简报第 45、52、66、76–77 行的 `risk_recall/...`、`flow_integration/...`、`eval_panel/...`、`throughput/...`、`fusion/...`、`openvocab/...`、`model_gateway/...`、以及裸文件名 `gateway_wiring_r825.md`、`expand56_owlv2_yw_r826.md`，都只在 **`reports/fusion/resident_optimizer/`** 下存在；简报在同目录 `reports/fusion/` 里按原文路径打不开。**建议**：正文统一加 `resident_optimizer/`（或声明"以下路径相对 resident_optimizer/"）。
5. **$0.159/h 与 $146/月不是同一口径的直接乘积** —— `throughput_latest_r817.md` §4.2：$0.159/h 是 **off-peak** 实测价；24/7 的 $140.5/月 token 是按**工作日 peak 2×**混合价（每周 peak 35h + off-peak 133h）算的，再 +$5 会员 = $145.5≈$146。若拿 $0.159/h×730 会得到约 $116（+$5=$121），与 $146 不符。简报第 50 行把两数直接并列，未写"混合价"限定。**建议**：对外说"$0.159/h（off-peak 实测）；24/7 含工作日 peak 2× 混合价约 $146/月/摄"。
6. （不计为不一致，提示）"99 passed" 实际为 **99 passed, 2 skipped**；"162 passed" 也是 **162 passed, 2 skipped**。对外引用建议带 skipped，别写"全绿 162"。

---

## 4. 给明早用户的"3 个最硬数字 + 3 个别说过头"

### 可说的 3 个最硬数字
1. **吞吐（实测，可复算）**：DS V4.1 latest / `reasoning_effort=off` / max_tokens 300 / 1024px，1/2/4/8 并发有效 JSON 吞吐 **0.448 / 0.985 / 1.545 / 2.042 FPS**；**8 workers、1 FPS paced、30 帧：30/30 完整，稳态 1.0 FPS，e2e p95 2.71 s**；约 660 tokens/帧 → **$0.159/h（off-peak）**。
2. **风险（r785 回溯，n=71）**：v3.1∪v3.2 **保守漏 3/31 = 9.68%**、静默漏 **2/31 = 6.5%**、FP 13/40、gap 0；E2E（**原 status 回填**）**auto 10 / human 32 / none 29**，候选触达 28/31=90.3%，auto 样本 10/10。
3. **bbox（探索性）**：pilot15 **.7918 默认 / .7951 搜索上界**（TP 61/71、preds 904，in-sample）；56 张 AI 预标 GT 最佳融合 **.4169**（TP 262/439，56 上调参）；剔除 4 张 major GT 后**事后** 52 图/284 框 **v3 .4794 / 融合 .6076（TP 229）** —— 该组 QA 已独立复算逐位一致。
   - 另可一并说：测试 **162 passed, 2 skipped**（QA 复跑同为 162/2；指定 7 文件 119 passed, 2 skipped）、gateway 6/6 healthy、GUI 99 passed/2 skipped。

### 别说过头的 3 件事
1. **别说"bbox 达标 / 到 80% / 到 90% / 可验收"**：pilot15 只有 15 图且 .7918 是在同一 pilot 上调参（bootstrap CI 宽）；56 张 GT 是 AI 预标、未用户确认，.4169 是在这 56 张上搜出来的；.4794/.6076 是剔除 4 张 major 后的**事后**诊断（52 图）。56 张 3 源 oracle 覆盖仅 67.65%，**80 在覆盖上就不可达**；硬线 ≥90% 远未达到 → **NO-GO**。
2. **别说"端到端漏报 <10% 已达标 / auto 100% 可上线"**：9.68% 只在 r785 这一组**回溯**上成立，独立集未验；E2E 的 auto 10/10 只在 **"原 status 回填"变体**成立 —— 实际交付的 union CSV 全是 partial，as-is 回放 **auto=0 / human=42 / none=29**；"auto 10/10" 是**样本级**（类型槽位 10/16=62.5%）；71 条单帧回放 0 alert，防抖/告警召回未测；数据是 AI 共识 + 用户裁定，不是独立双人标注。
3. **别说"1 秒内告警 / 实时已达 SLA / 任何并发都 ≥1 FPS"**：1 FPS 是 8 workers + 30 帧 paced 的**吞吐**；服务延迟均值 1.75–2.75 s、e2e p95 2.71 s，结果通常晚 2–3 s 到；2 并发最高 0.985 不到 1；8 并发四轮 1.05–3.00 有波动、曾出现 8.54 s 长尾；未做真实连续视频全链路长测。另 $146/月是含 peak 2× 的混合价，不是 $0.159×730；8 并发四轮 1.05–3.00、均值 1.93，最低一轮贴近临界，别承诺"低配也 ≥1FPS"。
   - 附加：常驻 7 个任务因审批卡住（简报 §8），今晚成果不依赖它们；不要说"常驻在持续跑/自动优化中"。

---

## 5. Key 泄漏扫描（只列路径/计数，不打印值）

扫描范围：工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`，14,000+ 文本文件（.py/.md/.json/.jsonl/.txt/.log/.csv/.yaml/.toml/.env/.mjs/.js/.ts/.html/.ps1/.bat/.cmd/.sh 等）+ 全部 ≤80 MB 的二进制（含 sqlite）按字节扫 `user_***`（UTF-8/UTF-16LE/BE）。排除 `.venv` / `.git` / `node_modules` 后共约 25,599 个文件；`.venv` 另由仓库自带 `scripts/secret_scan.py` 覆盖。

| 检查 | 结果 |
|---|---|
| `user_***`（工作区文本/二进制/git 全 678 个 revision） | **0 个文件命中**。该子串只出现在本机 **User 环境变量 `COMMANDCODE_API_KEY` 的值里**（该值本身 0 次出现在工作区任何文件）。未落盘、未入报告。 |
| `KIMI_CODE_API_KEY` 实际值 | 用户环境变量存在（`KIMI_CODE_API_KEY`，72 字符，`sk-…`）；其**完整值在工作区 0 次出现**。工作区有 20 行、13 个文件只出现"变量名"引用（`scripts/kimi_*.py`、`scripts/real_vision_canary.py`、`bench_kimi_r809.py`、`throughput_r809.md`、`KIMI_CODE_ROUTING.md` 等），全部是 `os.environ[...]` / 文档提及，无值。 |
| 真实 `sk-` 长串（`\bsk-[A-Za-z0-9_\-]{16,}`） | 21 处，**全部是 sentinel**：`tests/test_model_roles.py` 14 处（`sk-SENTINEL…`）、`tests/test_gateway_wiring_r825.py` 2 处（`sk-r825…`）、`tests/test_gui_ai_transparency_r810.py` 1、`tests/test_gui_model_accuracy_r816.py` 1、`tests/test_model_gateway_r816.py` 1（`sk-test…`）、`reports/fusion/gui_usability_probe.py` 2 处（`SECRET_NEW`/`SECRET_ENV` 的 `sk-gui…`）。**真实 0 处**。 |
| 其它用户环境变量 key 值（GEMINI/MINIMAX/STEPFUN/TONGJI/ZHIPU/OPENAI/MOONSHOT/ARK/COMMANDCODE/KIMI_CODE/OLLAMA，共 11 个） | 每个完整值在工作区 **0 次**出现（文本扫描 16,327 个文件）；在 git 678 revision 中 **0 次**出现。 |
| `.env` | 工作区根 `.env`（214 B，gitignored / 未跟踪）有真实 `SAFETY_LLM_API_KEY`（49 字符，非 `sk-` 前缀）及 `SAFETY_LLM_BASE_URL` 等；该值在其他文件 **0 次**出现。这是指定的本机凭据存储，不是泄漏。 |
| `configs/llm_config.json` | gitignored；`api_key` 为空字符串；无密钥。`configs/model_registry.json` 只存 `apiKeyEnv`/`key_env` 名称（`COMMANDCODE_API_KEY`），`key_configured:false`，无值。 |
| 报告/文档（chat 本次 QA 的简报、handoff、报告、日志） | **没有任何 API key 值**：0 处 `sk-` 真串、0 处 `Bearer ` 长 token、0 处用户环境变量 key 值、0 处 `x-api-key` 字面值、0 处 `?key=` 长串。 |
| 仓库自带 `scripts/secret_scan.py` | 18 处命中，**全部误报**：3 处在 `.venv` 的 dist-info 元数据（polars RECORD / supervision METADATA / torch RECORD，是包 hash），15 处在 `tests/` 的 sentinel。无真实泄漏。 |
| 限制 | 15 个 >80 MB 的模型权重/pickle（`.pt`/`.safetensors`/`.pkl`）未做字节级 key 扫描（按格式判断不可能含明文 key）；git 全历史扫描按 `-F -f`（精确值 + `user_***`）完成；未对未知格式的随机高熵串做全量熵扫。 |

**结论：真实 key 泄漏 0 处；报告里没有 API key 值。** 唯一需要注意的暴露面是 `.env` 与 User 环境变量本身（都在工作区之外/被 gitignore），不要打包上传。

---

## 6. 复核材料索引

- 复算脚本：`reports/fusion/qa_night_r828_recompute.py`（只读；stdout；输出与 §1.4 相同）。
- 关键源：`reports/fusion/resident_optimizer/risk_recall/v3{1,2}_score_r785.json`、`v312_union_score_r785.json`、`flow_integration/e2e_{v31_r823,union_r824}.json`、`fusion/runtime_r816_results.json`、`fusion/fusion_123_r813.md`、`fusion/expand56_fusion_r817.md`、`openvocab/expand56_owlv2_yw_r826.md`、`eval_panel/gt_audit_r818.md`、`throughput/throughput_latest_r817.md`、`flow_integration/gui_model_accuracy_r816.md`、`model_gateway/gateway_wiring_r825.md`、`model_gateway/gateway_wiring_r825_pytest.txt`、`fusion/fusion_runtime_r816.md`、`bbox_detect/iou_threshold_analysis_r808.md`。
- 本次只读校验命令：
  - `.venv\Scripts\python.exe -m pytest -q tests/test_bbox_fusion_r816.py tests/test_model_gateway_r816.py tests/test_gui_model_accuracy_r816.py tests/test_gui_ai_transparency_r810.py tests/test_gateway_wiring_r825.py tests/test_server_api.py tests/test_selfevo_api_r791.py` → `119 passed, 2 skipped in 9.88s`
  - 10 文件集 → `162 passed, 2 skipped in 17.97s`；GUI 7 文件集 → `99 passed, 2 skipped in 14.43s`；r816 三件套 → `73 passed in 3.55s`
  - `.venv\Scripts\python.exe reports\fusion\qa_night_r828_recompute.py`
